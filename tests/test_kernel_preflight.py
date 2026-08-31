from __future__ import annotations

import json
import pathlib
import subprocess
import tempfile
import unittest


REPO = pathlib.Path(__file__).resolve().parents[1]
PREFLIGHT = REPO / "kernel" / "bin" / "eiger-kernel-preflight"


class KernelPreflightTests(unittest.TestCase):
    def make_source_tree(self, root: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
        source = root / "linux"
        source.mkdir()
        (source / "Makefile").write_text("VERSION = 6\n")
        config = source / ".config"
        config.write_text("CONFIG_LOCALVERSION=\"-eiger-test\"\n")
        return source, config

    def test_preflight_writes_reproducible_provenance_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            temp = pathlib.Path(td)
            source, config = self.make_source_tree(temp)
            output = temp / "preflight.json"
            completed = subprocess.run(
                [
                    str(PREFLIGHT),
                    "--source",
                    str(source),
                    "--config",
                    str(config),
                    "--output",
                    str(output),
                    "--baseline-label",
                    "surface-6.19.8",
                    "--candidate-label",
                    "eiger-6.19.8-r1",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            artifact = json.loads(output.read_text())
            self.assertEqual(artifact["schema_version"], "kernel-preflight-v1")
            self.assertEqual(artifact["experiment"]["baseline_label"], "surface-6.19.8")
            self.assertEqual(artifact["experiment"]["candidate_label"], "eiger-6.19.8-r1")
            self.assertEqual(artifact["source"]["config_sha256"], artifact["source"]["config_sha256"])
            self.assertTrue(artifact["source"]["makefile_present"])
            self.assertIn("make", artifact["build_tools"])
            self.assertIn("passed", artifact["status"])

    def test_preflight_rejects_unsafe_experiment_labels_without_writing_output(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            temp = pathlib.Path(td)
            source, config = self.make_source_tree(temp)
            output = temp / "preflight.json"
            completed = subprocess.run(
                [
                    str(PREFLIGHT),
                    "--source",
                    str(source),
                    "--config",
                    str(config),
                    "--output",
                    str(output),
                    "--baseline-label",
                    "surface baseline",
                    "--candidate-label",
                    "eiger-6.19.8-r1",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertFalse(output.exists())
            self.assertIn("invalid label", completed.stderr)

    def test_strict_mode_fails_when_required_build_tool_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            temp = pathlib.Path(td)
            source, config = self.make_source_tree(temp)
            output = temp / "preflight.json"
            completed = subprocess.run(
                [
                    str(PREFLIGHT),
                    "--source",
                    str(source),
                    "--config",
                    str(config),
                    "--output",
                    str(output),
                    "--baseline-label",
                    "surface-6.19.8",
                    "--candidate-label",
                    "eiger-6.19.8-r1",
                    "--strict",
                    "--tool-path",
                    "/definitely-empty-path",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 1)
            artifact = json.loads(output.read_text())
            self.assertEqual(artifact["status"], "failed")
            self.assertIn("missing_required_build_tools", artifact["failures"])


if __name__ == "__main__":
    unittest.main()
