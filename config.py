"""
Configuration file untuk Local Video Clipper
Semua setting aplikasi ada di sini
"""
import os
from pathlib import Path

# Base directories
BASE_DIR = Path(__file__).parent
DOWNLOADS_DIR = BASE_DIR / "downloads"
OUTPUTS_DIR = BASE_DIR / "outputs"
MODELS_DIR = BASE_DIR / "models"
TEMP_DIR = BASE_DIR / "temp"
CACHE_DIR = BASE_DIR / "cache"  # For transcription cache

# Create directories if not exist
for directory in [DOWNLOADS_DIR, OUTPUTS_DIR, MODELS_DIR, TEMP_DIR, CACHE_DIR]:
    directory.mkdir(exist_ok=True)

# Whisper settings
WHISPER_MODEL = "base"  # Options: tiny, base, small, medium (base = balance speed/accuracy)
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"  # int8 lebih cepat di CPU, lebih compatible
WHISPER_LANGUAGE = None  # None = auto-detect, or "id" / "en"

# Video processing settings
TARGET_ASPECT_RATIO = (9, 16)  # Portrait untuk shorts
TARGET_RESOLUTION = (1080, 1920)  # Width x Height
VIDEO_CODEC = "libx264"
AUDIO_CODEC = "aac"
VIDEO_BITRATE = "2M"
AUDIO_BITRATE = "128k"

# Clip settings
MIN_CLIP_DURATION = 15  # seconds
MAX_CLIP_DURATION = 60  # seconds
OPTIMAL_CLIP_DURATION = 30  # seconds

# Highlight detection settings
# Volume-based detection
VOLUME_THRESHOLD = 0.6  # 0-1, deteksi bagian dengan volume tinggi
VOLUME_WINDOW_SIZE = 2.0  # seconds

# Silence detection
SILENCE_THRESHOLD = -40  # dB
MIN_SILENCE_DURATION = 1.0  # seconds

# Keyword detection - OPTIMIZED FOR VIRAL/FYP CONTENT
# Fokus pada kata-kata yang engaging dan memicu emosi/curiosity
HIGHLIGHT_KEYWORDS = [
    # Hook words (pembuka yang menarik)
    "rahasia", "secret", "ternyata", "turns out", "shocking", "gila",
    "luar biasa", "amazing", "incredible", "wow", "astaga",
    
    # Question words (trigger curiosity)
    "kenapa", "mengapa", "bagaimana", "why", "how", "apa", "what",
    "siapa", "who", "kapan", "when",
    
    # Emotional trigger words
    "penting", "important", "bahaya", "danger", "wajib", "must",
    "jangan", "don't", "never", "harus", "should",
    
    # Money/Success words (high engagement)
    "juta", "miliar", "million", "billion", "uang", "money",
    "kaya", "rich", "sukses", "success", "profit", "untung",
    "gratis", "free", "dapat", "earn",
    
    # Action/Result words
    "langsung", "immediately", "cepat", "fast", "mudah", "easy",
    "terbukti", "proven", "hasilnya", "result", "akhirnya", "finally",
    
    # Controversy/Debate words (high engagement)
    "salah", "wrong", "benar", "right", "controversial", "debat",
    "mitos", "myth", "fakta", "fact", "truth", "bohong", "lie"
]

# Face detection settings (optional)
try:
    import mediapipe
    ENABLE_FACE_DETECTION = True
    FACE_DETECTION_CONFIDENCE = 0.5
except ImportError:
    ENABLE_FACE_DETECTION = False
    FACE_DETECTION_CONFIDENCE = 0.5
    print("Note: mediapipe not installed - face detection disabled (optional feature)")

# UI Settings
WINDOW_TITLE = "Local Video Clipper - YouTube to Shorts"
WINDOW_WIDTH = 1000
WINDOW_HEIGHT = 700

# FFmpeg settings
FFMPEG_THREADS = 4  # Sesuaikan dengan CPU cores
FFMPEG_PRESET = "medium"  # ultrafast, superfast, veryfast, faster, fast, medium, slow, slower, veryslow

# yt-dlp settings - Download kualitas tertinggi 1080p
YT_FORMAT = "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best[height<=1080]/best"
