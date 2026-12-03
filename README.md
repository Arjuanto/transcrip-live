# transcrip-live

**Bahasa Indonesia** | [English](README.en.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)
![Platform: Windows](https://img.shields.io/badge/platform-Windows-0078D6.svg)
![Bahasa: Indonesia](https://img.shields.io/badge/bahasa-Indonesia-red.svg)
[![GitHub stars](https://img.shields.io/github/stars/Arjuanto/transcrip-live?style=flat)](https://github.com/Arjuanto/transcrip-live/stargazers)

Transkrip **realtime** Bahasa Indonesia yang jalan di laptop sendiri, tanpa internet untuk proses suaranya dan tanpa biaya API. Memakai [faster-whisper](https://github.com/SYSTRAN/faster-whisper).

Bisa mentranskrip:
- **YouTube Live** (atau video YouTube biasa) dari link-nya.
- **Suara laptop**: semua yang keluar dari speaker/headset, jadi bisa untuk Google Meet, Zoom, Teams, Discord, dll.
- **Mikrofon kamu**, dengan label `[Saya]` dan `[Peserta]` supaya jelas siapa yang bicara.

Contoh hasil (model `small`):

![Contoh hasil transkrip di terminal, dengan label [Peserta] dan [Saya]](docs/demo.svg)

<sub>Hasil uji coba: klip berita 40 detik, setengah pertama sebagai suara peserta, setengah kedua sebagai suara mikrofon. Kata "sedihana" (seharusnya "sederhana") adalah salah dengar dari model. Kalimat "5% di" terpotong karena audionya dipindah ke mikrofon di tengah kalimat.</sub>

## Kebutuhan

- **Windows 10/11** (perekaman suara laptop dan deteksi mute hanya untuk Windows).
- **Python 3.12**.
- Ruang disk ±500 MB untuk model `small` (diunduh otomatis saat pertama jalan).
- Tidak perlu kartu grafis. Kalau ada kartu grafis NVIDIA, otomatis dipakai supaya lebih cepat.

## Cara pasang

### Cara mudah: unduh exe (tanpa Python)

1. Buka halaman [Releases](https://github.com/Arjuanto/transcrip-live/releases/latest), unduh `transcrip-live-windows-x64.zip`.
2. Ekstrak zip-nya ke folder mana saja, misalnya `D:\transcrip-live`.
3. Klik dua kali `transcrip-live.exe`. Script langsung mulai dalam mode meeting (`--speaker --mic`).

Catatan:
- Saat pertama dijalankan, model `small` (±460 MB) diunduh dulu ke folder `models` di samping exe.
- Windows mungkin menampilkan peringatan "Windows protected your PC", karena exe ini tidak punya tanda tangan digital berbayar. Klik **More info → Run anyway** kalau kamu mengunduhnya dari halaman Releases di atas.
- Pilihan lain tetap bisa dipakai lewat PowerShell, misalnya: `.\transcrip-live.exe "https://www.youtube.com/watch?v=XXXX" --api groq`

### Cara manual (dengan Python)

```powershell
git clone https://github.com/Arjuanto/transcrip-live.git
cd transcrip-live
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Cara pakai

**Meeting (Meet, Zoom, Teams, Discord, dll):**

```powershell
.venv\Scripts\python live_transcript.py --speaker --mic
```

- `--speaker`: rekam suara peserta lain (yang keluar dari speaker/headset).
- `--mic`: ikut rekam suaramu dari mikrofon.

**YouTube Live:**

```powershell
.venv\Scripts\python live_transcript.py "https://www.youtube.com/watch?v=XXXX"
```

Tekan `Ctrl+C` untuk berhenti. Hasilnya tampil di layar dan disimpan ke `transkrip.txt` (bisa diganti dengan `--out nama-file.txt`).

### Pilihan model

| Model | Kecepatan* | Ketepatan |
|---|---|---|
| `base` | 1,6 detik | sering salah dengar kata |
| `small` (default) | 4,3 detik | bagus, sesekali salah satu kata |
| `large-v3-turbo` | 15,5 detik | paling bagus, paling berat |

\*Waktu proses 40 detik suara di Ryzen 7 5800HS tanpa kartu grafis.

Contoh: `--model large-v3-turbo`. Model disimpan di folder `models/` di samping script.

### Ejaan nama dan istilah (`--prompt`)

Whisper sering salah menulis nama orang, nama kampus, atau istilah khusus. Beri contoh ejaan yang benar lewat `--prompt`:

```powershell
.venv\Scripts\python live_transcript.py --speaker --mic --prompt "Kuliah Pemrograman Web di Universitas Atma Luhur bersama Pak Budi, membahas Laravel dan MySQL."
```

Tips:
- **Tulis sebagai kalimat biasa**, lengkap dengan huruf kapital dan titik. Whisper meniru gaya tulisan prompt. Kalau prompt hanya berupa daftar kata tanpa titik, hasil transkrip juga ikut kehilangan huruf kapital dan tanda baca.
- **Buat singkat.** Batasnya sekitar 224 token, kira-kira 2–3 kalimat.
- Berlaku untuk model lokal dan `--api groq`.

### Pakai Groq (opsional, gratis dengan batas kuota)

Kalau laptop terasa berat, suara bisa diproses di server [Groq](https://console.groq.com) dengan model `whisper-large-v3`, yang lebih akurat dari `small`.

1. Daftar di Groq dan buat API key.
2. Simpan key-nya sekali di PowerShell, lalu buka terminal baru:

   ```powershell
   setx GROQ_API_KEY "key-kamu"
   ```

3. Jalankan dengan `--api groq`:

   ```powershell
   .venv\Scripts\python live_transcript.py --speaker --mic --api groq
   ```

Kalau kuota habis, internet putus, atau key salah, script otomatis memakai model lokal supaya transkrip tidak berhenti.

Supaya kuota gratis awet, script mengumpulkan kalimat sampai sekitar 10 detik sebelum mengirimnya ke Groq, karena Groq menghitung setiap kiriman minimal 10 detik. Akibatnya, teks muncul sekitar 10–15 detik setelah diucapkan. Dengan cara ini, live 2 jam hanya memakai sekitar setengah dari kuota gratis per jam.

Perlu diingat: dengan `--api groq`, **suara meeting dikirim ke server Groq**. Beri tahu peserta lain.

## Deteksi mute

Kalau memakai `--mic`, script membaca tombol mikrofon di **Zoom** (aplikasi desktop), **Google Meet** (Chrome/Edge), dan **Discord** (aplikasi desktop). Saat kamu mute di sana, suaramu tidak ditranskrip.

Batasannya:
- Untuk Meet, tab Meet harus sedang aktif di jendelanya.
- Kalau aplikasi meeting tidak terdeteksi, suaramu tetap ditranskrip.
- Cara ini membaca tampilan aplikasi, jadi bisa berhenti bekerja kalau Zoom/Meet/Discord mengubah tampilannya.
- Cara paling andal: pakai tombol mute mikrofon di laptop/Windows. Itu mematikan mic untuk meeting dan untuk script sekaligus.

## Tips

- **Pakai headset.** Kalau suara meeting keluar dari speaker, mikrofon ikut menangkapnya dan kalimat peserta bisa tertulis dua kali.
- **Jalankan script sebelum meeting mulai.** Kalau kamu pindah perangkat suara (misalnya ke headset Bluetooth) di tengah jalan, jalankan ulang script-nya.
- `[Peserta]` berarti semua orang selain kamu. Script tidak membedakan peserta satu per satu.

## Etika dan aturan

- **Minta izin** sebelum mentranskrip meeting. Isi meeting menyangkut privasi orang lain.
- Fitur YouTube memakai [yt-dlp](https://github.com/yt-dlp/yt-dlp). Mengambil audio YouTube secara langsung bisa melanggar Ketentuan Layanan YouTube. Gunakan dengan bijak dan tanggung sendiri risikonya.

## Lisensi

[MIT](LICENSE)
