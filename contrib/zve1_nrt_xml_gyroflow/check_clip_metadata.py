"""Compare an MP4 video stream with a Sony M01.XML sidecar using PyAV."""

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import av


def inspect_video(path):
    with path.open("rb") as source, av.open(source) as media:
        if not media.streams.video:
            raise ValueError("MP4 has no video stream")
        video = media.streams.video[0]
        duration = None
        if video.duration and video.time_base:
            duration = video.duration * video.time_base
        packets = payload_bytes = 0
        for packet in media.demux(video):
            if packet.size:
                packets += 1
                payload_bytes += packet.size
        codec = video.codec_context
        pixel_format = codec.format
        return {
            "width": codec.width,
            "height": codec.height,
            "codec": codec.name,
            "pixel_format": pixel_format.name if pixel_format else None,
            "average_fps": str(video.average_rate) if video.average_rate else None,
            "duration_seconds": float(duration) if duration else None,
            "video_packets": packets,
            "video_bytes": payload_bytes,
            "video_bitrate_bps": round(payload_bytes * 8 / duration) if packets and duration else None,
        }


def inspect_sidecar(path):
    root = ET.parse(path).getroot()
    layout = root.find(".//{*}VideoLayout")
    frame = root.find(".//{*}VideoFrame")
    dimensions = layout.attrib if layout is not None else {}
    return {
        "width": int(dimensions["pixel"]) if "pixel" in dimensions else None,
        "height": int(dimensions["numOfVerticalLine"]) if "numOfVerticalLine" in dimensions else None,
        "video_codec": frame.get("videoCodec") if frame is not None else None,
        "format_fps": frame.get("formatFps") if frame is not None else None,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip", type=Path, help="MP4 to inspect")
    parser.add_argument("--xml", type=Path, help="sidecar path (defaults to CLIPNAMEM01.XML if present)")
    args = parser.parse_args(argv)

    sidecar_path = args.xml
    if sidecar_path is None:
        sibling = args.clip.with_name(f"{args.clip.stem}M01.XML")
        if sibling.is_file():
            sidecar_path = sibling

    try:
        video = inspect_video(args.clip)
        sidecar = inspect_sidecar(sidecar_path) if sidecar_path is not None else None
    except (OSError, ValueError, ET.ParseError, av.FFmpegError) as exc:
        print(f"Cannot inspect clip: {exc}", file=sys.stderr)
        return 1

    dimensions_match = None
    if sidecar is not None and sidecar["width"] and sidecar["height"]:
        dimensions_match = (video["width"], video["height"]) == (sidecar["width"], sidecar["height"])
    report = {
        "clip": args.clip.name,
        "video_stream": video,
        "sidecar": sidecar,
        "sidecar_dimensions_match": dimensions_match,
    }
    print(json.dumps(report, indent=2))
    if not video["video_packets"]:
        print("No video packets found", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
