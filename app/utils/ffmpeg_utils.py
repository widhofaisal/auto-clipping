"""
Utility functions untuk FFmpeg operations
Semua operasi video processing menggunakan ffmpeg-python
"""
import subprocess
import json
from pathlib import Path
from typing import Dict, Tuple, Optional
import config


def check_ffmpeg_installed() -> bool:
    """
    Check apakah FFmpeg sudah terinstall di sistem
    """
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            text=True,
            check=True
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def get_video_info(video_path: str) -> Dict:
    """
    Get informasi video menggunakan ffprobe
    
    Returns:
        dict: Video metadata (duration, width, height, fps, etc)
    """
    import os
    
    # Validate file exists
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")
    
    try:
        cmd = [
            "ffprobe",
            "-v", "error",  # Changed from quiet to error for better debugging
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            video_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        
        if not result.stdout.strip():
            raise ValueError(f"FFprobe returned empty output for {video_path}")
        
        data = json.loads(result.stdout)
        
        if "streams" not in data or not data["streams"]:
            raise ValueError(f"No streams found in video file: {video_path}")
        
        # Extract video stream info
        video_stream = next(
            (s for s in data["streams"] if s["codec_type"] == "video"),
            None
        )
        
        if not video_stream:
            # Try to get any stream info for debugging
            stream_types = [s.get("codec_type", "unknown") for s in data["streams"]]
            raise ValueError(f"No video stream found. Available streams: {stream_types}. File: {video_path}")
        
        # Extract audio stream info
        audio_stream = next(
            (s for s in data["streams"] if s["codec_type"] == "audio"),
            None
        )
        
        info = {
            "duration": float(data.get("format", {}).get("duration", 0)),
            "width": int(video_stream.get("width", 1920)),
            "height": int(video_stream.get("height", 1080)),
            "fps": eval(video_stream.get("r_frame_rate", "30/1")) if video_stream.get("r_frame_rate") else 30.0,
            "video_codec": video_stream.get("codec_name", "unknown"),
            "audio_codec": audio_stream.get("codec_name", "unknown") if audio_stream else None,
            "bitrate": int(data.get("format", {}).get("bit_rate", 0)),
        }
        
        return info
        
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr if e.stderr else str(e)
        raise RuntimeError(f"FFprobe failed: {error_msg}")
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Failed to parse FFprobe output: {e}")
    except Exception as e:
        raise RuntimeError(f"Failed to get video info from {video_path}: {e}")


def extract_audio(video_path: str, output_path: str) -> str:
    """
    Extract audio dari video ke WAV format
    WAV digunakan untuk processing dengan librosa/whisper
    
    Args:
        video_path: Path ke video input
        output_path: Path output audio (akan ditambah .wav)
    
    Returns:
        str: Path ke file audio yang sudah di-extract
    """
    output_path = Path(output_path).with_suffix(".wav")
    
    cmd = [
        "ffmpeg",
        "-y",  # Overwrite output file
        "-i", video_path,
        "-vn",  # No video
        "-acodec", "pcm_s16le",  # PCM 16-bit untuk compatibility
        "-ar", "16000",  # Sample rate 16kHz (optimal untuk Whisper)
        "-ac", "1",  # Mono
        str(output_path)
    ]
    
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        return str(output_path)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Failed to extract audio: {e.stderr.decode()}")


def cut_video(
    input_path: str,
    output_path: str,
    start_time: float,
    end_time: float,
    copy_codec: bool = False
) -> str:
    """
    Potong video dari start_time ke end_time
    
    Args:
        input_path: Path video input
        output_path: Path video output
        start_time: Start time dalam seconds
        end_time: End time dalam seconds
        copy_codec: True = copy tanpa re-encode (cepat), False = re-encode
    
    Returns:
        str: Path ke video yang sudah dipotong
    """
    import os
    
    # Validate input file
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input video not found: {input_path}")
    
    input_size = os.path.getsize(input_path)
    if input_size == 0:
        raise ValueError(f"Input video is empty (0 bytes): {input_path}")
    
    print(f"Cutting video: {input_path} ({input_size/1024/1024:.2f} MB)")
    print(f"  Time range: {start_time:.2f}s - {end_time:.2f}s")
    
    duration = end_time - start_time
    
    if duration <= 0:
        raise ValueError(f"Invalid duration: {duration}s (start={start_time}, end={end_time})")
    
    if copy_codec:
        # Fast cut tanpa re-encode (tapi kurang presisi)
        cmd = [
            "ffmpeg",
            "-y",
            "-ss", str(start_time),
            "-i", input_path,
            "-t", str(duration),
            "-c", "copy",
            output_path
        ]
    else:
        # Accurate cut dengan re-encode
        cmd = [
            "ffmpeg",
            "-y",
            "-ss", str(start_time),
            "-i", input_path,
            "-t", str(duration),
            "-c:v", config.VIDEO_CODEC,
            "-c:a", config.AUDIO_CODEC,
            "-b:v", config.VIDEO_BITRATE,
            "-b:a", config.AUDIO_BITRATE,
            "-preset", config.FFMPEG_PRESET,
            "-threads", str(config.FFMPEG_THREADS),
            output_path
        ]
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        
        # Validate output file exists and has content
        if not Path(output_path).exists():
            raise RuntimeError(f"Output file was not created: {output_path}")
        
        file_size = Path(output_path).stat().st_size
        if file_size == 0:
            raise RuntimeError(f"Output file is empty (0 bytes): {output_path}")
        
        # Try to verify with ffprobe
        try:
            verify_cmd = ["ffprobe", "-v", "error", "-show_streams", output_path]
            verify_result = subprocess.run(verify_cmd, capture_output=True, text=True, timeout=5)
            if not verify_result.stdout.strip():
                raise RuntimeError(f"Output file has no valid streams: {output_path}")
        except subprocess.TimeoutExpired:
            print(f"Warning: FFprobe verification timed out for {output_path}")
        except Exception as e:
            print(f"Warning: Could not verify output file: {e}")
        
        print(f"✓ Video cut successful: {output_path} ({file_size/1024/1024:.2f} MB)")
        return output_path
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr if e.stderr else str(e)
        print(f"FFmpeg cut command failed: {' '.join(cmd)}")
        print(f"Error: {error_msg}")
        raise RuntimeError(f"Failed to cut video: {error_msg}")


def convert_to_vertical(
    input_path: str,
    output_path: str,
    crop_mode: str = "auto",
    face_position: Optional[Tuple[int, int]] = None
) -> str:
    """
    Convert video landscape ke portrait 9:16 dengan smart cropping atau letterbox
    
    Args:
        input_path: Path video input
        output_path: Path video output
        crop_mode: "auto" (detect face), "center", "face" (with face_position), or "letterbox" (no crop, add black bars)
        face_position: (x, y) posisi wajah jika crop_mode="face"
    
    Returns:
        str: Path ke video output
    """
    from app.services.face_detector import get_face_detector
    
    info = get_video_info(input_path)
    input_width = info["width"]
    input_height = info["height"]
    
    target_width, target_height = config.TARGET_RESOLUTION
    
    # Mode letterbox: tidak crop, scale + pad dengan hitam
    if crop_mode == "letterbox":
        print(f"📦 Letterbox mode: keeping full video, adding black bars")
        print(f"Input: {input_width}x{input_height}, Output: {target_width}x{target_height}")
        
        # Scale video agar fit dalam target resolution, maintain aspect ratio
        # Lalu pad dengan hitam
        vf = f"scale={target_width}:{target_height}:force_original_aspect_ratio=decrease,pad={target_width}:{target_height}:(ow-iw)/2:(oh-ih)/2:black"
        
        cmd = [
            "ffmpeg",
            "-y",
            "-i", input_path,
            "-vf", vf,
            "-c:v", config.VIDEO_CODEC,
            "-crf", "18",
            "-preset", "slow",
            "-profile:v", "high",
            "-level", "4.2",
            "-pix_fmt", "yuv420p",
            "-c:a", config.AUDIO_CODEC,
            "-b:a", "192k",
            "-ar", "48000",
            "-threads", str(config.FFMPEG_THREADS),
            output_path
        ]
        
        try:
            print(f"Running FFmpeg letterbox conversion...")
            subprocess.run(cmd, check=True, capture_output=True, text=True)
            print(f"✅ Letterbox conversion successful: {output_path}")
            return output_path
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr if e.stderr else str(e)
            print(f"FFmpeg letterbox failed: {error_msg}")
            raise RuntimeError(f"Failed to convert video: {error_msg}")
    
    # Mode crop (existing logic)
    # Hitung crop dimensions
    # Target aspect ratio = 9:16 = 0.5625
    target_ratio = target_width / target_height
    input_ratio = input_width / input_height
    
    if input_ratio > target_ratio:
        # Video lebih lebar, crop horizontal
        crop_height = input_height
        crop_width = int(crop_height * target_ratio)
        crop_y = 0
        
        if crop_mode == "auto":
            # Auto detect face and crop accordingly
            detector = get_face_detector()
            crop_x, crop_y = detector.get_optimal_crop_position(
                input_path, input_width, input_height, crop_width, crop_height
            )
        elif crop_mode == "face" and face_position:
            # Crop centered on provided face position
            crop_x = max(0, min(face_position[0] - crop_width // 2, input_width - crop_width))
        else:
            # Center crop horizontally
            crop_x = (input_width - crop_width) // 2
    else:
        # Video lebih tinggi, crop vertical
        crop_width = input_width
        crop_height = int(crop_width / target_ratio)
        crop_x = 0
        
        if crop_mode == "auto":
            # Auto detect face and crop accordingly
            detector = get_face_detector()
            crop_x, crop_y = detector.get_optimal_crop_position(
                input_path, input_width, input_height, crop_width, crop_height
            )
        elif crop_mode == "face" and face_position:
            crop_y = max(0, min(face_position[1] - crop_height // 2, input_height - crop_height))
        else:
            # Smart vertical crop: bias to upper-center (where faces usually are)
            # Instead of pure center, crop 40% from top (more space at bottom)
            crop_y = int((input_height - crop_height) * 0.4)
            crop_y = max(0, min(crop_y, input_height - crop_height))
    
    print(f"Crop settings: {crop_width}x{crop_height} at ({crop_x},{crop_y})")
    print(f"Input: {input_width}x{input_height}, Output: {target_width}x{target_height}")
    
    # FFmpeg filter: crop then scale with high quality
    vf = f"crop={crop_width}:{crop_height}:{crop_x}:{crop_y},scale={target_width}:{target_height}:flags=lanczos"
    
    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_path,
        "-vf", vf,
        "-c:v", config.VIDEO_CODEC,
        "-crf", "18",  # High quality
        "-preset", "slow",  # Better quality
        "-profile:v", "high",  # High profile for better quality
        "-level", "4.2",
        "-pix_fmt", "yuv420p",
        "-c:a", config.AUDIO_CODEC,
        "-b:a", "192k",  # Higher audio bitrate
        "-ar", "48000",  # Higher sample rate
        "-threads", str(config.FFMPEG_THREADS),
        output_path
    ]
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300)
        
        # Validate output
        if not Path(output_path).exists():
            raise RuntimeError(f"Output file not created: {output_path}")
        
        output_size = Path(output_path).stat().st_size
        if output_size == 0:
            raise RuntimeError(f"Output file is empty: {output_path}")
        
        print(f"✓ Vertical conversion successful: {output_size/1024/1024:.2f} MB")
        return output_path
    except subprocess.TimeoutExpired:
        raise RuntimeError("Vertical conversion timed out (5 minutes limit)")
    except subprocess.CalledProcessError as e:
        # Only show relevant error (last few lines)
        error_lines = e.stderr.split('\n') if e.stderr else []
        relevant_error = '\n'.join([line for line in error_lines if line.strip() and not line.startswith('  ')])[-500:]
        raise RuntimeError(f"Failed to convert to vertical: {relevant_error}")


def burn_subtitles(
    input_path: str,
    output_path: str,
    subtitle_path: str,
    font_size: int = 24,
    font_color: str = "white",
    outline_color: str = "black",
    position: str = "bottom"
) -> str:
    """
    Burn subtitle ke dalam video - PROFESSIONAL APPROACH
    
    Strategy: Use drawtext filter with subtitle parsing (most reliable on Windows)
    
    Args:
        input_path: Path video input
        output_path: Path video output
        subtitle_path: Path file .srt
        font_size: Ukuran font
        font_color: Warna font (white, yellow, etc)
        outline_color: Warna outline (black)
        position: "bottom", "center", "top"
    
    Returns:
        str: Path ke video output
    """
    import re
    
    # Validate subtitle file
    if not Path(subtitle_path).exists():
        raise FileNotFoundError(f"Subtitle file not found: {subtitle_path}")
    
    subtitle_size = Path(subtitle_path).stat().st_size
    print(f"Burning subtitles: {subtitle_path} ({subtitle_size} bytes)")
    
    # STRATEGY 1: Use hardcoded subtitles via drawtext (most compatible)
    # Parse SRT and create drawtext commands
    try:
        drawtext_filters = _create_drawtext_from_srt(
            subtitle_path, font_size, font_color, outline_color, position
        )
        
        if not drawtext_filters:
            print("Warning: No subtitle segments found in SRT file")
            import shutil
            shutil.copy2(input_path, output_path)
            return output_path
        
        print(f"Generated {len(drawtext_filters)} drawtext filters")
        
        # Build filter chain
        vf_filter = ','.join(drawtext_filters)
        
        cmd = [
            "ffmpeg",
            "-y",
            "-i", input_path,
            "-vf", vf_filter,
            "-c:v", config.VIDEO_CODEC,
            "-crf", "18",  # High quality (18-23 is good, lower = better quality)
            "-preset", "slow",  # Better quality encoding
            "-c:a", "copy",
            "-threads", str(config.FFMPEG_THREADS),
            output_path
        ]
        
        print(f"Executing subtitle burn with {len(drawtext_filters)} segments...")
        result = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300)
        
        # Validate output
        if not Path(output_path).exists() or Path(output_path).stat().st_size == 0:
            raise RuntimeError("Output file not created or empty")
        
        print(f"✓ Subtitles burned successfully via drawtext")
        return output_path
        
    except Exception as e:
        print(f"Drawtext strategy failed: {str(e)[:200]}")
    
    # FALLBACK: Copy without subtitles
    print("All subtitle burning strategies failed. Saving video without embedded subtitles...")
    import shutil
    shutil.copy2(input_path, output_path)
    print(f"✓ Video saved. Subtitles available as separate .srt file")
    return output_path


def _create_drawtext_from_srt(
    srt_path: str,
    font_size: int,
    font_color: str,
    outline_color: str,
    position: str
) -> list:
    """
    Parse SRT and create TikTok-style captions
    NO LINE WRAPPING - split segments if too long
    Optimized: Only 2 filters per segment (base + single highlight)
    """
    import re
    
    with open(srt_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    segments = []
    blocks = content.strip().split('\n\n')
    
    # Settings for 1080px vertical video
    FONT_SIZE = 44
    MAX_CHARS_PER_LINE = 25  # Increased to reduce excessive splitting
    BOTTOM_MARGIN = 380  # Raised from 250 to position subtitle higher
    MIN_DISPLAY_TIME = 0.5  # Minimum 0.5 seconds per segment
    WORD_FLASH_SPEED = 0.15  # Yellow flash duration per word (faster = more dynamic)
    
    for block in blocks:
        lines = block.strip().split('\n')
        if len(lines) < 3:
            continue
        
        timecode_line = lines[1] if len(lines) > 1 else ""
        if '-->' not in timecode_line:
            continue
        
        try:
            start_str, end_str = timecode_line.split('-->')
            start_time = _srt_time_to_seconds(start_str.strip())
            end_time = _srt_time_to_seconds(end_str.strip())
            total_duration = end_time - start_time
            
            # Get and clean text
            full_text = ' '.join(lines[2:]).strip()
            words = full_text.split()
            
            if not words:
                continue
            
            # Escape function
            def escape_text(text):
                return (text
                    .replace("'", "\u2019")
                    .replace(":", "\\:")
                    .replace("%", "\\%")
                )
            
            # Split into segments if text is too long
            text_segments = []
            current_segment = []
            current_length = 0
            
            for word in words:
                test_length = current_length + (1 if current_segment else 0) + len(word)
                
                if test_length > MAX_CHARS_PER_LINE and current_segment:
                    text_segments.append(current_segment)
                    current_segment = [word]
                    current_length = len(word)
                else:
                    current_segment.append(word)
                    current_length = test_length
            
            if current_segment:
                text_segments.append(current_segment)
            
            # Calculate timing per segment proportional to word count
            total_words = len(words)
            time_per_word = total_duration / total_words
            
            word_offset = 0
            
            # Create subtitle for each segment
            for seg_idx, seg_words in enumerate(text_segments):
                num_words_in_seg = len(seg_words)
                
                # Calculate segment timing based on word count
                seg_start = start_time + (word_offset * time_per_word)
                seg_duration = num_words_in_seg * time_per_word
                
                # Ensure minimum display time
                if seg_duration < MIN_DISPLAY_TIME:
                    seg_duration = MIN_DISPLAY_TIME
                
                seg_end = seg_start + seg_duration
                
                # Clamp to original segment bounds
                if seg_end > end_time:
                    seg_end = end_time
                
                seg_text = ' '.join(seg_words)
                escaped_seg = escape_text(seg_text)
                
                # Yellow text with black outline and background
                subtitle = (
                    f"drawtext=text='{escaped_seg}'"
                    f":fontfile=C\\\\:/Windows/Fonts/arialbd.ttf"
                    f":fontsize={FONT_SIZE}"
                    f":fontcolor=yellow"
                    f":borderw=3"
                    f":bordercolor=black"
                    f":x=(w-text_w)/2"
                    f":y=h-{BOTTOM_MARGIN}"
                    f":box=1"
                    f":boxcolor=black@0.7"
                    f":boxborderw=30"
                    f":enable='between(t,{seg_start},{seg_end})'"
                )
                segments.append(subtitle)
                
                word_offset += num_words_in_seg
            
        except Exception as e:
            print(f"Warning: Failed to parse subtitle: {e}")
            import traceback
            traceback.print_exc()
            continue
    
    return segments


def _srt_time_to_seconds(time_str: str) -> float:
    """Convert SRT timestamp (00:00:00,000) to seconds"""
    import re
    # Format: HH:MM:SS,mmm
    match = re.match(r'(\d+):(\d+):(\d+)[,\.](\d+)', time_str)
    if not match:
        return 0.0
    
    hours, minutes, seconds, milliseconds = match.groups()
    total_seconds = (
        int(hours) * 3600 +
        int(minutes) * 60 +
        int(seconds) +
        int(milliseconds) / 1000.0
    )
    return total_seconds


def _convert_srt_to_ass(
    srt_path: str,
    ass_path: str,
    font_size: int,
    font_color: str,
    outline_color: str,
    position: str
):
    """Convert SRT to ASS format for better FFmpeg compatibility"""
    from pathlib import Path
    
    # Read SRT
    with open(srt_path, 'r', encoding='utf-8') as f:
        srt_content = f.read()
    
    # Parse SRT and convert to ASS
    # Simple conversion - just change format
    with open(ass_path, 'w', encoding='utf-8') as f:
        # ASS header
        f.write("[Script Info]\n")
        f.write("ScriptType: v4.00+\n")
        f.write("PlayResX: 1080\n")
        f.write("PlayResY: 1920\n\n")
        
        # ASS styles
        f.write("[V4+ Styles]\n")
        f.write("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n")
        
        alignment = "2"  # Bottom center
        if position == "top":
            alignment = "8"
        elif position == "center":
            alignment = "5"
        
        f.write(f"Style: Default,Arial,{font_size},&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,{alignment},10,10,50,1\n\n")
        
        # ASS events
        f.write("[Events]\n")
        f.write("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
        
        # Parse SRT blocks
        blocks = srt_content.strip().split('\n\n')
        for block in blocks:
            lines = block.strip().split('\n')
            if len(lines) >= 3:
                # line 0: number
                # line 1: timecode
                # line 2+: text
                timecode = lines[1]
                text = '\\N'.join(lines[2:])  # Join multiple lines
                
                # Convert SRT time to ASS time (00:00:00,000 -> 0:00:00.00)
                if ' --> ' in timecode:
                    start, end = timecode.split(' --> ')
                    start_ass = start.replace(',', '.')[:-1]  # Remove last digit
                    end_ass = end.replace(',', '.')[:-1]
                    
                    f.write(f"Dialogue: 0,{start_ass},{end_ass},Default,,0,0,0,,{text}\n")


def burn_subtitles_old(
    input_path: str,
    output_path: str,
    subtitle_path: str,
    font_size: int = 24,
    font_color: str = "white",
    outline_color: str = "black",
    position: str = "bottom"
) -> str:
    """OLD METHOD - Keep for reference"""
    # Position mapping
    margin_vertical = {
        "bottom": 50,
        "center": "(h-text_h)/2",
        "top": 50
    }
    
    # FFmpeg subtitle filter on Windows needs very specific path format
    # Convert to absolute Windows path
    subtitle_path_abs = str(Path(subtitle_path).absolute())
    
    # Replace backslashes with double backslashes for FFmpeg
    # This is the CORRECT format for FFmpeg on Windows
    subtitle_path_escaped = subtitle_path_abs.replace('\\', '\\\\\\\\')
    # Also escape colons
    subtitle_path_escaped = subtitle_path_escaped.replace(':', '\\\\:')
    
    print(f"Subtitle path (original): {subtitle_path}")
    print(f"Subtitle path (escaped): {subtitle_path_escaped}")
    
    # Subtitle style
    subtitles_filter = (
        f"subtitles='{subtitle_path_escaped}'"
        f":force_style='FontSize={font_size},"
        f"PrimaryColour=&H{font_color_to_ass(font_color)},"
        f"OutlineColour=&H{font_color_to_ass(outline_color)},"
        f"Outline=2,"
        f"MarginV={margin_vertical.get(position, 50)}'"
    )
    
    cmd = [
        "ffmpeg",
        "-y",
        "-i", input_path,
        "-vf", subtitles_filter,
        "-c:v", config.VIDEO_CODEC,
        "-c:a", "copy",  # Copy audio tanpa re-encode
        "-preset", config.FFMPEG_PRESET,
        "-threads", str(config.FFMPEG_THREADS),
        output_path
    ]
    
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        print(f"✓ Subtitle burned successfully")
        return output_path
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr.decode() if e.stderr else str(e)
        print(f"WARNING: Failed to burn subtitles: {error_msg[:500]}")
        
        # Fallback: Copy input to output without subtitles
        print("Creating video without embedded subtitles...")
        try:
            import shutil
            shutil.copy2(input_path, output_path)
            print(f"✓ Video copied without subtitles (subtitle file available separately)")
            return output_path
        except Exception as copy_error:
            raise RuntimeError(f"Failed to burn subtitles and fallback copy also failed.\nSubtitle error: {error_msg[:200]}\nCopy error: {copy_error}")


def font_color_to_ass(color: str) -> str:
    """
    Convert color name ke ASS subtitle format
    ASS format: &HAABBGGRR (alpha, blue, green, red)
    """
    colors = {
        "white": "00FFFFFF",
        "black": "00000000",
        "red": "000000FF",
        "green": "0000FF00",
        "blue": "00FF0000",
        "yellow": "0000FFFF",
    }
    return colors.get(color.lower(), "00FFFFFF")


def concatenate_videos(video_paths: list, output_path: str) -> str:
    """
    Concatenate multiple videos menjadi satu
    Useful jika user ingin merge beberapa clips
    
    Args:
        video_paths: List of video paths
        output_path: Path output
    
    Returns:
        str: Path ke video output
    """
    # Create concat file list
    concat_file = config.TEMP_DIR / "concat_list.txt"
    with open(concat_file, "w") as f:
        for video_path in video_paths:
            f.write(f"file '{Path(video_path).absolute()}'\n")
    
    cmd = [
        "ffmpeg",
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_file),
        "-c", "copy",
        output_path
    ]
    
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        return output_path
    finally:
        # Cleanup concat file
        concat_file.unlink(missing_ok=True)
