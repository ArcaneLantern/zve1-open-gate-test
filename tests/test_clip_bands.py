# SPDX-License-Identifier: GPL-3.0-only
"""Regression test for the ZV-E1 kit's offline band checker."""

import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

CHECKER = Path(__file__).resolve().parents[1] / "contrib/zv-e1/pal4224/check_clip_bands.py"


@unittest.skipUnless(find_spec("av") and find_spec("numpy"), "requires PyAV and NumPy")
class ClipBandsTest(unittest.TestCase):
    def test_empty_video_track_is_not_a_clean_recording(self):
        import av

        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "empty.mp4"
            with av.open(str(clip), "w", options={"movflags": "+frag_keyframe+empty_moov"}) as output:
                stream = output.add_stream("mpeg4", rate=24)
                stream.codec_context.width = stream.codec_context.height = 64
                output.start_encoding()

            result = subprocess.run(
                [sys.executable, str(CHECKER), str(clip)], capture_output=True, text=True,
            )

        self.assertEqual(result.returncode, 1)
        self.assertIn("no video frames decoded", result.stderr)
        self.assertNotIn("no frame has a noisy bottom band", result.stdout)


if __name__ == "__main__":
    unittest.main()
