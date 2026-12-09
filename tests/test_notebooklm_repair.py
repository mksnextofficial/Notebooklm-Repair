import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "tools" / "notebooklm_repair.py"
VIDEO_ID = "DEMO-001"
SOURCE = "unit/lesson.mp4"
CANDIDATE = "candidates/repair-v1.mp4"
ORIGINAL = b"synthetic original content"
REPAIRED = b"synthetic candidate content"


class RepairWorkflowTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.work = root / "work"
        self.source_root = root / "source"
        self.delivery_root = root / "delivery"
        for folder in (self.work, self.source_root, self.delivery_root):
            folder.mkdir()
        self.source = self.source_root / SOURCE
        self.source.parent.mkdir()
        self.source.write_bytes(ORIGINAL)
        self.job = self.work / VIDEO_ID
        self.candidate = self.job / CANDIDATE
        self.issues = self.job / "issues.json"
        self.manifest = self.job / "manifest.json"
        self.destination = self.delivery_root / SOURCE
        self.digest = hashlib.sha256(REPAIRED).hexdigest()

    def cli(self, command, *args, error=None):
        result = subprocess.run(
            [
                sys.executable, str(SCRIPT), "--work-root", str(self.work),
                "--source-root", str(self.source_root), command, VIDEO_ID, *args,
            ],
            capture_output=True, text=True, timeout=70,
        )
        if error:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(error, result.stderr)
            return None
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def register(self):
        self.cli("init", SOURCE)
        self.candidate.write_bytes(REPAIRED)
        return self.cli("candidate", CANDIDATE)

    def review(self, error=None, digest=None, confirm=True):
        args = [
            "--sha256", digest or self.digest, "--reviewer", "Sample reviewer",
            "--notes", "Watched the synthetic fixture and checked affected intervals.",
        ]
        if confirm:
            args.append("--confirm-reviewed")
        return self.cli("review", *args, error=error)

    def complete_issues(self):
        self.issues.write_bytes((REPO / "examples" / "issues.example.json").read_bytes())

    def deliver(self, error=None, root=None):
        return self.cli("deliver", "--delivery-root", str(root or self.delivery_root), error=error)

    def test_complete_resume_and_idempotent_delivery(self):
        self.assertEqual(self.register()["state"], "candidate_registered")
        self.assertEqual(self.cli("init", SOURCE)["state"], "already_initialized")
        self.assertEqual(self.cli("status")["state"], "awaiting_review")
        self.deliver(error="Record a human review")
        self.complete_issues()
        self.assertEqual(self.review()["state"], "review_recorded")
        self.assertEqual(self.review()["state"], "already_reviewed")
        self.assertEqual(self.cli("candidate", CANDIDATE)["state"], "already_registered")
        self.assertEqual(self.cli("status")["state"], "reviewed")
        self.assertEqual(self.deliver()["state"], "delivered")
        self.assertEqual(self.deliver()["state"], "already_delivered")
        status = self.cli("status", "--delivery-root", str(self.delivery_root))
        self.assertEqual(status["state"], "delivered")
        self.assertEqual(set(status["integrity"]), {"source", "candidate", "reviewed_report", "delivery"})
        self.assertEqual(self.destination.read_bytes(), REPAIRED)
        self.assertEqual(self.source.read_bytes(), ORIGINAL)
        self.assertEqual(self.candidate.read_bytes(), REPAIRED)
        self.assertEqual(list(self.destination.parent.iterdir()), [self.destination])

    def test_review_requires_complete_issues_explicit_confirmation_and_matching_bytes(self):
        self.register()
        self.review(error="Complete the issues.json assessment")
        self.complete_issues()
        self.review(digest="0" * 64, error="does not match")
        self.review(confirm=False, error="--confirm-reviewed")
        data = json.loads(self.issues.read_text(encoding="utf-8"))
        data["issues"][0]["disposition"] = "open"
        self.issues.write_text(json.dumps(data), encoding="utf-8")
        self.review(error="Resolve VIS-01")
        self.assertEqual(self.cli("status")["state"], "awaiting_review")

    def test_changed_candidate_source_or_report_blocks_delivery(self):
        self.register()
        self.complete_issues()
        self.review()
        self.candidate.write_bytes(b"mutated candidate")
        self.deliver(error="SHA-256 changed")
        self.assertEqual(self.cli("status")["state"], "needs_attention")
        self.candidate.write_bytes(REPAIRED)
        self.source.write_bytes(b"mutated original")
        self.deliver(error="SHA-256 changed")
        self.source.write_bytes(ORIGINAL)
        with self.issues.open("ab") as stream:
            stream.write(b"\n")
        self.deliver(error="issue report changed")
        self.assertFalse(self.destination.exists())

    def test_new_candidate_invalidates_review(self):
        self.register()
        self.complete_issues()
        self.review()
        other = self.job / "candidates" / "repair-v2.mp4"
        other.write_bytes(b"a second candidate")
        self.cli("candidate", "candidates/repair-v2.mp4")
        self.deliver(error="Record a human review")
        self.assertEqual(self.cli("status")["state"], "awaiting_review")

    def test_existing_destination_is_preserved_and_matching_copy_can_resume(self):
        self.register()
        self.complete_issues()
        self.review()
        self.destination.parent.mkdir()
        self.destination.write_bytes(b"preexisting different output")
        self.deliver(error="SHA-256 changed")
        self.assertEqual(self.destination.read_bytes(), b"preexisting different output")
        self.destination.write_bytes(REPAIRED)
        initial_mtime = self.destination.stat().st_mtime_ns
        self.assertEqual(self.deliver()["state"], "delivered")
        self.assertEqual(self.destination.stat().st_mtime_ns, initial_mtime)
        self.destination.unlink()
        self.deliver(error="Missing path")
        self.assertFalse(self.destination.exists())

    def test_malicious_paths_and_overlapping_roots_are_rejected(self):
        for path in ("../lesson.mp4", "../unit/lesson.mp4", "C:\\lesson.mp4", "/lesson.mp4",
                     "unit/./lesson.mp4", "unit/lesson.mp4:stream", "unit/NUL.mp4"):
            with self.subTest(path=path):
                self.cli("init", path, error="Unsafe relative path")
        self.assertFalse(self.job.exists())
        self.register()
        for path in ("../lesson.mp4", "candidates/../issues.json", "unit/lesson.mp4"):
            with self.subTest(path=path):
                self.cli("candidate", path, error="path")
        self.complete_issues()
        self.review()
        self.deliver(root=self.source_root, error="roots must be disjoint")
        self.deliver(root=self.work, error="roots must be disjoint")
        self.assertEqual(self.source.read_bytes(), ORIGINAL)
        self.assertFalse(self.destination.exists())

    def test_symlink_or_junction_escape_is_rejected(self):
        def link_directory(link, target):
            if os.name == "nt":
                import _winapi
                _winapi.CreateJunction(str(target), str(link))
            else:
                link.symlink_to(target, target_is_directory=True)

        outside = self.delivery_root / "outside"
        outside.mkdir()
        outside_video = outside / "lesson.mp4"
        outside_video.write_bytes(b"outside bytes")
        link_directory(self.source_root / "redirect", outside)
        self.cli("init", "redirect/lesson.mp4", error="Expected a regular directory")
        self.register()
        link_directory(self.candidate.parent / "redirect", outside)
        self.cli("candidate", "candidates/redirect/lesson.mp4", error="Expected a regular directory")
        self.complete_issues()
        self.review()
        link_directory(self.destination.parent, outside)
        self.deliver(error="Expected a regular directory")
        self.assertEqual(outside_video.read_bytes(), b"outside bytes")

    def test_duplicate_or_mutating_commands_cannot_bypass_job_lock(self):
        self.register()
        self.complete_issues()
        lock = self.job / ".lock"
        lock.mkdir()
        self.review(error="Job is locked")
        self.assertEqual(self.cli("status")["state"], "awaiting_review")
        lock.rmdir()
        self.assertEqual(self.review()["state"], "review_recorded")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg and FFprobe are optional")
    def test_probe_uses_actual_synthetic_video(self):
        self.source.unlink()
        encoded = subprocess.run(
            [
                shutil.which("ffmpeg"), "-v", "error", "-f", "lavfi", "-i",
                "color=c=black:s=64x48:d=1", "-c:v", "mpeg4", "-n", str(self.source),
            ],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(encoded.returncode, 0, encoded.stderr)
        self.cli("init", SOURCE)
        result = self.cli("probe")
        stream = result["media"]["streams"][0]
        self.assertEqual((stream["codec_type"], stream["width"], stream["height"]), ("video", 64, 48))
        self.assertAlmostEqual(float(result["media"]["format"]["duration"]), 1, places=2)


if __name__ == "__main__":
    unittest.main()
