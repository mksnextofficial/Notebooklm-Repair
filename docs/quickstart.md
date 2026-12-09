# Quick start: another computer

## Prerequisites

- Python **3.9 or later**, Git and a terminal. The reference CLI uses only the Python standard library.
- FFmpeg and FFprobe on `PATH`, with `libx264` for the sample overlay. Check `python --version`, `ffmpeg -version`, `ffprobe -version`, and `ffmpeg -encoders`. Download FFmpeg from its [official page](https://ffmpeg.org/download.html). On Windows, if `python` is unavailable, use the Python Launcher (`py -3`) in the commands below.
- Enough local space for working candidates and outputs. An image-capable reviewer and a way to check narration/audio are needed for real lessons; they are not bundled. When using AI providers, configure authentication through their official apps/CLIs and never put keys in this repository.
- These helpers work with trusted local media and a local filesystem. The sample overlay publishes via an atomic hard link: it stops if the volume does not support hard links. Verify original technical properties and full decode after any edit; a successful sample encode alone is not final QA.

Clone the private repository with the GitHub URL you were given and enter its directory. Private repository access requires signing in to an authorized GitHub account through GitHub Desktop, Git Credential Manager, or an appropriately configured SSH key; do not put passwords or tokens in the URL, commands, or repository. If Git cannot authenticate, sign in through the approved Git tool on that computer and retry. Run commands below from the cloned directory. No course media is included.

## Windows PowerShell: synthetic sample

The demo creates a new directory below your temporary directory; it does not delete any existing directory. It uses a blue video, tone and a red square, not a real lesson. It saves `comparison.png` with **original left, candidate right**.

```powershell
$DemoPath = Join-Path $env:TEMP ("notebooklm-demo-" + [guid]::NewGuid())
python examples/make_demo.py $DemoPath
$SourcePath = Join-Path $DemoPath 'source'
$WorkPath = Join-Path $DemoPath 'work'
$DeliveryPath = Join-Path $DemoPath 'output'
Start-Process (Join-Path $DemoPath 'comparison.png')
python tools/notebooklm_repair.py --source-root $SourcePath --work-root $WorkPath status DEMO-001
```

The status should say `awaiting_review`. The demo does **not** record a PASS. Inspect the candidate, original and comparison, including entry and exit around 1 and 3 seconds. For this synthetic example only, after inspection copy the example issue report into the *demo's* job folder and adjust it to match your actual observations. Use your name/role and honest notes; this command is an operator assertion, not automated quality assurance.

```powershell
Copy-Item examples/demo-issues.example.json (Join-Path $WorkPath 'DEMO-001/issues.json')
$CandidatePath = Join-Path $WorkPath 'DEMO-001/candidates/example.mp4'
$CandidateHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $CandidatePath).Hash.ToLower()
python tools/notebooklm_repair.py --source-root $SourcePath --work-root $WorkPath review DEMO-001 --sha256 $CandidateHash --reviewer 'demo-reviewer' --notes 'Synthetic sample inspected; scope recorded in issues report.' --confirm-reviewed
python tools/notebooklm_repair.py --source-root $SourcePath --work-root $WorkPath deliver DEMO-001 --delivery-root $DeliveryPath
python tools/notebooklm_repair.py --source-root $SourcePath --work-root $WorkPath status DEMO-001 --delivery-root $DeliveryPath
```

Expected: the synthetic output is `output/example.mp4`, and status reports a matching delivery. The original remains in `source`. Repeating the same delivery verifies and reuses the existing matching copy; a different existing destination is preserved and the command fails. A changed source, candidate or issue report blocks delivery. Remove a demo directory only when you have identified and no longer need it; there is no cleanup command in this repository.

## Linux / macOS

Use the same scripts; Python may be `python3`. For the demo, use a **not-yet-existing** directory and open `comparison.png` with your normal image viewer:

```sh
demo_parent="$(mktemp -d)"
demo_path="$demo_parent/demo"
python3 examples/make_demo.py "$demo_path"
python3 tools/notebooklm_repair.py --source-root "$demo_path/source" --work-root "$demo_path/work" status DEMO-001
```

After actual review, copy and edit `examples/demo-issues.example.json` to `"$demo_path/work/DEMO-001/issues.json"`, compute the candidate SHA-256 with `sha256sum` (Linux) or `shasum -a 256` (macOS), and use `review` and `deliver` with the same arguments as above. POSIX publication requires hard links on the destination filesystem. A file is never overwritten by default.

## Using real input

Create three **existing, disjoint** directories (source, work, output) outside the repository. Put original media under source; never edit it. Example PowerShell commands using your chosen paths:

```powershell
$SourcePath = 'D:\MyVideoSource'
$WorkPath = 'D:\MyVideoWork'
$DeliveryPath = 'E:\MyFinalVideos'
python tools/notebooklm_repair.py --source-root $SourcePath --work-root $WorkPath init LESSON-001 'Math/Lesson01.mp4'
python tools/notebooklm_repair.py --source-root $SourcePath --work-root $WorkPath probe LESSON-001
```

IDs use uppercase letters, numbers and hyphens; the source argument is relative to the source root. Read [workflow.md](workflow.md), document the actual initial QA and make a candidate under `work/LESSON-001/candidates/` with the same extension. Fill its local `issues.json`: `assessment` must be `complete`, and every issue must have an ID, increasing start/end seconds, description, `fixed` or `accepted` disposition and resolution. For a complete QA with no issues, an empty issues list is possible; **this reference tool still requires a changed candidate** and cannot deliver the original unchanged file. Record unchanged-pass handling separately.

For a simple still-image overlay, this example creates a **new candidate**, not a final:

```powershell
python tools/media_helpers.py overlay (Join-Path $SourcePath 'Math/Lesson01.mp4') 'D:\MyAssets\illustration.png' --out (Join-Path $WorkPath 'LESSON-001/candidates/Lesson01.mp4') --start 10 --end 15 --x 200 --y 100 --width 400 --height 300
python tools/notebooklm_repair.py --source-root $SourcePath --work-root $WorkPath candidate LESSON-001 'candidates/Lesson01.mp4'
python tools/media_helpers.py compare (Join-Path $SourcePath 'Math/Lesson01.mp4') (Join-Path $WorkPath 'LESSON-001/candidates/Lesson01.mp4') --at 12 --out (Join-Path $WorkPath 'LESSON-001/comparison.png')
python tools/media_helpers.py verify (Join-Path $SourcePath 'Math/Lesson01.mp4') (Join-Path $WorkPath 'LESSON-001/candidates/Lesson01.mp4')
```

The box and time values are examples: change them for the specific video and inspect all edit boundaries, captions, narrative meaning and encoded output. The overlay has hard on/off timing, no object tracking or fade and is not suitable for every scene. The helper verifier supports one video stream and at most one audio stream and checks only the mechanical properties described in [verification.md](verification.md); it is not visual or listening QA. `media_helpers.py frame`, `compare`, `probe`, and `verify` have `--help`. Use an independent reviewer, compute the candidate hash, record review and deliver as shown in the demo. This CLI does not automatically enforce reviewer independence or a HOLD, so record and respect them in your local workflow before calling `review`.
