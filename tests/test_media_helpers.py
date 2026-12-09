import hashlib
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location("media_helpers", Path(__file__).parents[1] / "tools" / "media_helpers.py")
media = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(media)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg and ffprobe required")
class MediaFixtureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.src, self.art = self.root / "source.mp4", self.root / "image.png"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=blue:s=160x90:r=10:d=4", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(self.src)], check=True)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=30x30", "-frames:v", "1", "-threads", "1", str(self.art)], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def audio_digest(self, path):
        p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path), "-map", "0:a:0", "-c", "copy", "-f", "hash", "-hash", "sha256", "-"], check=True, capture_output=True)
        return p.stdout.strip()

    def pixel(self, path, at):
        p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", str(at), "-i", str(path), "-vf", "crop=2:2:25:25,format=rgb24", "-frames:v", "1", "-f", "rawvideo", "-"], check=True, capture_output=True)
        return tuple(p.stdout[:3])

    def test_overlay_is_bounded_and_preserves_audio(self):
        before = hashlib.sha256(self.src.read_bytes()).hexdigest()
        out = self.root / "candidate.mp4"
        media.overlay(self.src, self.art, out, 1, 3, 20, 20, 30, 30)
        self.assertEqual(before, hashlib.sha256(self.src.read_bytes()).hexdigest())
        self.assertEqual(self.audio_digest(self.src), self.audio_digest(out))
        self.assertGreater(self.pixel(out, 2)[0], 150)  # red overlay visible
        self.assertGreater(self.pixel(out, .5)[2], 150)  # original blue remains outside window
        self.assertGreater(self.pixel(out, 3.5)[2], 150)  # original blue returns after the window
        source_video = next(s for s in media.probe(self.src)["streams"] if s["codec_type"] == "video")
        result_video = next(s for s in media.probe(out)["streams"] if s["codec_type"] == "video")
        for key in ("width", "height", "r_frame_rate", "nb_frames", "pix_fmt"):
            self.assertEqual(source_video[key], result_video[key])
        result = media.verify(self.src, out)
        self.assertTrue(result["ok"], result)
        self.assertTrue(result["checks"]["audio_packets_identical"])
        self.assertIn("no visual review", result["scope"])
        silent = self.root / "missing-audio.mp4"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(out), "-map", "0:v:0", "-c", "copy", str(silent)], check=True)
        rejected = media.verify(self.src, silent)
        self.assertFalse(rejected["ok"])
        self.assertFalse(rejected["checks"]["same_audio_stream_count"])
        with self.assertRaises(ValueError):
            media.verify(self.src, self.src)
        with self.assertRaises(FileExistsError):
            media.overlay(self.src, self.art, out, 1, 3, 20, 20, 30, 30)
        self.assertTrue(out.is_file())

    def test_frames_comparison_and_bad_bounds(self):
        out = self.root / "candidate.mp4"
        media.overlay(self.src, self.art, out, 1, 3, 20, 20, 30, 30)
        frame = media.frame(out, 2, self.root / "frame.png")
        side = media.comparison(self.src, out, 2, self.root / "comparison.png")
        self.assertGreater(frame.stat().st_size, 0)
        self.assertGreater(side.stat().st_size, 0)
        with self.assertRaises(ValueError):
            media.overlay(self.src, self.art, self.root / "bad.mp4", 1, 3, 150, 80, 30, 30)
        self.assertFalse((self.root / "bad.mp4").exists())


if __name__ == "__main__":
    unittest.main()
