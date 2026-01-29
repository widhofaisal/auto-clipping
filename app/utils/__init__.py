"""
Utility module initializer
"""
from .ffmpeg_utils import (
    check_ffmpeg_installed,
    get_video_info,
    extract_audio,
    cut_video,
    convert_to_vertical,
    burn_subtitles,
    concatenate_videos,
)

from .audio_utils import (
    load_audio,
    detect_silence_segments,
    detect_high_energy_segments,
    get_audio_peaks,
    calculate_audio_features,
    smooth_audio_energy,
    detect_speech_segments,
)

__all__ = [
    # FFmpeg utils
    "check_ffmpeg_installed",
    "get_video_info",
    "extract_audio",
    "cut_video",
    "convert_to_vertical",
    "burn_subtitles",
    "concatenate_videos",
    # Audio utils
    "load_audio",
    "detect_silence_segments",
    "detect_high_energy_segments",
    "get_audio_peaks",
    "calculate_audio_features",
    "smooth_audio_energy",
    "detect_speech_segments",
]
