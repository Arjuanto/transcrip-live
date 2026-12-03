# transcrip-live

[Bahasa Indonesia](README.md) | **English**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)
![Platform: Windows](https://img.shields.io/badge/platform-Windows-0078D6.svg)
![Language: Indonesian](https://img.shields.io/badge/language-Indonesian-red.svg)
[![GitHub stars](https://img.shields.io/github/stars/Arjuanto/transcrip-live?style=flat)](https://github.com/Arjuanto/transcrip-live/stargazers)

**Real-time** Indonesian speech-to-text that runs on your own laptop. By default it needs no internet for the speech processing and no paid API. Built on [faster-whisper](https://github.com/SYSTRAN/faster-whisper).

It can transcribe:
- **YouTube Live** (or a regular YouTube video) from its link.
- **Your laptop's audio**: anything coming out of your speakers or headset, so it works for Google Meet, Zoom, Teams, Discord, and more.
- **Your microphone**, with labels so you can tell who spoke: `[Saya]` ("me") and `[Peserta]` ("other participants").

Example output (`small` model):

![Example transcript in a terminal, with [Peserta] and [Saya] labels](docs/demo.svg)

<sub>Test run: a 40-second Indonesian news clip. The first half was fed in as participant audio and the second half as microphone audio. "sedihana" (should be "sederhana", meaning "simple") is a mishearing by the model. The line ending in "5% di" is cut off because the audio was switched to the microphone mid-sentence.</sub>

## Requirements

- **Windows 10/11** (recording laptop audio and mute detection only work on Windows).
- **Python 3.12**.
- About 500 MB of disk space for the `small` model (downloaded automatically on first run).
- No graphics card needed. If you have an NVIDIA graphics card, it is used automatically to run faster.

## Installation

### Easy way: download the exe (no Python needed)

1. Go to the [Releases](https://github.com/Arjuanto/transcrip-live/releases/latest) page and download `transcrip-live-windows-x64.zip`.
2. Extract the zip to any folder, for example `D:\transcrip-live`.
3. Double-click `transcrip-live.exe`. It starts right away in meeting mode (`--speaker --mic`).

Notes:
- On first run, the `small` model (about 460 MB) is downloaded to a `models` folder next to the exe.
- Windows may show "Windows protected your PC", because this exe has no paid digital signature. Click **More info → Run anyway** if you downloaded it from the Releases page above.
- All other options still work from PowerShell, for example: `.\transcrip-live.exe "https://www.youtube.com/watch?v=XXXX" --api groq`

### Manual way (with Python)

```powershell
git clone https://github.com/Arjuanto/transcrip-live.git
cd transcrip-live
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Usage

**Meetings (Meet, Zoom, Teams, Discord, and more):**

```powershell
.venv\Scripts\python live_transcript.py --speaker --mic
```

- `--speaker`: record the other participants (what comes out of your speakers or headset).
- `--mic`: also record your own voice from the microphone.

**YouTube Live:**

```powershell
.venv\Scripts\python live_transcript.py "https://www.youtube.com/watch?v=XXXX"
```

Press `Ctrl+C` to stop. The transcript is shown on screen and saved to `transkrip.txt` (change it with `--out my-file.txt`).

### Choosing a model

| Model | Speed* | Accuracy |
|---|---|---|
| `base` | 1.6 seconds | often mishears words |
| `small` (default) | 4.3 seconds | good, occasionally gets one word wrong |
| `large-v3-turbo` | 15.5 seconds | best, but the heaviest |

\*Time to process 40 seconds of speech on a Ryzen 7 5800HS, without a graphics card.

Example: `--model large-v3-turbo`. Models are saved in the `models/` folder next to the script.

### Spelling names and terms (`--prompt`)

Whisper often misspells people's names, university names, or technical terms. Show it the correct spelling with `--prompt`:

```powershell
.venv\Scripts\python live_transcript.py --speaker --mic --prompt "Kuliah Pemrograman Web di Universitas Atma Luhur bersama Pak Budi, membahas Laravel dan MySQL."
```

Tips:
- **Write it as normal sentences**, in Indonesian, with capital letters and periods. Whisper copies the writing style of the prompt. If the prompt is just a list of words without periods, the transcript also loses its capital letters and punctuation.
- **Keep it short.** The limit is about 224 tokens, roughly 2–3 sentences.
- Works with both the local model and `--api groq`.

### Using Groq (optional, free with a quota)

If your laptop feels slow, the speech can be processed on [Groq](https://console.groq.com)'s servers with the `whisper-large-v3` model, which is more accurate than `small`.

1. Sign up at Groq and create an API key.
2. Save the key once in PowerShell, then open a new terminal:

   ```powershell
   setx GROQ_API_KEY "your-key"
   ```

3. Run with `--api groq`:

   ```powershell
   .venv\Scripts\python live_transcript.py --speaker --mic --api groq
   ```

If the quota runs out, the internet drops, or the key is wrong, the script switches to the local model so the transcript doesn't stop.

To make the free quota last, the script collects about 10 seconds of speech before sending it to Groq, because Groq counts every request as at least 10 seconds. As a result, text appears about 10–15 seconds after it is spoken. This way, a 2-hour live stream uses only about half of the free hourly quota.

Keep in mind: with `--api groq`, **the meeting audio is sent to Groq's servers**. Let the other participants know.

## Mute detection

With `--mic`, the script reads the microphone button in **Zoom** (desktop app), **Google Meet** (Chrome/Edge), and **Discord** (desktop app). While you are muted there, your voice is not transcribed.

Limitations:
- For Meet, the Meet tab must be the active tab in its window.
- If no meeting app is detected, your voice is still transcribed.
- This works by reading the app's on-screen buttons, so it can break when Zoom, Meet, or Discord changes its design.
- The most reliable way: use your laptop's or Windows' microphone mute. It mutes the mic for both the meeting and the script.

## Tips

- **Use a headset.** If meeting audio comes out of your speakers, your microphone picks it up too, and participants' sentences can be written twice.
- **Start the script before the meeting begins.** If you switch audio devices midway (for example to Bluetooth headphones), restart the script.
- `[Peserta]` means everyone except you. The script does not tell individual participants apart.

## Ethics and rules

- **Ask for permission** before transcribing a meeting. Meeting content involves other people's privacy.
- The YouTube feature uses [yt-dlp](https://github.com/yt-dlp/yt-dlp). Downloading audio from YouTube directly may violate YouTube's Terms of Service. Use it responsibly and at your own risk.

## License

[MIT](LICENSE)
