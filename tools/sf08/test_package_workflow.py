"""Offline contract checks for the manual rehearsal. No dispatch or product execution."""
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import yaml

from tools.sf08 import artifact_check, native_rehearsal as native
from tools.sf08.test_distribution import ELF, LINUX, NAME, NOTICES, SOURCE, VENDOR
from tools.sf08.test_native_rehearsal import REV

WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/rehearse-bindrune-linux.yml"


class PackageWorkflow(unittest.TestCase):
    def test_manual_protected_read_only(self):
        workflow = yaml.safe_load(WORKFLOW.read_text())
        self.assertEqual(set(workflow["on"]), {"workflow_dispatch"})
        inputs = workflow["on"]["workflow_dispatch"]["inputs"]
        self.assertEqual(set(inputs), {"revision"})
        self.assertIs(inputs["revision"]["required"], True)
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        job, = workflow["jobs"].values()
        self.assertNotIn("permissions", job)
        self.assertEqual(job["runs-on"], "ubuntu-24.04")
        self.assertEqual(job["timeout-minutes"], 45)
        self.assertEqual(" ".join(job["if"].split()), " && ".join((
            "github.repository_owner_id == '22893356'", "github.repository_id == '1503681681'",
            "github.repository == 'Thingstead/bindrune'", "github.ref == 'refs/heads/main'",
            "github.ref_protected", "inputs.revision == github.sha", "github.run_attempt == 1")))
        actions = [step for step in job["steps"] if "uses" in step]
        self.assertEqual([s["uses"].partition("@")[0] for s in actions],
                         ["actions/checkout", "actions/setup-go", "astral-sh/setup-uv"])
        for step in actions:
            self.assertRegex(step["uses"], r"@[0-9a-f]{40}$")
        checkout, go, uv = [s["with"] for s in actions]
        self.assertEqual(checkout["ref"], "${{ github.sha }}")
        self.assertEqual(checkout["fetch-depth"], 0)
        self.assertIs(checkout["persist-credentials"], False)
        self.assertIs(go["cache"], False)
        self.assertIs(uv["enable-cache"], False)
        self.assertNotRegex(WORKFLOW.read_text(), r"(?i)upload-artifact|secrets\.|github\.token|gh release|git push")

    def test_preparation_separated_from_rehearsal(self):
        job, = yaml.safe_load(WORKFLOW.read_text())["jobs"].values()
        self.assertEqual(job["env"]["GOPROXY"], "off")
        self.assertEqual(job["env"]["CGO_ENABLED"], "0")
        runs = [step for step in job["steps"] if "run" in step]
        prepare, = [s for s in runs if "GOPROXY" in s.get("env", {})]
        self.assertEqual(prepare["env"]["GOPROXY"], "https://proxy.golang.org")
        self.assertEqual(prepare["env"]["GOSUMDB"], "sum.golang.org")
        self.assertIn("go mod verify", prepare["run"])
        self.assertIn("refs/remotes/origin/main", runs[0]["run"])
        self.assertIn("tools.sf08.test_handoff", runs[-1]["run"])
        self.assertIn('tools.sf08.native_rehearsal "$GITHUB_SHA" linux/amd64 --package-only', runs[-1]["run"])
        self.assertNotIn("env", runs[-1])
        for step in runs:
            self.assertNotIn("${{", step["run"])

    def test_package_only_compares_all_bytes_without_launch(self):
        inputs = dict(source=SOURCE, vendor=VENDOR, binaries={LINUX: ELF},
                      guides={LINUX: b"guide"}, notices=NOTICES)
        row = dict(cliSHA256=artifact_check.sha(ELF), archiveSHA256="f"*64)
        recipe = dict(target=LINUX, private="never print this")
        with patch.object(native, "command", return_value=REV), \
             patch.object(native.packaging, "recipe", return_value=recipe), \
             patch.object(native, "generate", return_value=(row, inputs)) as generate, \
             patch.object(native, "_help", side_effect=AssertionError):
            result = native.run(REV, LINUX, package_only=True)
        self.assertEqual([call.kwargs["reference"] for call in generate.call_args_list], [True, False])
        self.assertEqual(set(result), {"scope", "eligible", "revision", "target", "recipeSha256",
                                      "managed", "executableSha256"})
        self.assertIs(result["eligible"], False)
        self.assertEqual(result["revision"], REV)
        self.assertEqual(result["target"], LINUX)
        self.assertEqual(len(result["managed"]), 5)
        self.assertIn(NAME, result["managed"])
        self.assertNotIn("never print this", str(result))

    def test_package_only_rejects_drift(self):
        inputs = dict(source=SOURCE, vendor=VENDOR, binaries={LINUX: ELF},
                      guides={LINUX: b"guide"}, notices=NOTICES)
        row = dict(cliSHA256=artifact_check.sha(ELF), archiveSHA256="f"*64)
        changed = dict(inputs, guides={LINUX: b"other"})
        with patch.object(native, "command", return_value=REV), \
             patch.object(native.packaging, "recipe", return_value=dict(target=LINUX)), \
             patch.object(native, "generate", side_effect=[(row, inputs), (row, changed)]), \
             patch.object(native, "_help", side_effect=AssertionError):
            with self.assertRaisesRegex(RuntimeError, "independent pin mismatch"):
                native.run(REV, LINUX, package_only=True)

    def test_default_mode_still_checks_help(self):
        inputs = dict(source=SOURCE, vendor=VENDOR, binaries={LINUX: ELF},
                      guides={LINUX: b"guide"}, notices=NOTICES)
        row = dict(cliSHA256=artifact_check.sha(ELF), archiveSHA256="f"*64)
        with patch.object(native, "command", return_value=REV), \
             patch.object(native.packaging, "recipe", return_value=dict(target=LINUX)), \
             patch.object(native, "generate", return_value=(row, inputs)), \
             patch.object(native, "_help", return_value="d"*64) as launch:
            result = native.run(REV, LINUX)
        launch.assert_called_once()
        self.assertEqual(result["helpSha256"], "d"*64)
        self.assertIs(result["eligible"], False)

    def test_revision_guard_with_synthetic_checkout(self):
        # Exercise only these literal checks, never execute code read from a workflow.
        checks = """set -euo pipefail
[[ "$GITHUB_REPOSITORY" == Thingstead/bindrune ]] || exit 1
[[ "$GITHUB_REF" == refs/heads/main ]] || exit 1
[[ "$EXPECTED" =~ ^[0-9a-f]{40}$ ]] || exit 1
[[ "$EXPECTED" == "$GITHUB_SHA" ]] || exit 1
test "$(git rev-parse HEAD)" = "$EXPECTED"
test "$(git rev-parse refs/remotes/origin/main)" = "$EXPECTED"
status=$(git status --porcelain)
test -z "$status"
"""
        guard = next(step["run"] for step in yaml.safe_load(WORKFLOW.read_text())["jobs"]["compare"]["steps"]
                     if "run" in step)
        self.assertTrue(guard.startswith(checks))
        stub = """git() {
    case "$*" in
        "rev-parse HEAD") echo "$HEAD_SHA" ;;
        "rev-parse refs/remotes/origin/main") echo "$MAIN_SHA" ;;
        "status --porcelain") echo "$DIRTY"; return "$STATUS_CODE" ;;
        *) return 1 ;;
    esac
}
"""
        baseline = dict(GITHUB_REPOSITORY="Thingstead/bindrune", GITHUB_REF="refs/heads/main",
                        EXPECTED=REV, GITHUB_SHA=REV, HEAD_SHA=REV, MAIN_SHA=REV, DIRTY="", STATUS_CODE="0")
        for change in ({}, dict(EXPECTED=REV.upper()), dict(EXPECTED="main"),
                       dict(GITHUB_SHA="0"*40), dict(HEAD_SHA="1"*40), dict(MAIN_SHA="2"*40),
                       dict(GITHUB_REF="refs/heads/other"), dict(GITHUB_REPOSITORY="Other/bindrune"),
                       dict(DIRTY=" M go.sum"), dict(STATUS_CODE="1")):
            with self.subTest(change=change):
                result = subprocess.run(["bash", "-c", stub + checks], env=baseline | change,
                                        capture_output=True, timeout=5)
                self.assertEqual(result.returncode == 0, not change)
