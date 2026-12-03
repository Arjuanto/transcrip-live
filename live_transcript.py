"""Transkrip realtime Bahasa Indonesia: YouTube Live, atau suara laptop (Meet, Zoom, Teams, dll).

Pakai: python live_transcript.py <url-youtube> [--model large-v3-turbo] [--out transkrip.txt]
       python live_transcript.py --speaker --mic [--api groq]
"""
import argparse, datetime, io, json, os, queue, subprocess, sys, threading, time, types, urllib.request, wave

import imageio_ffmpeg, numpy as np, soundcard as sc, yt_dlp
from faster_whisper import WhisperModel
from faster_whisper.vad import VadOptions, get_speech_timestamps

RATE = 16000  # whisper butuh 16 kHz mono
STEP = 1      # detik audio baru yang dibaca per putaran (VAD murah, jadi bisa sering)
PAUSE = 0.6   # detik hening = kalimat selesai
MAX_BUF = 15  # detik; di atas ini buffer dipaksa dipotong
GROQ_MIN = 10  # detik; Groq menagih minimal segini per kiriman
FROZEN = getattr(sys, "frozen", False)  # True kalau jalan sebagai .exe
# folder model diletakkan di samping .exe/script, bukan di folder sementara milik exe
APP_DIR = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))
HALU = {"terima kasih", "terima kasih telah menonton", "terima kasih sudah menonton",
        "selamat menikmati", "sampai jumpa", "terima kasih.", "subtitle by"}


def youtube_chunks(url):
    with yt_dlp.YoutubeDL({"format": "bestaudio/best", "quiet": True}) as ydl:
        src = ydl.extract_info(url, download=False)["url"]
    ff = subprocess.Popen(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-i", src,
         "-vn", "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"],
        stdout=subprocess.PIPE)
    while (raw := ff.stdout.read(RATE * 2 * STEP)):
        yield "", np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def device_chunks(speaker, mic):
    """Rekam suara laptop (Meet, Zoom, dll) dan/atau mikrofon. Menghasilkan (label, audio)."""
    devices = []
    if speaker:
        devices.append(("Peserta", sc.get_microphone(str(sc.default_speaker().name), include_loopback=True)))
    if mic:
        devices.append(("Saya", sc.default_microphone()))
    q = queue.Queue()
    mute = {"live": None}
    if mic:
        threading.Thread(target=watch_mute, args=(mute,), daemon=True).start()
    for label, dev in devices:
        print(f"Merekam [{label}] dari: {dev.name}", file=sys.stderr)

        # rekam di thread sendiri: kalau ikut menunggu Whisper, audio Windows yang masuk saat itu hilang
        def record(label=label, dev=dev):
            with dev.recorder(samplerate=RATE, channels=1) as rec:
                while True:
                    chunk = rec.record(numframes=RATE * STEP)[:, 0].astype(np.float32)
                    if label == "Saya" and mute["live"] is False:  # mute di Zoom/Meet/Discord: anggap hening
                        chunk[:] = 0
                    q.put((label, chunk))

        threading.Thread(target=record, daemon=True).start()
    while True:
        yield q.get()


def mic_state(name, app):
    """Dari nama tombol mikrofon: True = mic menyala, False = mute, None = bukan tombol mic.
    Nama tombol menyebut AKSI yang akan terjadi, jadi "Turn off microphone" artinya mic sedang menyala."""
    n = (name or "").lower().strip()
    if app == "meet":  # Google Meet (Inggris & Indonesia); tombolnya selalu menyebut ctrl + d
        if "ctrl + d" not in n and "ctrl+d" not in n:
            return None
        if n.startswith(("turn off", "nonaktifkan", "matikan")):
            return True
        if n.startswith(("turn on", "aktifkan", "nyalakan")):
            return False
        return None
    if app == "discord":  # nama harus persis, supaya "Mute Channel" dll tidak ikut
        if n in ("mute", "bisukan"):
            return True
        if n in ("unmute", "batalkan bisu", "bunyikan"):
            return False
        return None
    if "all" in n or "semua" in n:  # Zoom: tombol host "Mute all", bukan mic sendiri
        return None
    if n.startswith(("unmute", "bunyikan", "batalkan bisu")):  # Zoom
        return False
    if n.startswith(("mute", "bisukan")):
        return True
    return None


assert mic_state("Turn off microphone (ctrl + d)", "meet") is True
assert mic_state("Turn on microphone (ctrl + d)", "meet") is False
assert mic_state("Nonaktifkan mikrofon (ctrl + d)", "meet") is True
assert mic_state("Aktifkan mikrofon (ctrl + d)", "meet") is False
assert mic_state("Mute tab", "meet") is None  # tombol speaker tab milik Chrome
assert mic_state("Unmute my audio", "zoom") is False
assert mic_state("Mute my audio", "zoom") is True
assert mic_state("Mute All", "zoom") is None
assert mic_state("Leave call", "zoom") is None
assert mic_state("Mute", "discord") is True
assert mic_state("Unmute", "discord") is False
assert mic_state("Mute Channel", "discord") is None


def read_mic(btn, app):
    live = mic_state(btn.Name, app)
    if app == "discord" and live is not None:
        # tombol mute Discord berupa switch: namanya tetap "Mute", statusnya ada di toggle (On = mute)
        import uiautomation as auto
        p = btn.GetPattern(auto.PatternId.TogglePattern)
        if p:
            live = p.ToggleState == auto.ToggleState.Off
    return live


def find_mic_button(auto):
    """Cari tombol mic di jendela rapat Zoom, aplikasi Discord, atau tab Meet yang sedang aktif di Chrome/Edge.
    Menghasilkan (tombol, app) atau (None, None)."""
    for w in auto.GetRootControl().GetChildren():
        if w.ClassName == "ZPContentViewWndClass":
            app = "zoom"
        elif w.ClassName == "Chrome_WidgetWin_1" and w.Name.endswith("Discord"):
            app = "discord"
        elif w.ClassName == "Chrome_WidgetWin_1" and "Meet" in w.Name:
            app = "meet"
        else:
            continue
        # Discord: switch bisa terbaca sebagai Button atau CheckBox, jadi cari semua jenis kontrol
        find = w.Control if app == "discord" else w.ButtonControl
        b = find(Compare=lambda c, d, app=app: mic_state(c.Name, app) is not None)
        if b.Exists(1, 0):
            return b, app
    return None, None


def watch_mute(state):
    """Thread: baca status tombol mic tiap 0,5 detik. state["live"] None = rapat tidak ditemukan."""
    import uiautomation as auto
    with auto.UIAutomationInitializerInThread():
        btn, app, last = None, None, "?"
        while True:
            try:
                if not btn:
                    btn, app = find_mic_button(auto)
                live = read_mic(btn, app) if btn else None
            except Exception:  # jendela ditutup / tombol hilang: cari ulang
                btn, live = None, None
            if live is None:
                btn = None
            if live != last:
                msg = {True: "mic ON, suaramu ditranskrip", False: "mic MUTE, suaramu tidak ditranskrip",
                       None: "Zoom/Meet/Discord tidak terdeteksi, suaramu tetap ditranskrip"}[live]
                print(f"  ({msg})", file=sys.stderr)
                last = live
            state["live"] = live
            time.sleep(0.5 if btn else 3)


def is_noise(s):
    # aturan bawaan Whisper untuk "tidak ada suara" + teks berulang (compression ratio tinggi)
    return (s.no_speech_prob > 0.6 and s.avg_logprob < -1) or s.compression_ratio > 2.4


def groq_text(audio, key, prompt=None):
    """Kirim satu potongan suara ke Groq (gratis, dengan batas kuota), kembalikan teksnya."""
    wav = io.BytesIO()
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    fields = {"model": "whisper-large-v3", "language": "id", "temperature": "0",
              "response_format": "verbose_json"}
    if prompt:
        fields["prompt"] = prompt
    b = "----transcriplive"
    body = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                    for k, v in fields.items())
    body += (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
             f'Content-Type: audio/wav\r\n\r\n').encode() + wav.getvalue() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request("https://api.groq.com/openai/v1/audio/transcriptions", body, {
        "Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={b}",
        "User-Agent": "transcrip-live"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return groq_parse(json.load(r))


def groq_parse(d):
    # hasil Groq punya angka yang sama dengan Whisper lokal, jadi saringan is_noise tetap dipakai
    segs = [types.SimpleNamespace(**s) for s in d.get("segments") or []]
    if not segs:
        return d.get("text", "").strip()
    return " ".join(s.text.strip() for s in segs if not is_noise(s)).strip()


assert groq_parse({"text": "x", "segments": [
    {"text": " Halo semua.", "no_speech_prob": 0.01, "avg_logprob": -0.2, "compression_ratio": 1.1},
    {"text": " Terima kasih.", "no_speech_prob": 0.9, "avg_logprob": -1.5, "compression_ratio": 1.0}]}) == "Halo semua."
assert groq_parse({"text": " Halo "}) == "Halo"


def cut_point(speech, n):
    """Sampel tempat audio dipotong, atau None kalau orang masih bicara.
    Potong di akhir bicara kalau sudah ada jeda; kalau buffer penuh, potong di jeda terakhir."""
    if n - speech[-1]["end"] >= PAUSE * RATE:
        return n
    if n >= MAX_BUF * RATE:
        return speech[-1]["start"] if len(speech) > 1 and speech[-1]["start"] > 0 else n
    return None


assert cut_point([{"start": 0, "end": 16000}], 32000) == 32000                      # sudah jeda
assert cut_point([{"start": 0, "end": 32000}], 32000) is None                        # masih bicara
assert cut_point([{"start": 0, "end": 8}, {"start": 9, "end": 10**7}], 10**7) == 9   # penuh, potong di jeda


def main():
    p = argparse.ArgumentParser()
    p.add_argument("url", nargs="?", help="link YouTube Live")
    p.add_argument("--speaker", action="store_true", help="transkrip suara laptop (Meet, Zoom, dll), bukan URL")
    p.add_argument("--mic", action="store_true", help="ikut transkrip suara mikrofon kamu")
    p.add_argument("--model", default="small",
                   help="large-v3-turbo (akurat) / small (ringan) / base (paling ringan)")
    p.add_argument("--out", default="transkrip.txt")
    p.add_argument("--api", choices=["groq"],
                   help="proses suara di server Groq (butuh GROQ_API_KEY); model lokal jadi cadangan")
    p.add_argument("--prompt", help='ejaan yang benar untuk nama/istilah, mis. "Universitas Atma Luhur, Pak Budi, Laravel"')
    a = p.parse_args()
    if bool(a.url) == (a.speaker or a.mic):
        p.error("isi salah satu: URL YouTube, atau --speaker dan/atau --mic")
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if a.api and not key:
        p.error('--api groq butuh API key. Jalankan sekali di PowerShell: setx GROQ_API_KEY "key-kamu", lalu buka terminal baru')

    print("Memuat model...", file=sys.stderr)
    # model disimpan di samping script, bukan di cache C:
    model = WhisperModel(a.model, device="auto", compute_type="int8",
                         download_root=os.path.join(APP_DIR, "models"))
    chunks = youtube_chunks(a.url) if a.url else device_chunks(a.speaker, a.mic)
    print("Mulai mendengarkan... (Ctrl+C untuk berhenti)", file=sys.stderr)

    vad = VadOptions(min_silence_duration_ms=400)
    bufs = {}  # buffer terpisah per sumber, supaya tiap kalimat tahu siapa yang bicara
    api_err = None  # supaya pesan gagal Groq tidak diulang tiap kalimat
    with open(a.out, "a", encoding="utf-8") as f:
        for label, chunk in chunks:
            buf = bufs[label] = np.concatenate([bufs.get(label, np.zeros(0, np.float32)), chunk])
            speech = get_speech_timestamps(buf, vad)
            if not speech:  # hening/musik: buang, sisakan 1 detik kalau ada awal kata
                bufs[label] = buf[-RATE:]
                continue
            cut = cut_point(speech, len(buf))
            if cut is None:  # masih di tengah kalimat
                continue
            # Groq menghitung tiap kiriman minimal 10 detik: kumpulkan kalimat dulu supaya kuota hemat
            if a.api and api_err is None and cut == len(buf) < GROQ_MIN * RATE:
                continue
            text = None
            if a.api:
                try:
                    text = groq_text(buf[:cut], key, a.prompt)
                    if api_err:
                        print("  (Groq tersambung lagi)", file=sys.stderr)
                        api_err = None
                except Exception as e:  # kuota habis, internet putus, key salah: pakai model lokal
                    err = getattr(e, "code", None) or type(e).__name__
                    if err != api_err:
                        print(f"  (Groq gagal: {err}, pakai model lokal dulu)", file=sys.stderr)
                        api_err = err
            if text is None:
                segs, _ = model.transcribe(buf[:cut], language="id", beam_size=1, temperature=0,
                                           condition_on_previous_text=False, initial_prompt=a.prompt)
                text = " ".join(s.text.strip() for s in segs if not is_noise(s)).strip()
            bufs[label] = buf[cut:]
            # Whisper suka mengarang kalimat penutup ini saat jeda/musik
            # Whisper kadang mengulang isi --prompt saat suaranya tidak jelas
            if a.prompt and text.lower().strip(".!? ") == a.prompt.lower().strip(".!? "):
                text = ""
            if text and text.lower().strip(".!? ") not in HALU:
                tag = f" [{label}]" if label else ""
                line = f"[{datetime.datetime.now():%H:%M:%S}]{tag} {text}"
                print(line, flush=True)
                f.write(line + "\n"); f.flush()
    print("Selesai.", file=sys.stderr)


if __name__ == "__main__":
    if FROZEN and len(sys.argv) == 1:  # exe diklik dua kali: langsung mode meeting
        sys.argv += ["--speaker", "--mic"]
    try:
        main()
    except KeyboardInterrupt:
        pass
    finally:
        if FROZEN:  # supaya jendela tidak langsung tertutup dan pesan error sempat dibaca
            input("\nTekan Enter untuk menutup...")
