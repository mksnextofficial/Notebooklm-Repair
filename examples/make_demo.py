#!/usr/bin/env python3
"""Create a synthetic, local-only four-second pilot; no automatic QA verdict."""
import argparse
import importlib.util
from pathlib import Path
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("media_helpers", REPO / "tools" / "media_helpers.py")
media = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(media)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", help="A new directory to create for the demonstration")
    args = p.parse_args()
    root = Path(args.directory).expanduser().resolve()
    # A fresh directory is intentional: never clean or overwrite someone's data.
    root.mkdir(parents=True, exist_ok=False)
    source, work, output, assets = (root / name for name in ("source", "work", "output", "assets"))
    for directory in (source, work, output, assets):
        directory.mkdir()
    src, image = source / "example.mp4", assets / "red-square.png"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=blue:s=640x360:r=10:d=4", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src)], check=True)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=80x80", "-frames:v", "1", "-threads", "1", str(image)], check=True)
    cli = REPO / "tools" / "notebooklm_repair.py"
    common = [sys.executable, str(cli), "--source-root", str(source), "--work-root", str(work)]
    subprocess.run(common + ["init", "DEMO-001", "example.mp4"], check=True)
    candidate = work / "DEMO-001" / "candidates" / "example.mp4"
    media.overlay(src, image, candidate, 1, 3, 100, 100, 80, 80)
    comparison = root / "comparison.png"
    media.comparison(src, candidate, 2, comparison)
    subprocess.run(common + ["candidate", "DEMO-001", "candidates/example.mp4"], check=True)
    print("\nSynthetic source and candidate created. No review or delivery has been recorded.")
    print("View the original-left/candidate-right comparison:", comparison)
    print("Next: follow docs/quickstart.md to examine the example, fill issues.json, and record a genuine review.")


if __name__ == "__main__":
    main()
