"""Exercise private refusal paths in fresh local test processes only."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase


ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "internal/cli"
WRITERS = {"transaction": "SF-28", "reconciliation": "SF-29"}


class WriterTests(TestCase):
    def test_presentations(self):
        build = dict(os.environ, GOWORK="off", GOPROXY="off", GOTOOLCHAIN="local",
                     GOTELEMETRY="off", GOFLAGS="")
        with TemporaryDirectory() as tmp:
            for package in ("cli", *WRITERS):
                subprocess.run(["go", "test", "-c", "-o", str(Path(tmp) / package),
                                "./internal/" + package], cwd=ROOT, env=build,
                               check=True, timeout=180)

            def run(package, test, flag, data=b""):
                with TemporaryDirectory(dir=tmp) as private:
                    return subprocess.run([str(Path(tmp) / package), "-test.run=^" + test + "$", flag],
                                          cwd=CLI if package == "cli" else private,
                                          env={"TMPDIR": private, "HOME": private},
                                          capture_output=True, input=data, timeout=30)

            for layout in ("parent", "independent"):
                for status in (0, 5):
                    case = f"{layout}-{status}"
                    name = case + ".json"
                    expected = (CLI / "testdata/sf30b" / name).read_bytes()
                    preview = run("cli", "TestBindruneOutputParity$/^" + layout,
                                  "-sf30b-stream=" + case)
                    self.assertEqual((preview.returncode, preview.stderr), (0, b""))
                    self.assertEqual(preview.stdout, expected + b"PASS\n")
                    wire = preview.stdout.removesuffix(b"PASS\n")
                    other = (CLI / "testdata/sf30b" / f"{layout}-{5-status}.json").read_bytes()
                    for package, stage in WRITERS.items():
                        with self.subTest(case=case, stage=stage):
                            for payload, outcome in ((wire, "unsupported-preview"), (wire + b" ", "invalid"),
                                                     (other, "invalid")):
                                child = run(package, "TestIsolatedPresentation",
                                            "-sf30b-case=" + name, payload)
                                pin = sha256(payload).hexdigest()
                                receipt = f"{stage} {outcome} {pin}\nPASS\n".encode()
                                self.assertEqual((child.returncode, child.stdout, child.stderr),
                                                 (0, receipt, b""))
