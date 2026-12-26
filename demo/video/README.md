# The demo video

A narrated, captioned video of about three minutes: five real Claude Code sessions with AI Advisor 0.9.0, one for each use case (a skill, a plain script, an agent, a lock, and instruction files). The sessions are in `recordings/`. A side panel names the use case, what Priya typed and what was built.

Only Priya's lines are written in advance, and the recorder typed "Yes, build it." in use cases 3 and 5. Waiting time is sped up. AI Advisor's replies are unedited. The narration is checked against the recordings before each build.

Each spoken line starts 0.2 seconds after the one before, with no extra pause between use cases, and `voice.py` trims the silence that Kokoro leaves at both ends of a clip. `make.py` prints any pause over 0.6 seconds.

| File | What |
|---|---|
| `script.json` | the narration, line by line, and what happens on screen during each line |
| `voice.py` | makes the voiceover with Kokoro TTS (`pip install kokoro-onnx soundfile`, and the model files from the kokoro-onnx releases) |
| `cast.py` | records a real Claude Code session in a terminal (`pip install pyte`) |
| `recordings/` | five live sessions recorded with `cast.py`, with transcripts |
| `record.js` | plays the sessions, drives the console, and saves the frames and a timeline (`npm install puppeteer-core @xterm/xterm @sparticuz/chromium`, or set `CHROME` to a Chrome binary) |
| `make.py` | puts frames, voice and burned-in captions together with ffmpeg |

```
python3 demo/video/voice.py kokoro-v1.0.onnx voices-v1.0.bin /tmp/voice
mkdir /tmp/casts && for p in 1-skill:uc1 2-script:uc2 3-agent:uc3 4-lock:uc4 5-instructions:uc5; do cp demo/video/recordings/${p%%:*}.json /tmp/casts/${p##*:}.json; done
python3 demo/console/server.py &
node demo/video/record.js /tmp/voice /tmp/rec /tmp/casts
python3 demo/video/make.py /tmp/voice /tmp/rec ai-advisor-demo.mp4
```

These tools need packages from outside the standard library, unlike the rest of the repository. The video itself is not kept in git.
