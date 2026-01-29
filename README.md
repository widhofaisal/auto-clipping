# Local Video Clipper 🎬

**Aplikasi Desktop untuk mengubah video menjadi banyak short video (YouTube Shorts / Reels / TikTok)**

## ✨ Fitur Utama

✅ **Simple Mode - Manual Timestamp Cutting**
- **Cut video by timestamp (default mode)**
- Input multiple clips sekaligus (bulk processing)
- Support berbagai format waktu (detik, menit, jam)
- Tidak perlu transcribe atau auto-detect
- **Perfect untuk workflow cepat!**

✅ **Advanced Mode - Auto Highlight Detection**
- Auto transcribe audio ke teks
- Auto detect highlight berdasarkan audio, keyword, dan jeda
- Auto potong video menjadi clips 15-60 detik
- Optional: dapat dinonaktifkan jika tidak diperlukan

✅ **Flexible Crop Modes**
- **Letterbox (default)**: Keep full video, add black bars (no crop)
- **Center Crop**: Crop from center without face detection
- **Smart Crop**: Auto-detect face and crop intelligently
- Convert ke format 9:16 (portrait untuk shorts)

✅ **100% Gratis, Open-Source, dan Offline**
- Tidak ada biaya tersembunyi
- Tidak butuh API key atau GPU
- Berjalan lancar di RAM 8GB dengan CPU Intel/AMD

## 🎮 Cara Menggunakan

### Mode 1: Simple Mode (Manual Timestamps) - **RECOMMENDED**

**Paling cepat dan mudah!** Tidak perlu transcribe atau auto-detect.

1. **Load Video**
   - Tab 1: "Load Local Video" atau paste YouTube URL
   - Skip transcription (langsung ke Tab 3)

2. **Input Timestamps** (Tab 3: Create Clips)
   - Pilih "Manual Timestamps (Simple Mode)"
   - Input timestamps di text area (satu clip per baris)
   
   **Format yang didukung:**
   ```
   0,30           → 0 detik sampai 30 detik
   1:50,3:20      → 1 menit 50 detik sampai 3 menit 20 detik
   0:45-1:15      → 45 detik sampai 1 menit 15 detik
   26,110         → 26 detik sampai 110 detik
   1:30:00,2:00:00 → 1 jam 30 menit sampai 2 jam
   ```
   
   **Multiple clips sekaligus:**
   ```
   0,30
   45,75
   1:50,3:20
   5:00,6:30
   ```

3. **Validate Timestamps**
   - Klik "✓ Validate Timestamps"
   - Cek preview: berapa clip, durasi masing-masing
   
4. **Choose Crop Mode**
   - **Letterbox (No Crop)** ← **Default & Recommended**
     - Keep full video
     - Add black bars top/bottom
     - No face detection needed
   
   - **Center Crop**
     - Simple center crop
     - Fast processing
   
   - **Smart Crop (Face Detection)**
     - Auto detect face
     - Crop centered on face
     - Slower but intelligent

5. **Create Clips**
   - Set project name
   - ✅ Convert to Vertical (9:16)
   - ✅/❌ Add Subtitles (optional, butuh transcribe dulu)
   - Klik "Create All Clips"
   - Output di folder `outputs/project_name/`

**Preset Buttons (Quick Examples):**
- **0-30s**: Insert "0,30"
- **0-1min**: Insert "0,60"
- **3x 30s**: Insert 3 clips @ 30 detik
- **Minutes**: Insert contoh dengan format menit

---

### Mode 2: Advanced Mode (Auto-Detect Highlights)

## 🏗️ Project Structure

```
local-video-clipper/
├── app/
│   ├── ui/
│   │   ├── main_window.py           # Main GUI (4 tabs)
│   │   └── subtitle_editor_dialog.py # Subtitle editor
│   ├── services/
│   │   ├── youtube_downloader.py    # yt-dlp wrapper
│   │   ├── transcriber.py           # faster-whisper
│   │   ├── highlight_detector.py    # Auto highlight detection
│   │   ├── video_cutter.py          # Cut & process clips
│   │   ├── face_detector.py         # Face detection (OpenCV)
│   │   └── subtitle_generator.py    # Generate SRT files
│   └── utils/
│       ├── ffmpeg_utils.py          # FFmpeg operations
│       └── audio_utils.py           # librosa audio analysis
├── cache/                # Transcription cache (auto-created)
├── downloads/            # YouTube downloads (auto-created)
├── ffmpeg/               # FFmpeg binaries (auto-installed)
├── models/               # Whisper models (auto-downloaded)
├── outputs/              # Output clips (auto-created)
│   └── project_name/
│       ├── clip_001.mp4
│       ├── clip_002.mp4
│       └── ...
├── temp/                 # Temporary files (auto-created)
├── venv/                 # Python virtual env (auto-created)
├── config.py             # Configuration settings
├── main.py               # Application entry point
├── requirements.txt      # Python dependencies
├── start.bat             # 🚀 ALL-IN-ONE LAUNCHER (run this!)
└── README.md             # This documentation
```
└── README.md             # This file
```

### Key Files

| File | Purpose |
|------|---------|
| **[start.bat](start.bat)** | 🚀 **ALL-IN-ONE LAUNCHER** - Complete auto-setup & run |
| [main.py](main.py) | Application entry point |
| [config.py](config.py) | All configuration settings |
| [app/ui/main_window.py](app/ui/main_window.py) | Main GUI with 4 tabs |
| [app/services/video_cutter.py](app/services/video_cutter.py) | Core video processing |
| [app/utils/ffmpeg_utils.py](app/utils/ffmpeg_utils.py) | FFmpeg wrapper |

---

---

## 📦 Dependencies

| Library | Version | Purpose |
|---------|---------|---------|
| **PyQt5** | 5.15.10 | GUI framework |
| **yt-dlp** | 2024.3.10 | YouTube downloader |
| **faster-whisper** | 1.0.3 | Speech-to-text (CPU-optimized) |
| **librosa** | 0.10.1 | Audio analysis |
| **ffmpeg-python** | 0.2.0 | FFmpeg wrapper |
| **opencv-python** | 4.8+ | Face detection (Haar Cascade) |

### Why faster-whisper?
- ✅ **4x faster** than OpenAI Whisper on CPU
- ✅ **Accurate** for Indonesian & English
- ✅ **int8 quantization** for speed
- ✅ **100% offline** after model download
- ✅ Model `base` (74 MB) = best balance

---

## 📂 Output Structure

```
outputs/
└── project_name/
    ├── clip_001.mp4
    ├── clip_002.mp4
    ├── clip_003.mp4
    ├── subtitle_001.srt   (if generated)
    ├── subtitle_002.srt
    └── ...
```

**Each clip:**
- Format: MP4 (H.264 + AAC)
- Resolution: 1080x1920 (9:16 portrait)
- Subtitle: Burned-in (if enabled)
- Duration: 15-60 seconds (configurable)

---

## 🔧 Advanced Usage

### Python Script API

```python
from app.services import VideoCutter
from app.utils.ffmpeg_utils import get_video_info

# Simple mode: Manual timestamps
video_path = "path/to/video.mp4"

# Define clips
clips = [
    {'clip_number': 1, 'start': 0, 'end': 30},
    {'clip_number': 2, 'start': 45, 'end': 75},
    {'clip_number': 3, 'start': 110, 'end': 200},
]

# Create clips
cutter = VideoCutter()
clip_paths = cutter.create_clips(
    video_path,
    clips,
    project_name="my_shorts",
    convert_vertical=True,
    add_subtitles=False,
    crop_mode="letterbox"  # or "center" or "auto"
)

print(f"✅ Created {len(clip_paths)} clips!")
```

### Custom Highlight Detection

```python
from app.services import HighlightDetector
from app.utils.audio_utils import extract_audio

audio_path = extract_audio(video_path, "temp_audio.wav")

detector = HighlightDetector()
highlights = detector.detect_highlights(
    audio_path,
    transcription=None,  # Optional
    video_duration=600,  # 10 minutes
    mode="audio"         # "audio", "keyword", "silence", or "auto"
)

clips = detector.split_into_clips(
    highlights,
    max_clips=10,
    video_duration=600
)
```

---

## 🚀 Installation & Setup

### Quick Start (Windows) - **ONE COMMAND!**

Just run:
```bash
start.bat
```

**That's it!** The script will automatically:
1. ✅ Check Python installation
2. ✅ Create virtual environment (if needed)
3. ✅ Install dependencies (if needed)
4. ✅ Check/Install FFmpeg (if needed)
5. ✅ Launch application

**First-time setup:**
- Takes ~5-10 minutes (downloading dependencies)
- Requires internet connection
- Automatic everything!

**Subsequent runs:**
- Instant launch (checks only)
- No reinstallation needed

---

### Manual Installation (If start.bat Fails)

**1. Install Python 3.10+**
- Download: [python.org](https://www.python.org/downloads/)
- ✅ Check "Add Python to PATH" during install

**2. Install FFmpeg** (Optional - start.bat can auto-install)
- Option A: Let `start.bat` auto-install to C:\ffmpeg
- Option B: Manual download from [gyan.dev/ffmpeg](https://www.gyan.dev/ffmpeg/builds/)
  - Extract and add to system PATH
  - Or place binaries in `ffmpeg/` folder (portable mode)

**3. Install Python Dependencies** (Optional - start.bat auto-installs)
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

**4. Run**
```bash
start.bat
```

---

### Verify Installation

```bash
# Check Python
python --version

# Check FFmpeg (after first run of start.bat)
ffmpeg -version

# Check dependencies (after first run)
venv\Scripts\activate
pip list | findstr "PyQt5 yt-dlp faster-whisper"
```

---

## ⚙️ Configuration

Edit [config.py](config.py):

```python
# Whisper settings (for transcription)
WHISPER_MODEL = "base"  # tiny, base, small
WHISPER_COMPUTE_TYPE = "int8"  # fastest on CPU

# Clip settings
MIN_CLIP_DURATION = 15  # seconds
MAX_CLIP_DURATION = 60
OPTIMAL_CLIP_DURATION = 30

# Video settings
TARGET_RESOLUTION = (1080, 1920)  # 9:16 portrait
VIDEO_CODEC = "libx264"
AUDIO_CODEC = "aac"

# FFmpeg
FFMPEG_THREADS = 4  # CPU threads
FFMPEG_PRESET = "medium"  # ultrafast to veryslow

# Highlight detection
VOLUME_THRESHOLD = 0.6
SILENCE_THRESHOLD = -40  # dB
HIGHLIGHT_KEYWORDS = ["jadi", "intinya", "penting", ...]
```

---

## 🎮 Cara Menggunakan

### Mode 2: Advanced Mode (Auto-Detect Highlights)

**Untuk video panjang yang perlu auto-detection highlights**

#### **Tab 1: Download & Transcribe**
1. Paste URL YouTube atau "Load Local Video"
2. ✅ Enable Subtitles (jika butuh subtitle)
3. ✅ Enable Auto-Detect (jika butuh auto detection)
4. Klik "Start Transcription"
5. Tunggu proses selesai (~1-2 menit per 10 menit video)

#### **Tab 2: Detect Highlights**
1. Pilih detection mode:
   - **Auto**: Kombinasi semua metode (recommended)
   - **Audio Energy**: Berdasarkan volume tinggi
   - **Keywords**: Berdasarkan kata kunci penting
   - **Silence**: Berdasarkan jeda natural
2. Set max clips (default: 10)
3. Klik "Detect Highlights"
4. Review hasil di table
5. (Optional) Preview & Edit subtitles untuk setiap clip

#### **Tab 3: Create Clips**
1. Pilih "Auto-Detected Highlights"
2. Set project name
3. Choose crop mode (Letterbox / Center / Smart Crop)
4. Klik "Create All Clips"

---

## 📖 Time Format Examples

| Format | Example | Meaning |
|--------|---------|---------|
| Seconds | `26,110` | 26s to 110s |
| Minutes | `1:50,3:20` | 1m50s to 3m20s |
| Hours | `1:30:00,2:00:00` | 1h30m to 2h |
| Mixed | `26,1:50` | 26s to 1m50s |
| Range | `0:45-1:15` | 45s to 1m15s |
| Separator | `0,30` or `0-30` or `0 to 30` | All work! |

**Multiple clips:**
```
0,30
1:50,3:20
5:00-6:30
```

**Validation:**
- ✅ Start time < End time
- ✅ End time ≤ Video duration
- ✅ No negative times
- Preview shows: clip count, duration each

---

## 🎨 Crop Modes Explained

### 1. Letterbox (No Crop) - **DEFAULT**
```
┌─────────────────┐
│   BLACK BAR     │ ← Added padding
├─────────────────┤
│                 │
│   FULL VIDEO    │ ← Original video (scaled)
│   (landscape)   │
│                 │
├─────────────────┤
│   BLACK BAR     │ ← Added padding
└─────────────────┘
```
- **Pros**: No content lost, full video visible
- **Cons**: Black bars top/bottom (landscape video)
- **Best for**: Interviews, talking heads, content-rich videos

### 2. Center Crop
```
Original:                   Cropped:
┌───────────────────┐       ┌─────┐
│  [  CONTENT  ]    │  →    │CONT │
│     CENTER        │       │ENT  │
└───────────────────┘       └─────┘
```
- **Pros**: Fast, no face detection overhead
- **Cons**: May lose important content on edges
- **Best for**: Centered subjects, simple compositions

### 3. Smart Crop (Face Detection)
```
Original:                   Cropped:
┌───────────────────┐       ┌─────┐
│  😊   [CONTENT]   │  →    │ 😊  │ ← Face centered
│  FACE             │       │     │
└───────────────────┘       └─────┘
```
- **Pros**: Intelligent cropping, face always visible
- **Cons**: Slower (face detection overhead)
- **Best for**: Vlogs, presentations, single-person videos

---
```python
from app.services import (
    YouTubeDownloader,
    Transcriber,
    HighlightDetector,
    VideoCutter,
)
from app.utils import extract_audio, get_video_info

# 1. Download video
downloader = YouTubeDownloader()
video_path = downloader.download_video("https://youtube.com/watch?v=...")

# 2. Transcribe
audio_path = extract_audio(video_path, "audio.wav")
transcriber = Transcriber(model_size="base")
transcription = transcriber.transcribe(audio_path)

# 3. Detect highlights
video_info = get_video_info(video_path)
detector = HighlightDetector()
highlights = detector.detect_highlights(
    audio_path,
    transcription,
    video_info['duration']
)
clips = detector.split_into_clips(highlights, max_clips=10)

# 4. Create clips
cutter = VideoCutter()
clip_paths = cutter.create_clips(
    video_path,
    clips,
    project_name="my_shorts",
    convert_vertical=True,
    add_subtitles=True,
    subtitle_data=transcription
)

print(f"Created {len(clip_paths)} clips!")
```

## 🎯 How It Works

### Simple Mode (Manual Timestamps)
```
1. User inputs timestamps
   ↓
2. Parse and validate timestamps
   ↓
3. Cut video at specified times
   ↓
4. Convert to vertical (optional crop modes)
   ↓
5. Burn subtitles (if enabled)
   ↓
6. Export clips
```

### Advanced Mode (Auto Highlight Detection)
```
1. Download/Load video
   ↓
2. Extract audio → Transcribe (faster-whisper)
   ↓
3. Analyze:
   - Audio energy (volume peaks)
   - Keywords (important phrases)
   - Silence (natural pauses)
   ↓
4. Score and rank highlights
   ↓
5. Split into optimal clips
   ↓
6. Cut → Convert → Subtitle → Export
```

### Crop Modes (Technical)

**Letterbox:**
```python
# Scale to fit, add padding
vf = "scale=1080:1920:force_original_aspect_ratio=decrease,
      pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black"
```

**Center Crop:**
```python
# Calculate center position
crop_x = (input_width - crop_width) // 2
crop_y = (input_height - crop_height) // 2
vf = f"crop={crop_width}:{crop_height}:{crop_x}:{crop_y}"
```

**Smart Crop (Face Detection):**
```python
# 1. Detect face with OpenCV Haar Cascade
faces = cascade.detectMultiScale(frame, ...)

# 2. Calculate median face position (robust)
face_x = median([face.x for face in faces])
face_y = median([face.y for face in faces])

# 3. Center crop on face
crop_x = face_x - crop_width // 2
crop_y = face_y - crop_height // 2
```

---

## ⚙️ Configuration

Edit [config.py](config.py) untuk customize settings:

```python
# Whisper settings
WHISPER_MODEL = "base"  # tiny, base, small
WHISPER_COMPUTE_TYPE = "int8"  # int8 = fastest on CPU

# Clip settings
MIN_CLIP_DURATION = 15  # seconds
MAX_CLIP_DURATION = 60
OPTIMAL_CLIP_DURATION = 30

# Video settings
TARGET_RESOLUTION = (1080, 1920)  # 9:16 portrait
VIDEO_CODEC = "libx264"
FFMPEG_PRESET = "medium"  # faster = quick, slower = better quality

# Highlight detection
VOLUME_THRESHOLD = 0.6  # 0-1
SILENCE_THRESHOLD = -40  # dB
HIGHLIGHT_KEYWORDS = ["jadi", "intinya", ...]
```

## 💡 Performance Tips

### 1. Use Simple Mode for Speed
- Skip transcription completely
- Direct timestamp input
- **10x faster** than auto-detect mode

### 2. Choose Right Crop Mode
| Mode | Speed | Quality |
|------|-------|---------|
| Letterbox | 🔥🔥🔥 Fast | Full video |
| Center Crop | 🔥🔥🔥 Fast | May lose edges |
| Smart Crop | 🔥🔥 Slower | Intelligent |

### 3. Whisper Model Selection
| Model | Size | Speed | Accuracy |
|-------|------|-------|----------|
| tiny | 39 MB | 🔥🔥🔥 | ⭐⭐ |
| **base** | 74 MB | 🔥🔥 | ⭐⭐⭐ |
| small | 244 MB | 🔥 | ⭐⭐⭐⭐ |

### 4. CPU Threads Optimization
```python
# config.py
FFMPEG_THREADS = 4  # Match your CPU cores
```
Check: Task Manager → Performance → CPU

### 5. FFmpeg Preset
```python
FFMPEG_PRESET = "fast"  # Faster encoding
# Options: ultrafast > fast > medium > slow
```

### 6. Parallel Processing
Edit [video_cutter.py](app/services/video_cutter.py):
```python
parallel=True  # Process clips simultaneously
```
⚠️ Uses more CPU/RAM

### 7. Skip Features You Don't Need
```python
# In UI or code
convert_vertical=False  # Skip vertical conversion
add_subtitles=False     # Skip subtitle burning
```

### Benchmark (Intel i5, 8GB RAM, base model)

| Workflow | 10min video | 30min video | 60min video |
|----------|-------------|-------------|-------------|
| **Simple Mode** (no transcribe) | ~2 min | ~6 min | ~12 min |
| **Auto Mode** (with transcribe) | ~5 min | ~15 min | ~30 min |

**Bottleneck**: Transcription (CPU-bound)

## 🐛 Troubleshooting

### Timestamp Parsing Errors
```
Error: No valid timestamps found
```
**Solusi**: 
- Check format: `start,end` or `start-end`
- One clip per line
- Use supported time formats (see examples above)
- Click "✓ Validate Timestamps" first

### FFmpeg Not Found
```
Error: FFmpeg is not installed
```
**Solusi**: 
1. Install FFmpeg: `install_ffmpeg.bat`
2. Or download from [gyan.dev/ffmpeg](https://www.gyan.dev/ffmpeg/builds/)
3. Add to PATH: System Properties → Environment Variables

### Face Detection Issues
```
Warning: No face detected - using fallback crop
```
**Solusi**: 
- Switch to **Letterbox mode** (no face detection needed)
- Or use **Center Crop** mode
- Smart Crop works best with clear, centered faces

### Transcription Too Slow
**Solusi**:
1. Use `tiny` model (3x faster than `base`)
2. Set higher `FFMPEG_THREADS` in config.py
3. Close background applications
4. Skip transcription if using Simple Mode

### Out of Memory
```
MemoryError: Unable to allocate array
```
**Solusi**: 
1. Use `tiny` model instead of `base`
2. Close other applications
3. Process shorter videos
4. Restart application

### Video Duration Mismatch
```
Error: End time exceeds video duration
```
**Solusi**: 
- Check video duration first (shown in UI after load)
- Adjust timestamps accordingly
- Use "✓ Validate Timestamps" to preview

### Clips Too Short/Long
**Solusi**: Edit [config.py](config.py):
```python
MIN_CLIP_DURATION = 20  # Increase minimum
MAX_CLIP_DURATION = 45  # Decrease maximum
```

---

## 📂 Output Structure

```
outputs/
└── project_name/
    ├── clip_001.mp4
    ├── clip_002.mp4
    ├── clip_003.mp4
    └── ...
```

Setiap clip:
- Format: MP4 (H.264 + AAC)
- Resolution: 1080x1920 (9:16)
- Subtitle: Burned-in (jika enabled)
- Duration: 15-60 seconds

## 🤝 Contributing

Contributions welcome! Areas for improvement:

### Feature Ideas
- 🎨 More crop modes (rule of thirds, custom positions)
- 🎬 Video effects (transitions, filters)
- 🌐 More languages (Arabic, Spanish, etc.)
- 📊 Analytics dashboard (clip performance metrics)
- 🎵 Music detection and sync
- 🔄 Batch processing multiple videos

### Technical Improvements
- ⚡ Performance optimization (GPU support?)
- 🧪 Unit tests
- 📱 Mobile-friendly export presets
- 🎛️ Advanced subtitle styling
- 🔌 Plugin system

**How to contribute:**
1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

---

## 📄 License

MIT License - Free to use, modify, and distribute!

See [LICENSE](LICENSE) for full details.

---

## 🙏 Credits & Technologies

Built with love using:

| Technology | Purpose |
|------------|---------|
| [PyQt5](https://www.riverbankcomputing.com/software/pyqt/) | Cross-platform GUI framework |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | YouTube video downloader |
| [faster-whisper](https://github.com/guillaumekln/faster-whisper) | Fast CPU-based speech recognition |
| [FFmpeg](https://ffmpeg.org/) | Video processing engine |
| [librosa](https://librosa.org/) | Audio analysis library |
| [OpenCV](https://opencv.org/) | Computer vision & face detection |

**Special thanks to:**
- Systran for faster-whisper optimization
- yt-dlp team for maintaining awesome downloader
- FFmpeg community for powerful video tools

---

## 📧 Support & Community

- 🐛 **Bug Reports**: Open an issue on GitHub
- 💡 **Feature Requests**: Open a discussion
- 📖 **Documentation**: This README + code comments
- 💬 **Questions**: GitHub Discussions

---

## 🎉 Quick Start Checklist

Ready in 1 minute:

- [ ] Python 3.10+ installed
- [ ] Downloaded/cloned this repository
- [ ] Run `start.bat`
- [ ] Wait for auto-setup (first time only)
- [ ] Application launches automatically!

**That's it!** No manual setup needed.

---

**Made with ❤️ for content creators**

**100% Free • 100% Open-Source • 100% Local • 0% Cloud**
