# Eiger Telemetry

A read-only, repeatable telemetry and benchmarking harness for kernel and power-efficiency experiments on the Surface Book 2.

## Status

Project bootstrap. The implementation plan is in `docs/plan/eiger-telemetry.md`.

## Principles

- Observation only: collectors must not tune the system or change kernel/power policy.
- Preserve raw data and provenance; derive summaries offline.
- Record unsupported interfaces explicitly as unavailable.
- Compare repeated, controlled runs—not impressions.
- Human approval is required for suspend tests, kernel changes, merges, and releases.

## Planned scenarios

Idle, browse, video, burst, and suspend/S0ix. AutoFDO/perf profiling is deliberately deferred until workload definitions are stable.

## Kernel development workflow

A safe Arch/linux-surface → `linux-eiger` build, Secure-Boot/Limine boot, benchmark, review, and rollback workflow is in [`docs/kernel-development-workflow.md`](docs/kernel-development-workflow.md). Its read-only build-provenance preflight tool is documented in [`kernel/README.md`](kernel/README.md).

## Delivery workflow

Work is managed on the Hermes Kanban board and implemented in isolated worktrees. Changes flow through PM specification, implementation, independent QA/review, and a human merge gate. See `AGENTS.md` and `CONTRIBUTING.md`.
