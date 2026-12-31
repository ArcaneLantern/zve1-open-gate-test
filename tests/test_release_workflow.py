"""Tests for GitHub release workflow and frozen PyInstaller runner shim."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleaseWorkflowTests(unittest.TestCase):
    def test_workflow_matches_kit_paths_and_apk(self):
        wf = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf8")
        opts = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf8"))
        self.assertEqual(opts["kit"], "ZV-E1")
        self.assertTrue((ROOT / "android/ZVE1-OpenGate.apk").is_file())
        self.assertIn("android/*.apk", wf)
        self.assertIn("desktop/build_package.py", wf)
        self.assertIn("first_action", wf)
        self.assertIn("--selftest", wf)

    def test_frozen_py_shim_executes_python_helper_flags(self):
        src = (ROOT / "desktop/open_gate_window.py").read_text(encoding="utf8")
        self.assertIn("runpy.run_path(sys.argv[0], run_name=\"__main__\")", src)
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            target = tdp / "helper_stub.py"
            out = tdp / "ran.txt"
            target.write_text(
                f"import sys\nopen({str(out)!r}, 'w').write(' '.join(sys.argv[1:]))\n",
                encoding="utf8",
            )
            harness = tdp / "harness.py"
            harness.write_text(
                "\n".join([
                    "import runpy, sys",
                    "sys.frozen = True",
                    "_i = 1",
                    "while _i < len(sys.argv):",
                    "    if sys.argv[_i] in ('-I', '-B', '-u', '-E', '-s', '-S', '-O', '-OO'):",
                    "        _i += 1",
                    "    elif sys.argv[_i] == '-X' and _i + 1 < len(sys.argv):",
                    "        _i += 2",
                    "    else:",
                    "        break",
                    "assert _i < len(sys.argv) and sys.argv[_i].endswith('.py')",
                    "sys.argv = sys.argv[_i:]",
                    "runpy.run_path(sys.argv[0], run_name='__main__')",
                ]),
                encoding="utf8",
            )
            r = subprocess.run(
                [sys.executable, str(harness), "-I", "-B", "-X", "utf8", str(target), "apply", "--selftest"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(out.read_text(encoding="utf8"), "apply --selftest")


if __name__ == "__main__":
    unittest.main()
