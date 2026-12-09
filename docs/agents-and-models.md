# Agents and model selection

## Roles

Use separate, non-overlapping video IDs. A coordinator keeps the manifest and resolves ambiguity; a visual QA worker examines the source and narration evidence; a repair worker performs one combined edit; an independent reviewer checks the exact candidate and evidence. Small teams and bounded batches reduce repeated context, duplicate claims and token use. Concurrent agents must not share writable state for the same video without an explicit lock/claim.

**Codex only:** the coordinator can assign separate QA, repair and review agents when the user authorizes delegation and the environment supports them. Use local tools for frame extraction, encode and mechanical checks; agents make evidence-backed visual judgments.

**Codex + Claude:** agree on source ID, ownership, evidence folder, current SHA, required next action and deadline in a concise local handoff. One side may coordinate while the other handles an independent role. Only one writer handles a given candidate. If Claude is unavailable, report that fact and use an authorized alternative; do not silently assume access or claim Claude collaborated. Check quota, billing and whether subagents are available on the selected surface before starting.

## Model and effort policy

Choose available models by measured job fit, not name alone. At the time this guide was written, examples are GPT-6.1 Terra for image-heavy review, GPT-6.2 Sol for routine coding/repair orchestration, GPT-6.2 Astra for difficult coordination or adjudication, Claude Sonnet for balanced work, and Claude Opus for more demanding reasoning. These are examples rather than hard-coded requirements; availability, names, prices, modalities and limits change. Use ChatGPT's built-in image model for new raster assets where appropriate and available; generating an asset is not itself visual QA.

Default to **medium effort** unless the user specifies otherwise. Escalate a difficult case only when the user's constraints and available budget allow it. Record provider, resolved model/version, effort, context setting, task, start/end, evidence coverage and outcome. Never assume that a model name means it received continuous video or heard audio. A 1M context is not a requirement; verify the actual client/provider capability and compaction behavior, and checkpoint rather than relying on one long conversation.

## Updating the policy for future models

1. Check current official [OpenAI model selection](https://developers.openai.com/api/docs/guides/model-selection), [Codex models](https://learn.chatgpt.com/docs/models), [Claude models](https://platform.claude.com/docs/en/models/overview) and [Claude Code model configuration](https://code.claude.com/docs/en/model-config).
2. Verify actual availability, modalities, usage limits and context on the specific account and client. Check [Codex usage](https://chatgpt.com/codex/settings/usage) and [Claude cost and usage](https://code.claude.com/docs/en/costs). Some Claude configurations can use [usage credits without interactive confirmation](https://code.claude.com/docs/en/model-config#fable-and-usage-credits); respect the user's spending/reset instructions.
3. Use a small, permissioned benchmark with known examples from different subjects, clean controls, short-lived caption events, missing images, contrast and narration mismatch. Compare issue recall, false alarms, timestamp accuracy, visible repair quality, reproducibility, latency and observed usage *per completed, reviewed video*. Record provenance and evidence; a small pilot cannot prove equivalence on all cases.
4. Change configuration for future work only after verifying results. Do not retroactively claim the new model reviewed older candidates. Do not blindly chase the highest effort or biggest context; a cheaper/faster configuration is acceptable only if it meets the same demonstrated quality bar.

## Limits and retries

If a quota is exhausted, stop repeatedly retrying. Save a concise handoff containing the model/effort, verified status, live or detached jobs, known failed tasks, current candidate hashes, actual delivery paths and holds. Never use a one-time reset, buy credits or switch model against the user's instructions. Resume on an authorized model or after the limit resets; do not claim background monitoring after an agent has stopped.
