#!/usr/bin/env python3
"""Small, explicit FFmpeg helpers. They do not perform or certify visual QA."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid


def run(args):
    if not shutil.which(args[0]):
        raise RuntimeError(f"{args[0]} is not on PATH")
    subprocess.run(args, check=True)


def seconds(value):
    n = float(value)
    if not math.isfinite(n) or n < 0:
        raise argparse.ArgumentTypeError("time must be a finite nonnegative number of seconds")
    return n


def regular_input(path):
    p = Path(path).expanduser().resolve(strict=True)
    if not p.is_file():
        raise ValueError(f"not a regular input file: {p}")
    return p


def destination(path, inputs, suffix):
    p = Path(path).expanduser().resolve()
    if p.suffix.lower() != suffix:
        raise ValueError(f"output must end in {suffix}")
    if p in inputs:
        raise ValueError("output cannot replace an input")
    if p.exists():
        raise FileExistsError(f"output already exists: {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def staged(output, args):
    """Render to a unique sibling, then publish without overwriting a destination."""
    tmp = output.with_name(f".{output.stem}.{uuid.uuid4().hex}.partial{output.suffix}")
    try:
        run(args + [str(tmp)])
        if not tmp.is_file() or tmp.stat().st_size == 0:
            raise RuntimeError("FFmpeg produced no output")
        # Hard-link publication is atomic and fails if the destination already exists.
        # Some filesystems lack hard links; in that case do not publish an unsafe copy.
        os.link(tmp, output)
    finally:
        if tmp.exists():
            tmp.unlink()


def probe(path, count_frames=False):
    p = regular_input(path)
    if not shutil.which("ffprobe"):
        raise RuntimeError("ffprobe is not on PATH")
    command = ["ffprobe", "-v", "error", "-protocol_whitelist", "file"]
    if count_frames:
        command.append("-count_frames")
    result = subprocess.run(command + ["-show_format", "-show_streams", "-of", "json", str(p)], check=True, capture_output=True, text=True, encoding="utf-8")
    return json.loads(result.stdout)


def file_hash(p):
    h = hashlib.sha256()
    with p.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def audio_packet_hash(p):
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-protocol_whitelist", "file", "-i", str(p), "-map", "0:a:0", "-c", "copy", "-f", "hash", "-hash", "sha256", "-"]
    return subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def verify(source, candidate):
    """Mechanical check only: a successful result is not a visual/audio review."""
    src, cand = regular_input(source), regular_input(candidate)
    if src == cand:
        raise ValueError("source and candidate must be different files")
    source_sha, candidate_sha = file_hash(src), file_hash(cand)
    a, b = probe(src, count_frames=True), probe(cand, count_frames=True)
    va = [s for s in a["streams"] if s.get("codec_type") == "video"]
    vb = [s for s in b["streams"] if s.get("codec_type") == "video"]
    aa = [s for s in a["streams"] if s.get("codec_type") == "audio"]
    ab = [s for s in b["streams"] if s.get("codec_type") == "audio"]
    if len(va) != 1 or len(vb) != 1 or len(aa) > 1 or len(ab) > 1:
        raise ValueError("verification supports exactly one video and at most one audio stream per file")
    va, vb = va[0], vb[0]
    rate_a, rate_b = Fraction(va["avg_frame_rate"]), Fraction(vb["avg_frame_rate"])
    if rate_a <= 0 or rate_b <= 0:
        raise ValueError("cannot determine frame rate")
    duration_a, duration_b = float(a["format"]["duration"]), float(b["format"]["duration"])
    if not math.isfinite(duration_a) or not math.isfinite(duration_b) or duration_a <= 0 or duration_b <= 0:
        raise ValueError("cannot determine finite positive duration")
    frames_a, frames_b = va.get("nb_read_frames", ""), vb.get("nb_read_frames", "")
    checks = {
        "same_dimensions": (va.get("width"), va.get("height")) == (vb.get("width"), vb.get("height")),
        "same_frame_rate": rate_a == rate_b,
        "same_pixel_format": va.get("pix_fmt") == vb.get("pix_fmt"),
        "same_frame_count": str(frames_a).isdigit() and int(frames_a) > 0 and frames_a == frames_b,
        "duration_within_one_frame": abs(duration_a - duration_b) <= 1 / float(rate_a) + 0.001,
        "same_audio_stream_count": len(aa) == len(ab),
        "same_audio_format": len(aa) == len(ab) and (not aa or all(aa[0].get(k) == ab[0].get(k) for k in ("codec_name", "sample_rate", "channels"))),
        "audio_packets_identical": len(aa) == len(ab) and (not aa or audio_packet_hash(src) == audio_packet_hash(cand)),
    }
    result = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-xerror", "-protocol_whitelist", "file", "-i", str(cand), "-map", "0:v:0", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    checks["candidate_video_decodes"] = result.returncode == 0
    checks["source_and_candidate_unchanged_during_check"] = file_hash(src) == source_sha and file_hash(cand) == candidate_sha
    return {"source_sha256": source_sha, "candidate_sha256": candidate_sha, "checks": checks, "ok": all(checks.values()), "decode_error": result.stderr.strip(), "scope": "mechanical checks only; no visual review, perceptual audio listening, or unchanged-pixel guarantee"}


def frame(source, at, output):
    src = regular_input(source)
    out = destination(output, {src}, ".png")
    staged(out, ["ffmpeg", "-hide_banner", "-loglevel", "error", "-protocol_whitelist", "file", "-ss", str(at), "-i", str(src), "-frames:v", "1", "-update", "1"])
    return out


def comparison(source, candidate, at, output):
    src, cand = regular_input(source), regular_input(candidate)
    if src == cand:
        raise ValueError("source and candidate must be different files")
    out = destination(output, {src, cand}, ".png")
    graph = "[0:v]scale=640:360:force_original_aspect_ratio=decrease,pad=640:360:(ow-iw)/2:(oh-ih)/2[left];[1:v]scale=640:360:force_original_aspect_ratio=decrease,pad=640:360:(ow-iw)/2:(oh-ih)/2[right];[left][right]hstack=inputs=2[out]"
    staged(out, ["ffmpeg", "-hide_banner", "-loglevel", "error", "-protocol_whitelist", "file", "-ss", str(at), "-i", str(src), "-protocol_whitelist", "file", "-ss", str(at), "-i", str(cand), "-filter_complex", graph, "-map", "[out]", "-frames:v", "1", "-update", "1"])
    return out


def overlay(source, artwork, output, start, end, x, y, width, height):
    src, art = regular_input(source), regular_input(artwork)
    out = destination(output, {src, art}, ".mp4")
    if end <= start:
        raise ValueError("end must be after start")
    if min(x, y) < 0 or min(width, height) < 1:
        raise ValueError("coordinates must be nonnegative and dimensions positive")
    info = probe(src)
    stream = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if not stream or x + width > int(stream["width"]) or y + height > int(stream["height"]):
        raise ValueError("image bounding box must fit inside the video")
    duration = float(info.get("format", {}).get("duration", 0))
    if not math.isfinite(duration) or end > duration:
        raise ValueError("overlay window must fit inside the source duration")
    graph = f"[1:v]scale={width}:{height}:force_original_aspect_ratio=decrease,format=rgba[art];[0:v][art]overlay={x}:{y}:enable='between(t,{start},{end})':shortest=1[out]"
    staged(out, ["ffmpeg", "-hide_banner", "-loglevel", "error", "-protocol_whitelist", "file", "-i", str(src), "-protocol_whitelist", "file", "-loop", "1", "-i", str(art), "-filter_complex", graph, "-map", "[out]", "-map", "0:a?", "-map_metadata", "0", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-c:a", "copy", "-movflags", "+faststart"])
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("probe"); a.add_argument("source")
    a = sub.add_parser("verify"); a.add_argument("source"); a.add_argument("candidate")
    a = sub.add_parser("frame"); a.add_argument("source"); a.add_argument("--at", required=True, type=seconds); a.add_argument("--out", required=True)
    a = sub.add_parser("compare"); a.add_argument("source"); a.add_argument("candidate"); a.add_argument("--at", required=True, type=seconds); a.add_argument("--out", required=True)
    a = sub.add_parser("overlay"); a.add_argument("source"); a.add_argument("artwork"); a.add_argument("--out", required=True); a.add_argument("--start", required=True, type=seconds); a.add_argument("--end", required=True, type=seconds)
    for name in ("x", "y", "width", "height"): a.add_argument("--" + name, required=True, type=int)
    a = p.parse_args()
    try:
        if a.cmd == "probe": print(json.dumps(probe(a.source), indent=2, ensure_ascii=False))
        elif a.cmd == "verify":
            result = verify(a.source, a.candidate)
            print(json.dumps(result, indent=2, ensure_ascii=False))
            if not result["ok"]: return 1
        elif a.cmd == "frame": print(frame(a.source, a.at, a.out))
        elif a.cmd == "compare": print(comparison(a.source, a.candidate, a.at, a.out))
        else: print(overlay(a.source, a.artwork, a.out, a.start, a.end, a.x, a.y, a.width, a.height))
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
