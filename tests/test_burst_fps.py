import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "contrib/zv-e1/burst/fps.py"


def write_exif_fixture(path, second, fraction):
    timestamp = f"2026:12:03 12:00:{second:02d}\0".encode("ascii")
    subsecond = b"" if fraction is None else f"{fraction:03d}\0".encode("ascii")
    # TIFF header, then an IFD0 entry pointing at the EXIF IFD.
    exif_offset = 26
    header = struct.pack("<2sHI", b"II", 42, 8)
    ifd0 = struct.pack("<HHHIII", 1, 0x8769, 4, 1, exif_offset, 0)
    entries = 2 if subsecond else 1
    timestamp_offset = exif_offset + 2 + 12 * entries + 4
    exif_ifd = struct.pack("<HHHII", entries, 0x9003, 2, len(timestamp), timestamp_offset)
    if subsecond:
        exif_ifd += struct.pack("<HHI4s", 0x9291, 2, len(subsecond), subsecond)
    path.write_bytes(header + ifd0 + exif_ifd + b"\0" * 4 + timestamp)


class BurstFpsTest(unittest.TestCase):
    def test_unmeasurable_groups_do_not_hide_a_later_valid_burst(self):
        with tempfile.TemporaryDirectory() as tmp:
            dcim = Path(tmp)
            folder = dcim / "100MSDCF"
            folder.mkdir()
            for index in range(5):
                write_exif_fixture(folder / f"FIRST{index}.ARW", 0, None)
                write_exif_fixture(folder / f"SECOND{index}.ARW", 10, 100)
                write_exif_fixture(folder / f"THIRD{index}.ARW", 20, index * 100)
            result = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), str(dcim)],
                check=True, capture_output=True, text=True,
            )
        self.assertEqual(result.stdout.count("sin FPS"), 2)
        self.assertIn("THIRD0.ARW..THIRD4.ARW", result.stdout)
        self.assertIn("fps_medio=10.00", result.stdout)


if __name__ == "__main__":
    unittest.main()
