# voice-pause-mapper

Find the spoken segments in a one-take narration track, so captions, scene
changes and edits align to the actual voice instead of guessed timings.
Optionally writes a tightened copy with long pauses shortened (dead-space
removal) while keeping a natural breath between lines.

Original implementation in dependency-free Python; needs `ffmpeg`/`ffprobe`.

```bash
python3 pause_map.py voice.wav
python3 pause_map.py voice.wav --json segments.json
python3 pause_map.py voice.wav --tighten tight.wav --max-pause 0.45
```

Example (28s Hindi shayari narration, 12 segments found):

```
puck-hindi-reel2.wav: 28.06s, 12 speech segment(s)
   1.   0.00 ->   2.48  (2.48s)  pause 0.52s
   2.   3.00 ->   4.14  (1.15s)  pause 0.87s
   ...
  12.  26.27 ->  28.06  (1.79s)
wrote tight.wav (25.33s)
```

Tune `--noise-db` (default -38) and `--min-silence` (default 0.35s) for
noisier recordings. Works best on a clean voice track before music is mixed.

## Licence

MIT — see [LICENSE](LICENSE). Built for [clipvault.ae](https://www.youtube.com/@Clipvaultdotae)
animated explainers and Hindi shayari shorts.
