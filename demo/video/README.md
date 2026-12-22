# The demo video

A narrated, captioned recording of the live console running all six scenes, about six and a half minutes long. The recording drives the real console (`demo/console/server.py`) in headless Chromium, so every scene runs live while it records.

| File | What |
|---|---|
| `script.json` | the narration, line by line, and what happens on screen during each line |
| `voice.py` | makes the voiceover with Kokoro TTS (`pip install kokoro-onnx soundfile`, and the model files from the kokoro-onnx releases) |
| `record.js` | drives the console and saves screencast frames and a timeline (`npm install puppeteer-core @sparticuz/chromium`, or set `CHROME` to a Chrome binary) |
| `make.py` | puts frames, voice and burned-in captions together with ffmpeg |

```
python3 demo/video/voice.py kokoro-v1.0.onnx voices-v1.0.bin /tmp/voice
python3 demo/console/server.py &
node demo/video/record.js /tmp/voice /tmp/rec
python3 demo/video/make.py /tmp/voice /tmp/rec ai-advisor-demo.mp4
python3 demo/console/make_page.py walkthrough.html ai-advisor-demo.mp4
```

These tools need packages from outside the standard library, unlike the rest of the repository. The video itself is not kept in git.
