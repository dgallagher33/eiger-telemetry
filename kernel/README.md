# Kernel workflow tooling

This directory contains **read-only preparation tools** for Eiger kernel experiments. It does not build, install, sign, boot, or remove a kernel.

## `eiger-kernel-preflight`

Generate a machine-readable provenance artifact before a build:

```sh
kernel/bin/eiger-kernel-preflight \
  --source ~/src/linux-eiger-packaging/kernel/src/linux-* \
  --config ~/src/linux-eiger-packaging/kernel/src/linux-*/.config \
  --output experiments/<experiment-id>/candidate-preflight.json \
  --baseline-label surface-6.19.8 \
  --candidate-label eiger-6.19.8-r1 \
  --strict
```

It validates safe experiment labels, source-tree structure, the supplied kernel configuration hash, source Git identity/dirty state, required build-tool availability, and output-filesystem free space. It writes an atomic JSON artifact.

`--strict` exits nonzero if any required build tool is unavailable. The tool never invokes a build command, `sudo`, package manager, bootloader, signer, or telemetry collector.

Required tools are `make`, `gcc`, `bc`, `bison`, `flex`, and `pahole`. `clang` and `ccache` are recorded as optional. The exact package recipe may require additional dependencies; treat its pinned PKGBUILD as authoritative.

See [`../docs/kernel-development-workflow.md`](../docs/kernel-development-workflow.md) for the complete build, boot, measurement, review, and rollback process.
