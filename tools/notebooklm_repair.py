#!/usr/bin/env python3
"""Track, review, and deliver local video repair candidates."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile


class WorkflowError(Exception):
    """The requested operation cannot safely advance the job."""


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def relative_path(value):
    """Accept a portable path and reject ambiguous or reserved path components."""
    if not isinstance(value, str):
        raise WorkflowError("Expected a relative path.")
    parts = value.replace("\\", "/").split("/")
    if any(
        part in {"", ".", ".."}
        or part[-1] in {" ", "."}
        or PureWindowsPath(part).is_reserved()
        or re.search(r'[<>:"|?*\x00-\x1f]', part)
        for part in parts
    ):
        raise WorkflowError(f"Unsafe relative path: {value!r}")
    return PurePosixPath(*parts)


def check_node(path, *, directory=False, missing_ok=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        if missing_ok:
            return False
        raise WorkflowError(f"Missing path: {path}") from None
    is_reparse = getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if is_reparse or not expected(info.st_mode):
        raise WorkflowError(f"Expected a regular {'directory' if directory else 'file'}: {path}")
    return True


def scoped_path(root, rel, *, directory=False, create_parents=False, missing_ok=False):
    parts = relative_path(str(rel)).parts
    current = root
    for part in parts[:-1]:
        current /= part
        if create_parents:
            current.mkdir(exist_ok=True)
        check_node(current, directory=True)
    path = current / parts[-1]
    check_node(path, directory=directory, missing_ok=missing_ok)
    return path


def existing_root(value):
    path = Path(value).absolute()
    check_node(path, directory=True)
    return path.resolve(strict=True)


def disjoint(*roots):
    for index, root in enumerate(roots):
        for other in roots[index + 1:]:
            if root.is_relative_to(other) or other.is_relative_to(root):
                raise WorkflowError("Source, work, and delivery roots must be disjoint.")


def hash_file(path):
    check_node(path)
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_object(path):
    check_node(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise WorkflowError(f"Invalid JSON in {path.name}: {error}") from error
    if not isinstance(data, dict):
        raise WorkflowError(f"Expected a JSON object in {path.name}.")
    return data


def write_manifest(path, data):
    """Replace only the job's own state, after the complete update is written."""
    check_node(path, missing_ok=True)
    descriptor, name = tempfile.mkstemp(prefix=".manifest-", dir=path.parent)
    pending = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)


@contextmanager
def job_lock(job):
    """Prevent two mutating CLI operations from working on one job at once."""
    path = job / ".lock"
    try:
        path.mkdir()
    except FileExistsError:
        raise WorkflowError(
            f"Job is locked. Remove {path} only after confirming no command is running."
        ) from None
    try:
        yield
    finally:
        path.rmdir()


def sha256_value(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def candidate_rel(value):
    rel = relative_path(value)
    if len(rel.parts) < 2 or rel.parts[0] != "candidates":
        raise WorkflowError("Candidate path must be below candidates/.")
    return rel


def load_manifest(job, video_id):
    manifest = read_object(job / "manifest.json")
    if manifest.get("version") != 1 or manifest.get("video_id") != video_id:
        raise WorkflowError("Unsupported manifest version or mismatched video ID.")
    source = manifest.get("source")
    if not isinstance(source, dict) or not sha256_value(source.get("sha256")):
        raise WorkflowError("Manifest source is invalid.")
    relative_path(source.get("path"))
    if "candidate" in manifest:
        candidate = manifest["candidate"]
        if not isinstance(candidate, dict) or not sha256_value(candidate.get("sha256")):
            raise WorkflowError("Manifest candidate is invalid.")
        candidate_rel(candidate.get("path"))
    if "review" in manifest:
        review = manifest["review"]
        if (
            "candidate" not in manifest
            or not isinstance(review, dict)
            or review.get("candidate_sha256") != manifest["candidate"]["sha256"]
            or review.get("source_sha256") != source["sha256"]
            or not sha256_value(review.get("issues_sha256"))
        ):
            raise WorkflowError("Manifest review does not match its source and candidate.")
        for field in ("reviewer", "notes", "reviewed_at"):
            required_text(review.get(field), f"Manifest review has no {field}.")
    if "delivery" in manifest:
        delivery = manifest["delivery"]
        if (
            "review" not in manifest
            or not isinstance(delivery, dict)
            or delivery.get("path") != source["path"]
            or delivery.get("sha256") != manifest["candidate"]["sha256"]
        ):
            raise WorkflowError("Manifest delivery does not match its source path and candidate.")
    return manifest


def matching_file(root, entry):
    path = scoped_path(root, entry["path"])
    if hash_file(path) != entry["sha256"]:
        raise WorkflowError(f"SHA-256 changed for {entry['path']}.")
    return path


def required_text(value, message):
    if not isinstance(value, str) or not value.strip():
        raise WorkflowError(message)
    return value.strip()


def issue_time(value):
    return type(value) in {int, float} and 0 <= value <= sys.float_info.max


def reviewed_issues(job):
    path = job / "issues.json"
    before = hash_file(path)
    report = read_object(path)
    if report.get("version") != 1 or report.get("assessment") != "complete":
        raise WorkflowError("Complete the issues.json assessment before recording a review.")
    required_text(report.get("summary"), "Provide a QA summary in issues.json.")
    issues = report.get("issues")
    if not isinstance(issues, list):
        raise WorkflowError("issues.json must contain an issues array.")
    seen = set()
    for issue in issues:
        if not isinstance(issue, dict):
            raise WorkflowError("Each issue must be a JSON object.")
        issue_id = required_text(issue.get("id"), "Each issue needs an ID.")
        if issue_id in seen:
            raise WorkflowError(f"Duplicate issue ID: {issue_id}")
        seen.add(issue_id)
        start, end = issue.get("start_seconds"), issue.get("end_seconds")
        if not issue_time(start) or not issue_time(end) or end <= start:
            raise WorkflowError(f"{issue_id} needs a finite, increasing time range in seconds.")
        required_text(issue.get("description"), f"{issue_id} needs a description.")
        if issue.get("disposition") not in ("fixed", "accepted"):
            raise WorkflowError(f"Resolve {issue_id} before recording a review.")
        required_text(issue.get("resolution"), f"{issue_id} needs a resolution.")
    if hash_file(path) != before:
        raise WorkflowError("issues.json changed while it was being checked.")
    return before


def init_job(args, source_root, job):
    source_rel = relative_path(args.source)
    source = scoped_path(source_root, source_rel)
    manifest_path = job / "manifest.json"
    if check_node(manifest_path, missing_ok=True):
        manifest = load_manifest(job, args.video_id)
        if manifest["source"]["path"] != source_rel.as_posix():
            raise WorkflowError("This video ID is already assigned to another source path.")
        matching_file(source_root, manifest["source"])
        return {"state": "already_initialized", "video_id": args.video_id}

    candidates = job / "candidates"
    candidates.mkdir(exist_ok=True)
    check_node(candidates, directory=True)
    issues = job / "issues.json"
    if not check_node(issues, missing_ok=True):
        with issues.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump({"version": 1, "assessment": "pending", "summary": "", "issues": []}, stream, indent=2)
            stream.write("\n")
    manifest = {
        "version": 1,
        "video_id": args.video_id,
        "created_at": timestamp(),
        "source": {"path": source_rel.as_posix(), "sha256": hash_file(source)},
    }
    write_manifest(manifest_path, manifest)
    return {"state": "initialized", "video_id": args.video_id}


def register_candidate(args, source_root, job, manifest):
    matching_file(source_root, manifest["source"])
    rel = candidate_rel(args.path)
    path = scoped_path(job, rel)
    if rel.suffix.casefold() != PurePosixPath(manifest["source"]["path"]).suffix.casefold():
        raise WorkflowError("Candidate must have the same filename extension as the source.")
    if path.stat().st_size == 0:
        raise WorkflowError("Candidate is empty.")
    digest = hash_file(path)
    if digest == manifest["source"]["sha256"]:
        raise WorkflowError("Candidate is byte-identical to the source.")
    current = manifest.get("candidate", {})
    if current.get("path") == rel.as_posix() and current.get("sha256") == digest:
        return {"state": "already_registered", "candidate": current}
    if "delivery" in manifest:
        raise WorkflowError("A delivery is already recorded for this job.")
    candidate = {"path": rel.as_posix(), "sha256": digest, "registered_at": timestamp()}
    manifest["candidate"] = candidate
    manifest.pop("review", None)
    write_manifest(job / "manifest.json", manifest)
    return {"state": "candidate_registered", "candidate": candidate}


def record_review(args, source_root, job, manifest):
    candidate = manifest.get("candidate")
    if candidate is None:
        raise WorkflowError("Register a candidate before recording a review.")
    matching_file(source_root, manifest["source"])
    matching_file(job, candidate)
    if args.sha256.lower() != candidate["sha256"]:
        raise WorkflowError("The supplied review SHA-256 does not match the candidate.")
    review = {
        "source_sha256": manifest["source"]["sha256"],
        "candidate_sha256": candidate["sha256"],
        "issues_sha256": reviewed_issues(job),
        "reviewer": required_text(args.reviewer, "Enter a reviewer name."),
        "notes": required_text(args.notes, "Enter the review observations."),
    }
    before = manifest.get("review", {})
    if all(before.get(key) == value for key, value in review.items()):
        return {"state": "already_reviewed", "review": before}
    if "delivery" in manifest:
        raise WorkflowError("A delivery is already recorded for this job.")
    review["reviewed_at"] = timestamp()
    manifest["review"] = review
    write_manifest(job / "manifest.json", manifest)
    return {"state": "review_recorded", "review": review}


def publish_copy(source, destination, digest):
    """Verify a staged copy before exposing it, without replacing an existing file."""
    descriptor, name = tempfile.mkstemp(prefix=".delivery-", dir=destination.parent)
    pending = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as output, source.open("rb") as original:
            shutil.copyfileobj(original, output, length=1024 * 1024)
            output.flush()
            os.fsync(output.fileno())
        if hash_file(pending) != digest:
            raise WorkflowError("Staged delivery differs from the reviewed candidate.")
        try:
            if os.name == "nt":
                os.rename(pending, destination)
            else:
                os.link(pending, destination)
        except FileExistsError:
            if hash_file(destination) != digest:
                raise WorkflowError("Delivery path already contains different bytes.") from None
    finally:
        pending.unlink(missing_ok=True)


def deliver(args, source_root, work_root, job, manifest):
    review = manifest.get("review")
    if review is None:
        raise WorkflowError("Record a human review before delivery.")
    delivery_root = existing_root(args.delivery_root)
    disjoint(source_root, work_root, delivery_root)
    matching_file(source_root, manifest["source"])
    candidate = manifest["candidate"]
    path = matching_file(job, candidate)
    if review["issues_sha256"] != reviewed_issues(job):
        raise WorkflowError("The issue report changed after the review.")
    if "delivery" in manifest:
        matching_file(delivery_root, manifest["delivery"])
        return {"state": "already_delivered", "delivery": manifest["delivery"]}
    rel = manifest["source"]["path"]
    destination = scoped_path(delivery_root, rel, create_parents=True, missing_ok=True)
    if check_node(destination, missing_ok=True):
        matching_file(delivery_root, {"path": rel, "sha256": candidate["sha256"]})
    else:
        publish_copy(path, destination, candidate["sha256"])
    delivery = {"path": rel, "sha256": candidate["sha256"], "delivered_at": timestamp()}
    manifest["delivery"] = delivery
    write_manifest(job / "manifest.json", manifest)
    return {"state": "delivered", "delivery": delivery}


def job_status(args, source_root, work_root, job, manifest):
    state = "delivered" if "delivery" in manifest else "initialized"
    integrity = {}
    try:
        matching_file(source_root, manifest["source"])
        integrity["source"] = "matches"
    except (WorkflowError, OSError) as error:
        integrity["source"] = str(error)
    if "candidate" in manifest:
        try:
            matching_file(job, manifest["candidate"])
            integrity["candidate"] = "matches"
        except (WorkflowError, OSError) as error:
            integrity["candidate"] = str(error)
        if "delivery" not in manifest:
            state = "awaiting_review"
    if "review" in manifest:
        try:
            digest = reviewed_issues(job)
            integrity["reviewed_report"] = "matches" if manifest["review"]["issues_sha256"] == digest else "SHA-256 changed."
        except (WorkflowError, OSError) as error:
            integrity["reviewed_report"] = str(error)
        if "delivery" not in manifest and integrity["reviewed_report"] == "matches":
            state = "reviewed"
    if args.delivery_root:
        delivery_root = existing_root(args.delivery_root)
        disjoint(source_root, work_root, delivery_root)
        if "delivery" in manifest:
            try:
                matching_file(delivery_root, manifest["delivery"])
                integrity["delivery"] = "matches"
            except (WorkflowError, OSError) as error:
                integrity["delivery"] = str(error)
    if any(value != "matches" for value in integrity.values()):
        state = "needs_attention"
    return {"state": state, "integrity": integrity, "manifest": manifest}


def probe(args, source_root, job, manifest):
    executable = shutil.which("ffprobe")
    if executable is None:
        raise WorkflowError("Install FFprobe and add it to PATH to inspect media streams.")
    if args.candidate:
        if "candidate" not in manifest:
            raise WorkflowError("Register a candidate before inspecting its streams.")
        path = matching_file(job, manifest["candidate"])
    else:
        path = matching_file(source_root, manifest["source"])
    command = [
        executable, "-v", "error", "-protocol_whitelist", "file",
        "-show_entries", "format=duration,format_name:stream=index,codec_type,codec_name,width,height,avg_frame_rate,sample_rate,channels",
        "-of", "json", str(path),
    ]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    if result.returncode:
        raise WorkflowError(f"FFprobe failed: {result.stderr.strip()}")
    return {"inspection": "stream_metadata", "media": json.loads(result.stdout)}


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--work-root", required=True, help="Existing directory for per-video jobs.")
    result.add_argument("--source-root", required=True, help="Existing directory containing original media.")
    commands = result.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="Create a job and fingerprint its source.")
    init.add_argument("video_id")
    init.add_argument("source", help="Path relative to the source root.")
    status = commands.add_parser("status", help="Show recorded progress and validate local file hashes.")
    status.add_argument("video_id")
    status.add_argument("--delivery-root", help="Check the recorded delivery against this directory.")
    register = commands.add_parser("candidate", help="Register existing candidate bytes and invalidate an older review.")
    register.add_argument("video_id")
    register.add_argument("path", help="Path relative to the job, below candidates/.")
    review = commands.add_parser("review", help="Record a human review for these candidate and report bytes.")
    review.add_argument("video_id")
    review.add_argument("--sha256", required=True, help="SHA-256 of the candidate that was reviewed.")
    review.add_argument("--reviewer", required=True)
    review.add_argument("--notes", required=True)
    review.add_argument("--confirm-reviewed", action="store_true", required=True, help="Confirm that you reviewed the candidate and issue report.")
    delivery = commands.add_parser("deliver", help="Copy the reviewed candidate under the original relative filename.")
    delivery.add_argument("video_id")
    delivery.add_argument("--delivery-root", required=True, help="Existing directory to receive the copy.")
    inspect = commands.add_parser("probe", help="Inspect media stream metadata with FFprobe.")
    inspect.add_argument("video_id")
    inspect.add_argument("--candidate", action="store_true")
    return result


def run(args):
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,63}", args.video_id):
        raise WorkflowError("Use a video ID of 1–64 uppercase letters, digits, dashes, or underscores.")
    relative_path(args.video_id)
    source_root = existing_root(args.source_root)
    work_root = existing_root(args.work_root)
    disjoint(source_root, work_root)
    job = work_root / args.video_id
    if args.command == "init":
        scoped_path(source_root, args.source)
        job.mkdir(exist_ok=True)
    check_node(job, directory=True)
    if args.command == "status":
        return job_status(args, source_root, work_root, job, load_manifest(job, args.video_id))
    if args.command == "probe":
        return probe(args, source_root, job, load_manifest(job, args.video_id))
    with job_lock(job):
        if args.command == "init":
            return init_job(args, source_root, job)
        manifest = load_manifest(job, args.video_id)
        if args.command == "candidate":
            return register_candidate(args, source_root, job, manifest)
        if args.command == "review":
            return record_review(args, source_root, job, manifest)
        return deliver(args, source_root, work_root, job, manifest)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        output = run(args)
    except (WorkflowError, OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
