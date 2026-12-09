# Notebooklm-Repair

A portable, **human/agent-in-the-loop** workflow for finding and fixing visual issues in educational videos, including videos made with NotebookLM or other tools. It covers narration-to-image alignment, missing or wrong illustrations, caption visibility, text and instructional contrast, local repair, independent review, hash-bound delivery and resuming interrupted work.

This repository does **not** provide an automatic end-to-end video-repair model. The included Python/FFmpeg tools provide safe building blocks and a synthetic demonstration. A person or capable agent must inspect the content, decide what to repair, produce appropriate assets, verify the output, and record an independent review. Complex motion tracking, inpainting, automatic transcription, AI image creation, perceptual audio review, and parallel scheduling are workflows described here, not implemented features.

## Start here

1. Read the [quick start](docs/quickstart.md), install Python 3.9+ and FFmpeg/FFprobe, and run the synthetic demo.
2. Read [QA and repair](docs/workflow.md), [evidence preparation](docs/media-preparation.md) and [verification and delivery](docs/verification.md) before using real videos.
3. Choose roles and models using [agent coordination](docs/agents-and-models.md); see [operations and recovery](docs/operations.md) for resources and resuming.
4. Use the [examples](docs/examples.md) and [templates](templates/) for reports and handoffs. The current user's instructions govern each job.

For concise Nepali guidance see [README.ne.md](README.ne.md).
Agent-specific entry points are [AGENTS.md](AGENTS.md) for shared/Codex guidance and [CLAUDE.md](CLAUDE.md) for Claude.

## Contents

- `tools/notebooklm_repair.py`: local per-video job, issue report, candidate hash, review assertion and no-overwrite delivery. The reviewer must actually perform the review. This reference CLI accepts changed candidates; it does not yet support delivering an unchanged source or a first-class HOLD state.
- `tools/media_helpers.py`: FFprobe, mechanical source/candidate verification, single-frame extraction, side-by-side image and a basic timed still-image overlay. The overlay copies source audio and re-encodes video with software H.264; source compatibility and visual quality must be checked. The verifier currently supports exactly one video and at most one audio stream.
- `examples/make_demo.py`: generates a small synthetic source and artwork locally, registers a candidate and creates an original-left/candidate-right image. It records **no review or delivery**.
- `tests/`: Python standard-library tests, some of which require FFmpeg and FFprobe.

Private source videos, user data, credentials, real transcripts, generated working files and final media stay outside this repository. See [.gitignore](.gitignore), but review every staged file: an ignore list alone does not protect privacy.

## Quick verification

```sh
python -B -m unittest discover -s tests -v
```

The tests use synthetic data; they do not prove quality for real lessons or validate every platform. See [verification.md](docs/verification.md) for the additional review and technical gates required for actual delivery.
