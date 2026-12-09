# Verification and honest evidence

The initial QA, actual edit, independent visual review and copy verification are separate steps. A hash does not measure visual quality; a model verdict without a hash does not identify which bytes were reviewed. Review start/end hashes should match the candidate that is delivered.

## Technical checks

- Check source and output with `ffprobe`: resolution, frame rate, pixel format, frame count, duration, audio codec, sample rate and channel count. Explicitly record justified deviations. Video repair tools may re-encode; measure quality on representative moving and textured frames rather than assuming unchanged pixels.
- Decode the complete output, for example `ffmpeg -v error -i CANDIDATE.mp4 -f null -`. Check exit code and errors. Do not infer a clean decode from an encoder exit alone.
- If no audio edit is intended, compare SHA-256 of the encoded audio packet stream and/or decoded PCM; report exactly what was checked. Simple stream copy should preserve the audio bitstream, but verify it. If audio is changed, list exact windows, timing shifts and reason, confirm words and sync, and obtain perceptual listening from an appropriate reviewer/tool; ASR and waveform metrics alone cannot certify that it sounds natural. If the required listening is unavailable, HOLD rather than pretending it occurred.
- For edited intervals, compare source and candidate outside intended regions and at boundaries. A sampled check is sampled; do not call it an all-frame comparison. For full comparisons, confirm matching frame count, time bases, frame order and end-of-stream on both sides. Bind comparison records to both hashes. PSNR is a lossy-encoding indicator, not proof of exact pixel identity.
- Compare representative stills at the same timestamps. For moving overlays or transient captions inspect more densely around motion, entry, exit and scene cuts. Label the source and candidate, and preserve evidence and scope.

## Delivery gate

1. No unresolved hold; all material defects resolved or explicitly accepted by a responsible reviewer.
2. Independent PASS refers to candidate SHA-256. Verify candidate hash immediately before copy and copy hash after staging.
3. Preserve relative source path, do not overwrite, and only publish a validated copy. Record destination, source/candidate/review hashes, timestamps, checks, tool version, and any remaining limits.
4. If a result changes after PASS, the old verdict does not apply. If review of all required windows or checks was not possible, record HOLD or incomplete rather than inventing a PASS.

The example CLI demonstrates a local candidate/review/hash gate, and does not automatically run all checks above. Its `--confirm-reviewed` flag records the operator's assertion; it is not evidence that the operator or model actually looked.

For the common case with exactly one video stream and at most one audio stream, the optional helper runs a full candidate-video decode, counts frames in both files, compares core stream properties and duration, hashes first audio packets if present, and records file hashes before and after the check:

```sh
python tools/media_helpers.py verify SOURCE.mp4 CANDIDATE.mp4
```

It returns nonzero on failed checks or unsupported stream layouts. This verifies neither perceptual audio nor the visual content, timing of narration against visuals, every audio frame's decodability, captions/subtitles, all metadata, colour appearance, nor pixel identity. It checks container duration rather than every stream's individual duration. Use dedicated tools or a qualified reviewer when these matter. An intentional audio change fails its bit-identity check and needs the separate audio review above. FFmpeg/FFprobe implementations and codecs vary by machine.
