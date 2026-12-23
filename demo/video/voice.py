#!/usr/bin/env python3
"""Make the voiceover: one WAV per line of script.json, with Kokoro TTS (kokoro-onnx).

    python3 demo/video/voice.py <model.onnx> <voices.bin> <out folder>
"""
import json
import sys
from pathlib import Path

import soundfile as sf
from kokoro_onnx import Kokoro

HERE = Path(__file__).resolve().parent


def main():
    model, voices, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    script = json.loads((HERE / "script.json").read_text())
    tts = Kokoro(model, voices)
    lengths = {}
    for seg in script["segments"]:
        for i, line in enumerate(seg["lines"]):
            key = "%s-%02d" % (seg["id"], i)
            samples, rate = tts.create(line["say"], voice=script["voice"], speed=script["speed"], lang="en-us")
            sf.write(out / (key + ".wav"), samples, rate)
            lengths[key] = round(len(samples) / rate, 3)
            print(key, lengths[key])
    (out / "lengths.json").write_text(json.dumps(lengths, indent=1))
    print("total %.1f s" % sum(lengths.values()))


if __name__ == "__main__":
    main()
