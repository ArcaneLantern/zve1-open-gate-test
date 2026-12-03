"""Decode a clip from the 4224x2816 state and report frames with a garbage band at the bottom.

Why: the camera's picture can be live and the clip header can say 4224x2816 while some frames have their last rows wrong (ring of output planes with one plane of the
old size: one frame in nine, 160 rows, seen on a ZV-E1 with the planes step E16). Only decoding shows it.
A frame is bad when a 16-row block of its bottom third is far noisier than the picture (row-to-row horizontal noise, 3 x the frame's median + 8).
Prints a map (one character per frame: . good, X bad), the bad frame numbers, and the band's first row and height.
Exits 1 if no video frames are decoded or if any frame is bad.

usage: python check_clip_bands.py CLIP.MP4          needs: pip install av numpy
Copy the clip off the card first: a file open on the card keeps macOS from unmounting it for the next USB session.
"""
import sys

import av
import numpy as np


def main(path):
    container = av.open(path)
    stream = container.streams.video[0]
    stream.thread_type = "AUTO"
    print("%s: %s %dx%d %s fps" % (path, stream.codec_context.name, stream.width, stream.height, stream.average_rate))
    flags, starts, heights = [], set(), set()
    for frame in container.decode(stream):
        y = frame.to_ndarray(format="gray").astype(np.int16)
        h = y.shape[0]
        noise = np.abs(np.diff(y[:, ::2], axis=1)).mean(axis=1)
        blocks = noise[: h // 16 * 16].reshape(-1, 16).mean(axis=1)
        limit = 3 * float(np.median(blocks)) + 8
        bad = [k for k in range(len(blocks) * 2 // 3, len(blocks)) if blocks[k] > limit]
        flags.append(bool(bad))
        if bad:
            starts.add(min(bad) * 16)
            heights.add(h - min(bad) * 16)
    n = len(flags)
    print("frames: %d, bad: %d" % (n, sum(flags)))
    if n == 0:
        print("no video frames decoded", file=sys.stderr)
        return 1
    print("".join("X" if f else "." for f in flags))
    if any(flags):
        print("bad frames:", [i for i, f in enumerate(flags) if f])
        print("band starts at row(s) %s, height(s) %s rows" % (sorted(starts), sorted(heights)))
        return 1
    print("no frame has a noisy bottom band")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1]))
