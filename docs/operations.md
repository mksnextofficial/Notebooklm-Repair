# Operating and recovering a batch

Choose separate source, work and output directories. Keep media and runtime state outside Git. Use [workflow.md](workflow.md) for the full gates. Start with a single video from each of two or three subjects, inspect before/after examples, then scale only if the user asks.

## Safe concurrency

Record an exclusive claim (video ID, worker, role, start time, candidate hash if known) before assigning; reconcile stale claims with process liveness. The reference CLI uses a per-job directory lock for its own mutating commands. It is not a distributed claim system and cannot lock external editors or manually modified files. Use one coordinator and isolated paths; remove a stale lock only after confirming no process owns it. Different workers may inspect different videos concurrently.

Pick the number of render workers based on actual CPU, free RAM, available VRAM, storage, disk speed and responsiveness, not the theoretical specifications. Monitor periodically; reduce or pause work if headroom is low. Example starting policy: reserve at least 8 GB RAM, keep CPU below a sustained 85–90%, and reserve at least 50 GB disk (or more when projected outputs require it). These are adjustable examples, not universal safe thresholds. The reference tools do **not** enforce resource limits: use an external scheduler or a single render at a time. GPU encoders depend on local drivers; the helper defaults to software H.264, which must be evaluated for source compatibility.

## Stop and resume

1. Inspect the job's original hash, current candidate and candidate hash, last QA, review, delivery record, live processes and logs. Check actual output location; moved files may no longer be at a historic path.
2. Identify what was *actually completed*: an interrupted render, a queued command, a completed candidate, a reviewed PASS, a HOLD and a delivered output are different states. Do not issue duplicate work for a still-running detached job.
3. Check whether a stored review is bound to the current candidate bytes. If not, it is stale. Keep superseded evidence; do not overwrite logs merely to make the status look complete.
4. Resume at the earliest incomplete step. Save a handoff describing known failures, open decisions, remaining budgets, model/effort, assets and every live or pending job. A technical command retry after a failure before encoding is not the same as a second creative repair; record what happened.

## Common problems

- **Missing FFmpeg / encoder:** install from the [official FFmpeg download page](https://ffmpeg.org/download.html), restart the terminal and run `ffmpeg -version` and `ffprobe -version`. The overlay example requires `libx264`; run `ffmpeg -encoders` to check it. Use a suitable local encoder only after verifying format and quality.
- **No `os.link` support:** the included safe publication code may refuse a filesystem that cannot create hard links. Use a compatible local working volume, then a verified delivery method suitable for the destination. Do not silently disable the no-overwrite check.
- **No source or destination found:** choose the correct roots and mount the drive. Paths in old reports may be historical. Do not copy over an existing file or mark an unverified output as done.
- **Unicode or Windows paths:** pass paths as quoted command-line arguments. Use UTF-8 for reports and JSON. Avoid shell command substitution in filenames; scripts pass argument arrays to FFmpeg rather than executing shell strings.
- **Quota or authentication:** use the provider's official UI; never paste secrets into reports or Git. A denied permission, reset or purchase is not approval. Save the current state and report the limitation.
- **Artifacts at cuts:** extract dense frames before, during and after the transition; modify the timing/region in one bounded correction and review the new hash. Do not endlessly loop.
- **No perceptual audio tool:** retain source audio unchanged and verify its identity, or hold an audio-edited item until someone can listen. Do not state that ASR equals listening.

## Git hygiene

Commit only instructions, synthetic examples, templates, code and tests. Before push inspect `git status`, file list and staged diff; scan for secrets, personal paths and private media. `.gitignore` is a convenience, not a complete privacy or security boundary. Never commit access tokens, raw transcripts, original footage, candidate videos or evidence from a private project.
