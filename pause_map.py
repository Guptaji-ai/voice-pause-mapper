#!/usr/bin/env python3
"""Voice pause mapper: find spoken segments in a narration track.

Narration recorded or generated in one take contains pauses between lines.
This tool detects the silent gaps with ffmpeg's silencedetect filter and
reports the speech segments between them, so caption timing, scene changes
and edits can be aligned to the actual voice instead of guessed timings.

It can also write a tightened copy of the audio with long pauses shortened
to a maximum length (dead-space removal), keeping a small natural breath.

Original implementation; only ffmpeg/ffprobe are required.

Usage:
  python3 pause_map.py voice.wav
  python3 pause_map.py voice.wav --json segments.json
  python3 pause_map.py voice.wav --tighten tight.wav --max-pause 0.45
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def probe_duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return float(r.stdout.strip())


def detect_silences(path: Path, noise_db: float, min_silence: float):
    """Return [(start, end), ...] of silent spans."""
    r = subprocess.run(
        ["ffmpeg", "-i", str(path),
         "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}",
         "-f", "null", "-"], capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", r.stderr)]
    silences = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else None
        silences.append((s, e))
    return silences


def speech_segments(duration, silences, pad=0.05):
    """Invert silences into speech segments, lightly padded."""
    segments, cursor = [], 0.0
    for s, e in silences:
        if s > cursor + 0.05:
            segments.append((max(0.0, cursor - pad), min(duration, s + pad)))
        cursor = max(cursor, e if e is not None else duration)
    if cursor < duration - 0.05:
        segments.append((max(0.0, cursor - pad), duration))
    # merge overlaps created by padding
    merged = []
    for seg in segments:
        if merged and seg[0] <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], seg[1]))
        else:
            merged.append(seg)
    return merged


def tighten(path: Path, out: Path, segments, max_pause: float):
    """Concatenate speech segments keeping at most max_pause between them."""
    if not segments:
        raise SystemExit("no speech segments found; lower --noise-db")
    parts, filters = [], []
    for i, (s, e) in enumerate(segments):
        keep_end = e if i == len(segments) - 1 else min(
            segments[i + 1][0], e + max_pause)
        filters.append(
            f"[0:a]atrim=start={s:.3f}:end={keep_end:.3f},asetpts=PTS-STARTPTS[a{i}]")
        parts.append(f"[a{i}]")
    graph = ";".join(filters) + ";" + "".join(parts) + \
        f"concat=n={len(parts)}:v=0:a=1[out]"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path),
                    "-filter_complex", graph, "-map", "[out]", str(out)],
                   check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("audio")
    ap.add_argument("--noise-db", type=float, default=-38.0,
                    help="silence threshold in dB (default -38)")
    ap.add_argument("--min-silence", type=float, default=0.35,
                    help="shortest gap counted as a pause, seconds")
    ap.add_argument("--json", default=None, help="also write segments as JSON")
    ap.add_argument("--tighten", default=None,
                    help="write a copy with long pauses shortened")
    ap.add_argument("--max-pause", type=float, default=0.45,
                    help="pause kept between segments when tightening")
    args = ap.parse_args()

    path = Path(args.audio)
    if not path.exists():
        print(f"not found: {path}", file=sys.stderr)
        return 2
    duration = probe_duration(path)
    silences = detect_silences(path, args.noise_db, args.min_silence)
    segments = speech_segments(duration, silences)

    print(f"{path.name}: {duration:.2f}s, {len(segments)} speech segment(s)")
    for i, (s, e) in enumerate(segments, 1):
        gap = (segments[i][0] - e) if i < len(segments) else 0.0
        print(f"  {i:2d}. {s:6.2f} -> {e:6.2f}  ({e-s:.2f}s)"
              + (f"  pause {gap:.2f}s" if gap else ""))
    if args.json:
        Path(args.json).write_text(json.dumps(
            [{"start": round(s, 3), "end": round(e, 3)} for s, e in segments],
            indent=2))
        print(f"wrote {args.json}")
    if args.tighten:
        tighten(path, Path(args.tighten), segments, args.max_pause)
        print(f"wrote {args.tighten} "
              f"({probe_duration(Path(args.tighten)):.2f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
