"""Render a short, local 9:16 clip and an optional timed punch-in."""

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile


VIDEO_FILTER = (
    "scale=trunc(iw*sar/2)*2:ih,setsar=1,"
    "scale=720:1280:force_original_aspect_ratio=increase:force_divisible_by=2,"
    "crop=720:1280,fps=30"
)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path, help="local .mp4 file")
    p.add_argument("output", type=Path, help="new .mp4 file; parent folder must exist")
    p.add_argument("--start", type=float, required=True, help="start in source seconds")
    p.add_argument("--end", type=float, required=True, help="end in source seconds")
    p.add_argument("--punch", metavar="IN:OUT", help="punch-in range in clip-relative seconds")
    return p


def punch_frames(raw, length):
    if raw is None:
        return None
    try:
        start, end = map(float, raw.split(":"))
    except ValueError:
        raise ValueError("punch must be IN:OUT in clip-relative seconds") from None
    if not 0 <= start < end <= length + 1e-9:
        raise ValueError("punch must be inside the clip, with IN before OUT")
    first, stop = (math.ceil(n * 30 - 1e-8) for n in (start, end))
    if stop <= first:
        raise ValueError("punch must include at least one frame")
    return first, stop


def punch_filter(frames):
    if frames is None:
        return ""
    first, stop = frames
    return (
        f",zoompan=z='if(between(on,{first},{stop - 1}),1.14,1)':"
        "x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=720x1280:fps=30"
        f",drawbox=x=(iw-156)/2:y=88:w=156:h=6:color=0x4df0bc:t=fill:enable='between(n,{first},{stop - 1})'"
    )


def render(args):
    source, target = args.input.absolute(), args.output.absolute()
    if source.suffix.lower() != ".mp4" or not source.is_file():
        raise ValueError("input must be a local .mp4 file")
    if target.suffix.lower() != ".mp4" or not target.parent.is_dir():
        raise ValueError("output must be a .mp4 in an existing directory")
    if os.path.lexists(target):
        raise ValueError("output already exists; choose a new file")
    if not math.isfinite(args.start) or args.start < 0:
        raise ValueError("start must be a finite, non-negative number")
    length = args.end - args.start
    if not math.isfinite(args.end) or not (1 / 30 <= length <= 60):
        raise ValueError("end must make a clip between 1 frame and 60 seconds")
    punch = punch_frames(args.punch, length)
    vf = VIDEO_FILTER + punch_filter(punch) + ",setsar=1,format=yuv420p"
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", "mov",
        "-select_streams", "V:0", "-show_entries", "stream=duration:format=duration",
        "-of", "json", str(source),
    ], stdout=subprocess.PIPE, text=True, check=True)
    info = json.loads(probe.stdout)
    if not info.get("streams"):
        raise ValueError("input has no usable video stream")
    stream = info["streams"][0]
    duration = stream.get("duration", info.get("format", {}).get("duration"))
    if duration in ("N/A", None) or not math.isfinite(float(duration)) or args.end > float(duration) + 1e-6:
        raise ValueError("end exceeds the input video duration, or duration is unavailable")

    # Multiplex into a sibling temp directory and publish only on success.
    # A hard link fails if the destination already exists (including concurrent renders).
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".cuanclip-") as tmp:
        output = Path(tmp) / "clip.mp4"
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", "-ss", f"{args.start:.9f}",
            "-protocol_whitelist", "file", "-f", "mov", "-i", str(source), "-t", f"{length:.9f}",
            "-map", "0:V:0", "-map", "0:a:0?", "-map_metadata", "-1", "-map_chapters", "-1",
            "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-c:a", "aac",
            "-movflags", "+faststart", str(output),
        ], check=True)
        result = subprocess.run([
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
            "stream=nb_frames", "-of", "json", str(output),
        ], stdout=subprocess.PIPE, text=True, check=True)
        tracks = json.loads(result.stdout).get("streams", [])
        count = tracks[0].get("nb_frames", "") if tracks else ""
        if not count.isdecimal() or int(count) == 0:
            raise ValueError("the selected range produced no video frame; choose a wider range")
        if punch and punch[0] >= int(count):
            raise ValueError("punch starts after the last rendered frame; choose an earlier time")
        os.link(output, target)
    return target


def main():
    p = parser()
    try:
        result = render(p.parse_args())
    except FileNotFoundError as exc:
        p.exit(1, f"Error: missing FFmpeg/FFprobe or path: {exc}\n")
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        p.exit(1, f"Error: {exc}\n")
    print(result)


if __name__ == "__main__":
    main()
