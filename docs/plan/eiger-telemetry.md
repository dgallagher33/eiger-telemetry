# Eiger Telemetry Collection Implementation Plan

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Build a read-only, versioned, repeatable telemetry and benchmark harness for the Surface Book 2 that can measure idle power, suspend behavior, wakeups, runtime power management, thermals, and workload performance across kernel experiments.

**Architecture:** Use a small Bash capture script as the privileged-observation boundary and stable machine-readable TSV/JSON/text artifacts as the raw dataset. Separate immutable system fingerprints, benchmark-run capture, workload definitions, and offline analysis so collection never mutates system settings and analysis can be rerun later. Every run records collector version/hash, host state, kernel identity, timing metadata, and explicit experimental controls.

**Tech Stack:** Bash, coreutils, procfs/sysfs, `turbostat`, optional `powertop` report mode, `perf` only for a later profiling phase, `systemd-run`/systemd services or timers where useful, Python standard library for offline aggregation and statistical summaries, Git for collector versioning.

---

## Scope and non-goals

- Observation only during the baseline phase: no governor changes, sysctl writes, `powertop --auto-tune`, module changes, kernel changes, or `nvidia-smi` polling.
- Do not treat CPU package power as whole-machine power. Battery discharge telemetry is the primary energy metric when available.
- Do not collect AutoFDO branch profiles yet. Define workload recipes now; defer `perf record` until a profiling-capable kernel and a stable workload suite exist.
- Prefer raw data plus reproducible metadata over a single opaque summary.
- Make unsupported sensors and permissions explicit as `unavailable`, not silently omitted.

## Proposed repository layout

Create the project at `~/eiger-telemetry/`:

```text
~/eiger-telemetry/
├── README.md
├── LICENSE
├── VERSION
├── bin/
│   ├── eiger-telemetry-capture
│   ├── eiger-telemetry-fingerprint
│   ├── eiger-telemetry-suspend
│   └── eiger-telemetry-report
├── lib/
│   ├── common.sh
│   ├── battery.sh
│   ├── cpu.sh
│   ├── power-management.sh
│   └── environment.sh
├── workloads/
│   └── definitions/
│       ├── idle.yaml
│       ├── browse.yaml
│       ├── video.yaml
│       ├── burst.yaml
│       └── suspend.yaml
├── tests/
│   ├── shellcheck/
│   ├── fixtures/
│   └── test_report.py
├── system/
│   └── <fingerprint-id>/
└── runs/
    ├── idle/
    ├── browse/
    ├── video/
    ├── burst/
    └── suspend/
```

The exact directory root should be configurable via `EIGER_TELEMETRY_ROOT`, defaulting to `~/eiger-telemetry`, while all emitted files should retain stable names and schemas.

## Experimental protocol

Before implementation, document these controls in `README.md` and encode them into each run manifest:

1. Use a fixed run duration, sampling interval, workload version, kernel boot entry, and collector version.
2. Record start/end battery percentage and available energy/charge; avoid comparing runs with materially different starting state without labeling the limitation.
3. Fix display brightness, refresh rate, connected peripherals, radio state, AC state, browser/application state, laptop placement, and approximate ambient temperature as far as practical.
4. Reboot between kernel conditions when the kernel is the independent variable. Capture a new fingerprint after every kernel change.
5. Warm up workloads before timed measurement where appropriate; separate warm-up from measured intervals.
6. Randomize or alternate A/B condition order when doing paired comparisons, and run multiple repetitions rather than relying on one run.
7. Preserve raw artifacts permanently; compute summaries offline and never overwrite source data.
8. Mark failed, interrupted, permission-limited, or thermally unstable runs in the manifest instead of excluding them silently.

---

## Implementation tasks

### Task 1: Create the project skeleton and schemas

**Objective:** Establish the directory layout, versioning, naming conventions, and documented raw-data schemas before writing collectors.

**Files:**
- Create: `~/eiger-telemetry/README.md`
- Create: `~/eiger-telemetry/VERSION`
- Create: `~/eiger-telemetry/bin/`
- Create: `~/eiger-telemetry/lib/`
- Create: `~/eiger-telemetry/workloads/definitions/`
- Create: `~/eiger-telemetry/tests/fixtures/`

Define required run metadata fields: run ID, scenario, condition label, repetition number, start/end timestamps, monotonic start/end, duration, hostname, collector version/hash, kernel release, boot ID, AC state, battery state, and completeness/status. Define TSV conventions: UTC ISO-8601 timestamp, monotonic seconds where relevant, numeric units in column names, and `NA` for unavailable values.

**Validation:** Verify every required directory exists, `VERSION` is non-empty, and README documents the schemas and observation-only guarantee.

### Task 2: Implement common shell safety and capture utilities

**Objective:** Provide shared functions for strict execution, timestamping, safe file writes, command availability checks, permission reporting, and cleanup.

**Files:**
- Create: `~/eiger-telemetry/lib/common.sh`
- Create: `~/eiger-telemetry/tests/shellcheck/common.bats` or equivalent shell tests

Use `set -Eeuo pipefail` in entry points, preserve command exit status, use temporary files followed by atomic renames, and capture command stderr into per-artifact diagnostics. Do not use shell pipelines whose final command can mask an earlier failure. Record missing commands/files as structured availability entries.

**Validation:** Run `shellcheck` on all shell files and execute tests against fixtures for missing sysfs paths, spaces in paths, interrupted capture, and failed optional commands.

### Task 3: Implement immutable system fingerprint capture

**Objective:** Capture the complete software, firmware, hardware, boot, power-management, and display context needed to reproduce a condition.

**Files:**
- Create: `~/eiger-telemetry/bin/eiger-telemetry-fingerprint`
- Modify: `~/eiger-telemetry/lib/common.sh`

Capture, when available: `uname`, `/proc/cmdline`, `/etc/os-release`, `lscpu`, `lspci -nnk`, `lsusb`, `lsmod`, package lists (`pacman -Q`, `pacman -Qm`), `systemd-analyze`, enabled unit files, CPU frequency driver/governor/EPP/frequency limits, `/sys/power/mem_sleep`, monitor configuration from `hyprctl monitors -j`, backlight values, battery design/full capacities, firmware/BIOS identifiers, and a list of relevant kernel modules. Include command versions and an availability report.

Fingerprint ID should be timestamped but include a content hash manifest so identical environments can be detected. Avoid embedding secrets or full personal home-directory data.

**Validation:** Run the fingerprint twice without changes; verify both captures complete, differ only in explicitly time-varying metadata, and contain a hash manifest. Change no system setting during the run.

### Task 4: Implement low-overhead battery and environment samplers

**Objective:** Record whole-machine power proxies and controlled environmental variables at a fixed interval without disturbing idle state more than necessary.

**Files:**
- Create: `~/eiger-telemetry/lib/battery.sh`
- Create: `~/eiger-telemetry/lib/environment.sh`
- Modify: `~/eiger-telemetry/bin/eiger-telemetry-capture`

Discover every `/sys/class/power_supply/BAT*` device and read available status, capacity, voltage, current, power, charge, and energy fields. Normalize raw units into clearly named columns without assuming that every driver exposes the same fields. Sample AC online state, brightness, thermal zones, CPU online state, Wi-Fi link metadata, Bluetooth/radio state where readable, and monitor/refresh information. Do not invoke `nvidia-smi`.

If `power_now` is unavailable, retain raw charge/current/voltage fields and document which offline calculation is valid. Do not claim whole-machine watts when only CPU package power is available.

**Validation:** Run against live sysfs and fixture trees. Confirm malformed/missing properties yield `NA`, timestamps are monotonic and UTC-labeled, and no writes occur under `/sys` or `/proc`.

### Task 5: Implement turbostat and C-state capture

**Objective:** Collect CPU/package power, frequency, utilization, and core/package C-state residency as a raw time series.

**Files:**
- Create: `~/eiger-telemetry/lib/cpu.sh`
- Modify: `~/eiger-telemetry/bin/eiger-telemetry-capture`

Detect `turbostat` capabilities at runtime rather than assuming option names. Run it for an explicit duration and interval, save the raw output and stderr, and preserve the exact command line. Prefer a machine-readable format if supported; otherwise retain the text output and add a parser version. Capture relevant low-power idle residency files separately, including CPU/system residency and `pmc_core` S0ix/package files when exposed.

Require explicit user invocation for privileges; do not automatically prompt, install packages, or modify permissions. Record whether turbostat had sufficient access.

**Validation:** Run a short 30-second capture and verify raw output, command metadata, exit status, and parsed C-state fields. Confirm a failed/permission-denied turbostat run produces a marked incomplete artifact rather than a fabricated zero.

### Task 6: Implement interrupt, softirq, wakeup-source, and PCI PM snapshots

**Objective:** Capture before/after counters that explain changes in idle residency and power.

**Files:**
- Create: `~/eiger-telemetry/lib/power-management.sh`
- Modify: `~/eiger-telemetry/bin/eiger-telemetry-capture`

Write `/proc/interrupts`, `/proc/softirqs`, and debugfs `wakeup_sources` snapshots at the start and end of a run. Enumerate `/sys/bus/pci/devices/*` with stable BDF, vendor/device IDs, driver, runtime status, runtime active/suspended times, and runtime PM control. Include readable device identity from `lspci` where possible, but keep sysfs values authoritative.

Compute deltas only in offline reporting, preserving raw snapshots. Handle counter wrap/reset and missing debugfs explicitly.

**Validation:** Compare offline deltas against a hand-checked fixture. Verify PCI enumeration is deterministic, sorted by BDF, and does not write `power/control` or any other attribute.

### Task 7: Add scenario definitions and controlled capture orchestration

**Objective:** Make idle, browse, video, burst, and suspend experiments repeatable and self-describing.

**Files:**
- Create: `~/eiger-telemetry/workloads/definitions/idle.yaml`
- Create: `~/eiger-telemetry/workloads/definitions/browse.yaml`
- Create: `~/eiger-telemetry/workloads/definitions/video.yaml`
- Create: `~/eiger-telemetry/workloads/definitions/burst.yaml`
- Create: `~/eiger-telemetry/workloads/definitions/suspend.yaml`
- Modify: `~/eiger-telemetry/bin/eiger-telemetry-capture`

Each definition must specify scenario name, version, duration, sampling interval, warm-up, required controls, operator steps, allowed background applications, and pass/fail/completeness criteria. Keep the initial workloads conservative: idle should have a documented quiescent desktop state; burst should use a pinned, reproducible command and input; video should use a fixed local media file and playback settings; browse should use a fixed local or controlled test page rather than uncontrolled internet content.

The capture command should accept explicit `--scenario`, `--condition`, `--repetition`, `--duration`, and `--interval` arguments, refusing ambiguous defaults for formal runs. It should generate a manifest before sampling and finalize it with status afterward.

**Validation:** Run a dry-run mode that validates a definition and emits the planned files without starting workload actions. Confirm repeated dry runs produce the same normalized protocol description.

### Task 8: Implement suspend/S0ix measurement as a separate operator-gated flow

**Objective:** Measure suspend elapsed time, S0ix residency increase, and battery energy loss without hiding resume failures.

**Files:**
- Create: `~/eiger-telemetry/bin/eiger-telemetry-suspend`
- Modify: `~/eiger-telemetry/workloads/definitions/suspend.yaml`
- Modify: `~/eiger-telemetry/README.md`

Capture pre-suspend fingerprint/context, battery readings, low-power residency counters, boot ID, and monotonic time. Require the operator to initiate or explicitly approve suspend; do not suspend automatically during initial development. After resume, capture the same fields, detect reboot/failed-resume by boot ID, and record actual wall/monotonic elapsed time. Keep pre/post raw files even when resume is unsuccessful.

Document that S0ix residency is platform/firmware dependent and that a nonzero counter alone is not proof of the entire interval being in S0ix.

**Validation:** First test the flow with a short operator-controlled suspend/resume and verify all pre/post artifacts and failure classification. Then perform a documented 30- or 60-minute baseline run only after the short flow is trustworthy.

### Task 9: Add offline parser, report, and paired-comparison analysis

**Objective:** Turn raw runs into transparent summaries without altering or losing source data.

**Files:**
- Create: `~/eiger-telemetry/bin/eiger-telemetry-report`
- Create: `~/eiger-telemetry/lib/report.py`
- Create: `~/eiger-telemetry/tests/test_report.py`

Implement reports for battery energy/power proxies, CPU package watts, C-state percentages, S0ix deltas, wakeups/sec, interrupt/softirq deltas, PCI active/suspended-time deltas, thermal maxima, workload duration, and energy-per-task where measurable. Report sample count, missing-field count, duration, median, mean, standard deviation, and robust percentile values. Never silently interpolate missing data.

Support paired A/B runs by scenario, condition, and repetition. Use explicit inclusion rules and show excluded runs with reasons. Do not assign causality to a kernel change unless the protocol and controls support that conclusion.

**Validation:** Use synthetic fixtures with known counters, counter resets, missing values, and unequal durations. Assert exact expected deltas and summary values using Python tests. Run `python -m unittest` or the selected test runner and verify report output is deterministic.

### Task 10: Add integrity, automation, and baseline operating procedure

**Objective:** Make collection easy to repeat while preserving provenance and avoiding observer effects.

**Files:**
- Create: `~/eiger-telemetry/bin/eiger-telemetry-verify`
- Create: `~/eiger-telemetry/systemd/eiger-telemetry-fingerprint.service` (optional)
- Create: `~/eiger-telemetry/systemd/eiger-telemetry-fingerprint.path` (optional)
- Modify: `~/eiger-telemetry/README.md`

Generate SHA-256 manifests for every completed run, verify artifacts before reporting, and include collector Git revision/hash in every manifest. Provide an explicit one-shot command for fingerprint-on-kernel-change rather than relying on a daemon that could add noise to idle measurements. If automation is added, schedule only low-frequency fingerprint collection and never run active diagnostic tools continuously during formal idle tests.

Document the baseline procedure:

1. Reboot into the named kernel condition.
2. Wait for normal startup and settle the desktop.
3. Capture fingerprint.
4. Apply documented controls without changing kernel/system tuning.
5. Run at least three repetitions for idle and each practical workload.
6. Record failures and environmental deviations.
7. Run suspend measurements separately.
8. Verify hashes and generate an immutable summary.
9. Preserve raw run directories before any analysis or kernel change.

**Validation:** Delete or corrupt a copied artifact and confirm verification fails. Run the complete short test matrix and confirm the report can locate every run, count repetitions correctly, and identify incomplete data.

---

## Acceptance criteria

- A fresh operator can run a documented command and produce a self-contained run directory without changing system settings.
- Every run records collector version/hash, kernel/boot identity, scenario definition version, timestamps, controls, availability/permission limitations, and completion status.
- Raw battery, CPU/C-state, thermal, interrupt/softirq, wakeup-source, PCI runtime-PM, and environment artifacts are preserved when exposed by the machine.
- Unsupported interfaces are explicit and do not become false zeros.
- A short capture has been exercised on the live Surface Book 2 and its output parses successfully.
- A suspend flow has been exercised and distinguishes successful resume from reboot/failure.
- Reports calculate deltas and summary statistics from raw artifacts, with deterministic output and tests for missing data/counter resets.
- No capture command invokes `nvidia-smi`, changes power policy, enables auto-tuning, changes sysctls, loads/unloads modules, or modifies kernel state.
- At least three repeated baseline runs per chosen scenario are collected only after the harness passes the short validation matrix.

## Risks and mitigations

- **Battery driver ambiguity:** preserve all available raw fields and label unit conversions; do not overstate whole-machine watts.
- **Observer effect:** keep sampling intervals coarse enough for the experiment, avoid active polling tools during idle, and measure collector overhead separately.
- **Privilege/debugfs differences:** record permissions and availability; use a consistent capture method across kernel conditions.
- **Thermal drift and battery hysteresis:** use repetitions, warm-up rules, randomized/alternated condition order, and report dispersion rather than one value.
- **Uncontrolled desktop activity:** define a quiescent state and record active applications, radios, brightness, refresh rate, and AC state.
- **Kernel/firmware changes:** fingerprint each condition and reject comparisons with materially different firmware, boot parameters, or hardware state unless explicitly labeled.
- **Counter resets/wraparound:** preserve raw before/after values and classify impossible/negative deltas instead of correcting silently.
- **Suspend resume risk:** operator-gated testing, short validation first, and retain evidence of failed resumes.

## Deferred work

- AutoFDO/perf branch profiling after workload definitions are stable.
- Long-term time-series database or dashboard; start with immutable files and deterministic offline reports.
- Automatic browser/video control if it would introduce more observer effect or environment variability than it removes.
- Kernel tuning, governor selection, sysctl changes, and runtime-PM policy experiments; these should be separate experimental interventions, never hidden inside the collector.
