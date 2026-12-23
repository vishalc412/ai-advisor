#!/usr/bin/env python3
"""Put the recorded frames, the voiceover and burned-in captions together into one MP4.

    python3 demo/video/make.py <voice folder> <record folder> <out.mp4>
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

RATE = 24000


def ts(sec):
    h, rest = divmod(max(sec, 0), 3600)
    m, s = divmod(rest, 60)
    return "%d:%02d:%05.2f" % (h, m, s)


def chunks(text, most=12):
    words, out, cur = text.split(), [], []
    for w in words:
        cur.append(w)
        if len(cur) >= most or (w.endswith((".", ",", ":", "?")) and len(cur) >= 6):
            out.append(" ".join(cur))
            cur = []
    if cur:
        if out and len(cur) < 3:
            out[-1] += " " + " ".join(cur)
        else:
            out.append(" ".join(cur))
    return out


def gaps(audio, total, quiet=0.01, most=0.6):
    """Print every pause longer than `most` seconds between the first and the last spoken word."""
    loud = np.abs(audio) > quiet
    step = int(0.01 * RATE)
    blocks = loud[:len(loud) // step * step].reshape(-1, step).any(axis=1)
    on = np.flatnonzero(blocks)
    long_ = [(a / 100, (b - a) / 100) for a, b in zip(on[:-1], on[1:]) if (b - a) / 100 > most]
    for at, d in long_:
        print("pause of %.2f s at %.1f s" % (d, at))
    print("longest pause %.2f s" % (max([b - a for a, b in zip(on[:-1], on[1:])] or [0]) / 100))


def main():
    voice, rec, target = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    tl = json.loads((rec / "timeline.json").read_text())
    frames = tl["frames"]
    base = frames[0]["t"]
    end = tl["t1"]
    shift = tl["t0"] - base

    with open(rec / "frames.txt", "w") as f:
        for i, fr in enumerate(frames):
            nxt = frames[i + 1]["t"] if i + 1 < len(frames) else end
            f.write("file 'frames/%s'\nduration %.4f\n" % (fr["name"], max(nxt - fr["t"], 0.001)))
        f.write("file 'frames/%s'\n" % frames[-1]["name"])

    total = end - base
    audio = np.zeros(int((total + 1) * RATE), dtype=np.float32)
    events = []
    for line in tl["lines"]:
        data, rate = sf.read(voice / (line["key"] + ".wav"), dtype="float32")
        assert rate == RATE
        at = max(0, int((line["start"] + shift) * RATE))
        audio[at:at + len(data)] += data[:max(0, len(audio) - at)]
        start, length = line["start"] + shift, len(data) / RATE
        parts = chunks(line["say"])
        weights = [len(p) for p in parts]
        t = start
        for p, w in zip(parts, weights):
            d = length * w / sum(weights)
            events.append((t, t + d, p))
            t += d
    sf.write(rec / "voice.wav", audio, RATE)
    gaps(audio, total)

    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: C,Inter,27,&H00FFFFFF,&H00FFFFFF,&H00000000,&H9A111111,0,0,0,0,100,100,0,0,3,8,0,2,60,60,16,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    body = "".join("Dialogue: 0,%s,%s,C,,0,0,0,,%s\n" % (ts(a), ts(b), p.replace("{", "(").replace("}", ")"))
                   for a, b, p in events)
    (rec / "captions.ass").write_text(head + body)

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(rec / "frames.txt"),
           "-i", str(rec / "voice.wav"),
           "-vf", "fps=30,scale=1920:1080:flags=lanczos,format=yuv420p,subtitles=%s" % (rec / "captions.ass"),
           "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2",
           "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-c:a", "aac", "-b:a", "160k",
           "-shortest", "-movflags", "+faststart", str(target)]
    subprocess.run(cmd, check=True)
    print("wrote %s, %.1f s" % (target, total))


if __name__ == "__main__":
    main()
