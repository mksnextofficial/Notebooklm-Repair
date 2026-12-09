# Video QA and repair workflow

This is an agent-assisted workflow: models and people must actually inspect frames and narration evidence. The included scripts help manage files and demonstrate a simple overlay; they do not detect defects, produce a full automated repair, certify perceptual quality, listen to audio, or replace an editor. Follow the current user's scope and instructions first.

## 1. Inventory and initial QA

1. Choose separate source, working and delivery roots. Preserve the source file and record its relative path, SHA-256, dimensions, rate, duration, codec and audio properties. Do not import private media into Git.
2. Decode the whole file and record failures. Create ordered, timestamped contact sheets; check every sheet in order alongside every transcript segment. Use scene-change and short-frame sampling in static-looking areas, and extract dense native-resolution frames around suspected events and their boundaries. A uniform two-second sample can miss a brief caption.
3. Use an existing transcript only when its source identity and timing still match. ASR is approximate, particularly for Nepali; use short chunks (for example 10–15 seconds) and compare uncertain words with the actual audio. Record whether a human or audio-capable tool listened; a transcript is not listening.
4. For each issue record timestamp, duration, region, severity, expected learning content, actual visual, evidence path, transcript context and a concrete fix. Separate material learning/visibility defects from harmless decorative differences. Mark unclear cases for a decision. Never infer that a model watched a full video from a handful of sampled frames.

For runnable FFmpeg examples to create contact sheets, detect possible black/frozen/silent intervals and extract audio, see [media-preparation.md](media-preparation.md).

Typical material issues: an empty narrated illustration; a label cut off by the frame; an image of the wrong object/person; an unreadable caption; low-contrast instructional line or symbol; misspelling that changes meaning; or a scene missing during the explanation. For text, evaluate encoded stroke cores against the actual background at normal viewing size; 4.5:1 for typical small text and 3:1 for large text/instructional graphics are useful starting points. Distinguish decorative background shapes from the actual question punctuation and check local requirements. These are practical guides, not a promise of accessibility compliance.

## 2. Plan once and fix together

Resolve all material findings for a video in one repair plan. Prefer existing suitable artwork or frames; use a scene-matched generated asset only when useful. Inspect generated details, especially spelling, anatomy, cultural content and safety. Preserve visible captions, branding, lesson meaning, source timing and audio unless a change is explicitly necessary and documented. When modifying animated content, follow the object through its motion and fades, rather than applying an untracked static rectangle.

The included `media_helpers.py overlay` is a **simple still-image overlay**, not a general-purpose editing engine. It will not inpaint, track objects, correct text automatically or determine whether an image fits a scene. For complex work, use an appropriate editor or script, keep its source and use the same gates below. Render to a new candidate path; never render over the original. If FFmpeg or an encoder fails, preserve the log and identify whether encoding actually started before deciding whether a new attempt is a repair round.

## 3. Focused independent review

Have another reviewer check the *exact candidate hash* against the QA issue list and repair plan. Inspect original and candidate at each relevant moment, start/end, fades, cuts and animated phases; inspect at full resolution for small text. Reuse valid source and technical evidence only if it belongs to the same bytes, timing and edit coverage. Confirm the replacement matches narration; review generated images and spelling. Check both success and any repair-introduced artifacts. See [verification.md](verification.md).

Record PASS, FAIL or HOLD, current hash, reviewer identity, coverage, remaining minor issues and explicitly whether continuous playback or audio listening occurred. If a real material issue remains, make **one targeted correction**, then check the corrected bytes. If unresolved, HOLD and continue with the next video. Do not lower quality gates merely to increase the final count, and do not start extra cycles to improve an already-legible decorative element.

## 4. Deliver and resume

After a hash-bound independent PASS, stage a new copy at the requested delivery location and verify the copy hash and technical checks. Preserve source folder structure and do not overwrite existing files. Record the delivery destination and hash. A moved delivery remains delivered: update the delivery record after verifying the new copy; do not regenerate a video simply because an old path disappeared. The reference CLI demonstrates state and hash gates but does not replace technical or perceptual review.

For a restart, reconcile manifests, candidates, review records, held items, live jobs and actual destination files before starting any work. A successful render is not a review PASS; a process that is queued, failed or detached is not a completed repair. See [operations.md](operations.md).
