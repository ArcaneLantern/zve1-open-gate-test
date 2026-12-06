"""Host-side fixes found by an outside review of the shared kit code (issue 14 of a6700-open-gate-test, items 4 and 14):
* the saved session log must not hold the unmasked Windows device instance id (it ends in the device's USB serial number);
* a write step's result that was cut off after the helper's announcement 'pass 1: ... nothing is written unless ...' must not be read as 'NOTHING WRITTEN'."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "windows" / "tools" / "camera_tests" / "CT6_memory_read_check"))
import zv_apply  # noqa: E402,F401   (puts the CT1 folder on the path)
import ct1_common as c  # noqa: E402
import zv_run  # noqa: E402

SERIAL_ID = "USB\\VID_054C&PID_0336\\0123456789ABCDEF"


class FakeSession:
    def __init__(self):
        self.events = []

    def log(self, kind, **kw):
        self.events.append((kind, json.dumps(kw)))


class Privacy(unittest.TestCase):
    def test_print_pnp_does_not_log_the_serial_number(self):
        rows = [{"instance_id": SERIAL_ID, "class": "WPD", "name": "ZV-E1", "service": "WUDFWpdMtp", "status": "OK"}]
        real = c.pnp_sony_devices
        c.pnp_sony_devices = lambda: [dict(r) for r in rows]
        try:
            s = FakeSession()
            returned = c.print_pnp(s, "test")
        finally:
            c.pnp_sony_devices = real
        logged = " ".join(j for _, j in s.events)
        self.assertNotIn("0123456789ABCDEF", logged)
        self.assertIn("VID_054C&PID_0336", logged)                     # the ids that identify the model stay
        self.assertEqual(returned[0]["instance_id"], SERIAL_ID)         # the caller still gets the real row

    def test_mask_leaves_rows_without_an_id_alone(self):
        self.assertEqual(c.mask_device_rows([{"error": "x"}]), [{"error": "x"}])
        self.assertEqual(c.mask_device_rows([{"instance_id": None, "name": "n"}]), [{"instance_id": None, "name": "n"}])


class WriteResult(unittest.TestCase):
    def setUp(self):
        zv_run.WHICH = "L13"

    def result(self, *lines):
        return zv_run.write_result(("\n".join(("readcheck 1 level 13",) + lines) + "\n").encode())["s3"]["outcome"]

    def test_cut_off_result_is_not_nothing_written(self):
        self.assertEqual(self.result("pass 1: read every site; nothing is written unless all are as expected"), "UNKNOWN")

    def test_a_real_refusal_still_reads_as_nothing_written(self):
        self.assertEqual(self.result("pass 1: read every site; nothing is written unless all are as expected",
                                     "!! a site is neither stock nor target; nothing is written"), "NOTHING WRITTEN")
        self.assertEqual(self.result("refused: a guard is not as designed; nothing is written"), "NOTHING WRITTEN")


if __name__ == "__main__":
    unittest.main()
