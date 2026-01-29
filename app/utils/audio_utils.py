"""
Utility functions untuk audio analysis
Menggunakan librosa untuk analisis audio
"""
import numpy as np
import librosa
from typing import List, Tuple
import config


def load_audio(audio_path: str, sr: int = 16000) -> Tuple[np.ndarray, int]:
    """
    Load audio file menggunakan librosa
    
    Args:
        audio_path: Path ke audio file
        sr: Sample rate (16000 Hz optimal untuk speech)
    
    Returns:
        tuple: (audio_data, sample_rate)
    """
    try:
        audio, sample_rate = librosa.load(audio_path, sr=sr, mono=True)
        return audio, sample_rate
    except Exception as e:
        raise RuntimeError(f"Failed to load audio: {e}")


def detect_silence_segments(
    audio_path: str,
    silence_threshold: float = -40,
    min_silence_duration: float = 1.0
) -> List[Tuple[float, float]]:
    """
    Deteksi segment silence dalam audio
    Berguna untuk menemukan jeda natural untuk memotong
    
    Args:
        audio_path: Path ke audio file
        silence_threshold: Threshold dalam dB (default -40 dB)
        min_silence_duration: Durasi minimum silence dalam seconds
    
    Returns:
        List of (start_time, end_time) untuk setiap silence segment
    """
    audio, sr = load_audio(audio_path)
    
    # Convert audio to dB
    # Tambah small epsilon untuk avoid log(0)
    audio_db = librosa.amplitude_to_db(np.abs(audio) + 1e-10, ref=np.max)
    
    # Detect silence frames
    is_silence = audio_db < silence_threshold
    
    # Convert frames to time
    frame_length = len(audio)
    duration = frame_length / sr
    
    # Find continuous silence segments
    silence_segments = []
    in_silence = False
    silence_start = 0
    
    hop_length = 512  # Default hop length
    times = librosa.frames_to_time(np.arange(len(is_silence)), sr=sr, hop_length=hop_length)
    
    for i, (is_silent_frame, time) in enumerate(zip(is_silence, times)):
        if is_silent_frame and not in_silence:
            # Start of silence
            silence_start = time
            in_silence = True
        elif not is_silent_frame and in_silence:
            # End of silence
            silence_duration = time - silence_start
            if silence_duration >= min_silence_duration:
                silence_segments.append((silence_start, time))
            in_silence = False
    
    # Handle case where audio ends with silence
    if in_silence:
        silence_duration = duration - silence_start
        if silence_duration >= min_silence_duration:
            silence_segments.append((silence_start, duration))
    
    return silence_segments


def detect_high_energy_segments(
    audio_path: str,
    energy_threshold: float = 0.6,
    window_size: float = 2.0,
    hop_size: float = 1.0
) -> List[Tuple[float, float]]:
    """
    Deteksi segment dengan energy tinggi (volume keras)
    Bagian dengan energy tinggi biasanya adalah highlight
    
    Args:
        audio_path: Path ke audio file
        energy_threshold: Threshold energy 0-1 (relative to max)
        window_size: Window size dalam seconds
        hop_size: Hop size dalam seconds
    
    Returns:
        List of (start_time, end_time) untuk high energy segments
    """
    audio, sr = load_audio(audio_path)
    
    # Calculate RMS energy
    frame_length = int(window_size * sr)
    hop_length = int(hop_size * sr)
    
    rms = librosa.feature.rms(y=audio, frame_length=frame_length, hop_length=hop_length)[0]
    
    # Normalize RMS to 0-1
    rms_normalized = rms / (np.max(rms) + 1e-10)
    
    # Detect high energy frames
    is_high_energy = rms_normalized > energy_threshold
    
    # Convert to time segments
    times = librosa.frames_to_time(np.arange(len(rms_normalized)), sr=sr, hop_length=hop_length)
    
    high_energy_segments = []
    in_high_energy = False
    segment_start = 0
    
    for i, (is_high, time) in enumerate(zip(is_high_energy, times)):
        if is_high and not in_high_energy:
            segment_start = time
            in_high_energy = True
        elif not is_high and in_high_energy:
            high_energy_segments.append((segment_start, time))
            in_high_energy = False
    
    # Handle case where audio ends with high energy
    if in_high_energy:
        high_energy_segments.append((segment_start, times[-1]))
    
    return high_energy_segments


def get_audio_peaks(
    audio_path: str,
    num_peaks: int = 10,
    min_distance: float = 5.0
) -> List[float]:
    """
    Detect audio peaks (lokasi dengan amplitude tertinggi)
    Useful untuk menemukan moment penting
    
    Args:
        audio_path: Path ke audio file
        num_peaks: Jumlah peaks yang ingin dideteksi
        min_distance: Jarak minimum antar peaks dalam seconds
    
    Returns:
        List of timestamps (in seconds) untuk setiap peak
    """
    audio, sr = load_audio(audio_path)
    
    # Calculate envelope (amplitude over time)
    hop_length = 512
    frame_length = 2048
    rms = librosa.feature.rms(y=audio, frame_length=frame_length, hop_length=hop_length)[0]
    
    # Find peaks in RMS
    from scipy.signal import find_peaks
    
    min_distance_frames = int(min_distance * sr / hop_length)
    peaks, properties = find_peaks(rms, distance=min_distance_frames)
    
    # Sort by peak height and get top N
    peak_heights = rms[peaks]
    top_peak_indices = np.argsort(peak_heights)[-num_peaks:]
    top_peaks = peaks[top_peak_indices]
    
    # Convert to time
    peak_times = librosa.frames_to_time(top_peaks, sr=sr, hop_length=hop_length)
    
    # Sort by time
    peak_times = sorted(peak_times)
    
    return peak_times.tolist()


def calculate_audio_features(audio_path: str) -> dict:
    """
    Calculate berbagai audio features untuk analysis
    
    Returns:
        dict: Audio features (tempo, energy, spectral_centroid, etc)
    """
    audio, sr = load_audio(audio_path)
    
    # Tempo (BPM)
    tempo, _ = librosa.beat.beat_track(y=audio, sr=sr)
    
    # RMS Energy
    rms = librosa.feature.rms(y=audio)[0]
    avg_energy = np.mean(rms)
    
    # Spectral centroid (brightness)
    spectral_centroids = librosa.feature.spectral_centroid(y=audio, sr=sr)[0]
    avg_spectral_centroid = np.mean(spectral_centroids)
    
    # Zero crossing rate (roughness)
    zcr = librosa.feature.zero_crossing_rate(audio)[0]
    avg_zcr = np.mean(zcr)
    
    return {
        "tempo": float(tempo),
        "avg_energy": float(avg_energy),
        "avg_spectral_centroid": float(avg_spectral_centroid),
        "avg_zero_crossing_rate": float(avg_zcr),
        "duration": len(audio) / sr,
    }


def smooth_audio_energy(
    audio_path: str,
    window_size: float = 0.5
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Get smoothed audio energy over time
    Berguna untuk visualization dan analysis
    
    Args:
        audio_path: Path ke audio file
        window_size: Window size untuk smoothing (seconds)
    
    Returns:
        tuple: (times, energy_values)
    """
    audio, sr = load_audio(audio_path)
    
    hop_length = 512
    frame_length = int(window_size * sr)
    
    # Calculate RMS
    rms = librosa.feature.rms(y=audio, frame_length=frame_length, hop_length=hop_length)[0]
    
    # Convert to time
    times = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop_length)
    
    return times, rms


def detect_speech_segments(
    audio_path: str,
    energy_threshold: float = 0.02,
    min_speech_duration: float = 0.5
) -> List[Tuple[float, float]]:
    """
    Deteksi segment yang ada speech (bicara)
    Menggunakan energy-based detection (simple tapi efektif)
    
    Args:
        audio_path: Path ke audio file
        energy_threshold: Threshold energy untuk detect speech
        min_speech_duration: Durasi minimum speech segment
    
    Returns:
        List of (start_time, end_time) untuk speech segments
    """
    audio, sr = load_audio(audio_path)
    
    # Calculate short-term energy
    frame_length = 2048
    hop_length = 512
    
    rms = librosa.feature.rms(y=audio, frame_length=frame_length, hop_length=hop_length)[0]
    
    # Detect speech frames (energy above threshold)
    is_speech = rms > energy_threshold
    
    # Convert to time segments
    times = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop_length)
    
    speech_segments = []
    in_speech = False
    segment_start = 0
    
    for i, (is_speech_frame, time) in enumerate(zip(is_speech, times)):
        if is_speech_frame and not in_speech:
            segment_start = time
            in_speech = True
        elif not is_speech_frame and in_speech:
            duration = time - segment_start
            if duration >= min_speech_duration:
                speech_segments.append((segment_start, time))
            in_speech = False
    
    # Handle case where audio ends with speech
    if in_speech:
        duration = times[-1] - segment_start
        if duration >= min_speech_duration:
            speech_segments.append((segment_start, times[-1]))
    
    return speech_segments
