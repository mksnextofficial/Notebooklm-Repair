# Prepare evidence from a local video

These commands are examples for **trusted local files**. They create private working evidence, not deliverables and not automated visual verdicts. Change paths deliberately, keep evidence outside Git, and do not overwrite the source. On Windows, run from PowerShell after configuring `$SourcePath` and `$WorkPath` as in [quickstart.md](quickstart.md).

## Probe and ordered contact sheets

```powershell
$InputVideo = Join-Path $SourcePath 'Math/Lesson01.mp4'
$Sheets = Join-Path $WorkPath 'LESSON-001/contact-sheets'
New-Item -ItemType Directory -Path $Sheets -Force | Out-Null
ffprobe -v error -show_format -show_streams -of json $InputVideo
ffmpeg -hide_banner -n -i $InputVideo -vf 'fps=1/2:start_time=0,scale=320:-2,tile=4x4' -fps_mode vfr -q:v 3 (Join-Path $Sheets 'sheet-%04d.jpg')
```

The `-n` option refuses to overwrite existing sheets; use a fresh job folder. With constant timing this samples roughly every two seconds, 16 tiles per sheet, so sheet 1 spans approximately 0–30 seconds, sheet 2 approximately 32–62 seconds, and so on. Tile order is left-to-right then top-to-bottom. Verify exact timestamps and any uncertain frame with `media_helpers.py frame SOURCE --at SECONDS --out NEW.png`; the sheet does not burn timestamps into its pixels. Variable-frame-rate sources, long stills, cuts, or transient captions require additional scene-change detection and dense sampling. Check every sheet, not just the first or last one.

Equivalent Linux/macOS command with explicitly selected absolute paths:

```sh
mkdir -p "$work/LESSON-001/contact-sheets"
ffmpeg -hide_banner -n -i "$source/Math/Lesson01.mp4" -vf 'fps=1/2:start_time=0,scale=320:-2,tile=4x4' -fps_mode vfr -q:v 3 "$work/LESSON-001/contact-sheets/sheet-%04d.jpg"
```

## Mechanical cues

```powershell
ffmpeg -hide_banner -i $InputVideo -vf 'blackdetect=d=1:pix_th=0.1' -an -f null NUL
ffmpeg -hide_banner -i $InputVideo -vf 'freezedetect=n=-50dB:d=2' -an -f null NUL
ffmpeg -hide_banner -i $InputVideo -af 'silencedetect=n=-45dB:d=2' -vn -f null NUL
```

On Linux/macOS use `-f null -` instead of `NUL`. Thresholds above are starting points, not pass/fail rules: a title card can be static intentionally, quiet narration may not be silence, and a defective scene need not be black. Capture the console output to a private log if needed, inspect any intervals in context, and check exit codes. The included tools do not automatically create or interpret these logs.

## Narration evidence

If permitted, extract audio for a local transcription or listening workflow:

```powershell
$AudioPath = Join-Path $WorkPath 'LESSON-001/narration.wav'
ffmpeg -hide_banner -n -i $InputVideo -map 0:a:0 -vn -ac 1 -ar 16000 $AudioPath
```

Use your approved local or connected transcription tool and record the model, language, timestamps, source hash and uncertainty. For Nepali or other difficult audio, smaller chunks (about 10–15 seconds with overlap) can help; verify boundaries and words in audio. Speech-to-text is not bundled here. A local option is described in [OpenAI Whisper's repository](https://github.com/openai/whisper); installation/model downloads require the user's own choice and network access. Sending audio to an external service shares its content: use only a service and account the user authorizes. Never claim listening based only on a transcript.

## Focused evidence after repair

Use `media_helpers.py compare SOURCE CANDIDATE --at SECONDS --out comparison.png` for source-left/candidate-right frames. Extract additional frames immediately before and after edits and throughout fades/movement. Check text at native resolution if the comparison is too small. Then perform the technical and independent review in [verification.md](verification.md). The helper's `verify` output is mechanical evidence only; it does not mean the video is visually correct.
