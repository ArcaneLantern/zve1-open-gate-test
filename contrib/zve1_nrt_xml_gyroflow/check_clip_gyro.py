"""Report gyroscope sample count and timing from an original MP4."""

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

from telemetry_parser import Parser


def summarize(samples):
    timestamps = []
    for sample in samples:
        gyro = sample.get("gyro")
        timestamp = sample["timestamp_ms"]
        if gyro is not None and len(gyro) == 3 and all(map(math.isfinite, (timestamp, *gyro))):
            timestamps.append(timestamp)

    intervals = [later - earlier for earlier, later in zip(timestamps, timestamps[1:])]
    non_increasing = sum(interval <= 0 for interval in intervals)
    span = timestamps[-1] - timestamps[0] if intervals else None
    mean_rate = None
    if intervals and not non_increasing:
        mean_rate = 1000 * len(intervals) / span
    return {
        "valid_gyro_samples": len(timestamps),
        "span_ms": span,
        "mean_rate_hz": mean_rate,
        "median_interval_ms": statistics.median(intervals) if intervals else None,
        "largest_interval_ms": max(intervals, default=None),
        "non_increasing_intervals": non_increasing,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip", type=Path, help="MP4 to inspect")
    args = parser.parse_args(argv)

    try:
        telemetry = Parser(str(args.clip))
        report = {
            "clip": args.clip.name,
            "camera": telemetry.camera,
            "model": telemetry.model,
            **summarize(telemetry.normalized_imu()),
        }
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Cannot read gyroscope samples: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report, indent=2))
    if report["valid_gyro_samples"] < 2 or report["non_increasing_intervals"]:
        print("No usable gyroscope timeline", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
