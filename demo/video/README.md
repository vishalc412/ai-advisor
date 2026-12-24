# The demo video

A narrated, captioned video of about three minutes. It begins with two real Claude Code sessions that start with the same sentence and end in different solutions, because Priya answers differently. Then it shows the locks in the real console (`demo/console/server.py`), and the results of the automatic comparison.

In the sessions only Priya's lines are written in advance. Waiting time is sped up, and the video says so.

It was recorded with version 0.7.2, so it shows an older, longer conversation than today's.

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
python3 demo/video/cast.py <clone> <config> /tmp/castA.json "<request>" "<reply>"             # see script.json for what happens in each
python3 demo/video/cast.py <clone> <config> /tmp/castB.json "<request>" "<reply>" "Yes, build it."
python3 demo/console/server.py &
node demo/video/record.js /tmp/voice /tmp/rec /tmp
python3 demo/video/make.py /tmp/voice /tmp/rec ai-advisor-demo.mp4
python3 demo/console/make_page.py walkthrough.html ai-advisor-demo.mp4
```

These tools need packages from outside the standard library, unlike the rest of the repository. The video itself is not kept in git.
