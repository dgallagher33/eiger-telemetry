# Eiger Telemetry Project Rules

## Scope

Build a repeatable, read-only telemetry and benchmark harness for the Surface Book 2. Do not add tuning behavior to collectors.

## Non-negotiable safety rules

- Never change sysfs/procfs power settings, governors, sysctls, module state, or kernel state from collection commands.
- Never use `powertop --auto-tune`.
- Never poll `nvidia-smi` during idle-power experiments.
- Suspend tests must be operator-gated until explicitly approved.
- Do not collect secrets or unrelated personal data.
- Preserve raw artifacts; reports must be reproducible from them.
- Kernel workflow tools must not install packages, sign UKIs, edit Limine, set a boot default, or boot a candidate without explicit human approval.
- Preserve the known-good `linux-surface` package and boot entry while testing separately named `linux-eiger` candidates.

## Workflow

- Work only in an assigned isolated worktree and branch.
- Add or update tests with code changes.
- Run documented shell/Python validation before requesting review.
- Reviewers independently verify behavior and evidence.
- Only the human owner merges to `main` or publishes releases.

## Definition of done

A change has a clear acceptance criterion, tests or a documented reason tests are impossible, deterministic output where applicable, updated documentation/schema, and reviewer approval. Live-machine claims require actual captured evidence and must state permission or availability limitations.
