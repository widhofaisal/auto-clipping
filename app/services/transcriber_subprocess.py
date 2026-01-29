"""
Alternative transcriber using subprocess for isolation
Prevents Qt threading conflicts
"""
import subprocess
import json
import sys
import threading
import queue
from pathlib import Path

def transcribe_isolated(audio_path, model_size="tiny", language=None, progress_callback=None):
    """
    Run transcription in separate process to avoid Qt conflicts
    Now supports progress reporting with percentage
    """
    script = f"""
import sys
import json
from faster_whisper import WhisperModel

audio_path = r"{audio_path}"
model_size = "{model_size}"
language = {repr(language)}

try:
    print("Loading model...", file=sys.stderr)
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    
    print("Transcribing...", file=sys.stderr)
    segments, info = model.transcribe(audio_path, language=language)
    
    result = {{
        'language': info.language,
        'language_probability': info.language_probability,
        'duration': info.duration,
        'segments': [],
        'text': ''
    }}
    
    # First, collect all segments to know total count
    all_segments = list(segments)
    total_segments = len(all_segments)
    
    print(f"TOTAL_SEGMENTS: {{total_segments}}", file=sys.stderr)
    
    texts = []
    for i, seg in enumerate(all_segments):
        result['segments'].append({{
            'id': i,
            'start': seg.start,
            'end': seg.end,
            'text': seg.text.strip()
        }})
        texts.append(seg.text.strip())
        
        # Report progress
        progress = (i + 1) / total_segments * 100
        print(f"PROGRESS: {{progress:.1f}}|{{i+1}}|{{seg.text.strip()[:40]}}", file=sys.stderr)
    
    result['text'] = ' '.join(texts)
    
    print(json.dumps(result))
    
except Exception as e:
    import traceback
    error = {{
        'error': str(e),
        'traceback': traceback.format_exc()
    }}
    print(json.dumps(error), file=sys.stderr)
    sys.exit(1)
"""
    
    # Run in subprocess with real-time output monitoring
    process = subprocess.Popen(
        [sys.executable, "-c", script],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1
    )
    
    # Monitor stderr for progress updates
    total_segments = 0
    stderr_lines = []
    
    def read_stderr():
        nonlocal total_segments
        for line in process.stderr:
            line = line.strip()
            stderr_lines.append(line)
            
            if line.startswith("TOTAL_SEGMENTS:"):
                total_segments = int(line.split(":")[1].strip())
            elif line.startswith("PROGRESS:"):
                try:
                    parts = line.split(":")[1].strip().split("|")
                    progress = float(parts[0])
                    segment_num = int(parts[1])
                    text_preview = parts[2] if len(parts) > 2 else ""
                    
                    if progress_callback:
                        progress_callback({
                            'progress': progress,
                            'text': text_preview,
                            'total_segments': total_segments
                        })
                except:
                    pass
    
    # Start stderr monitoring thread
    stderr_thread = threading.Thread(target=read_stderr, daemon=True)
    stderr_thread.start()
    
    # Wait for process to complete
    stdout, _ = process.communicate()
    stderr_thread.join(timeout=1)
    
    if process.returncode != 0:
        raise RuntimeError(f"Transcription failed:\n{''.join(stderr_lines)}")
    
    # Parse result from last line of stdout
    result_line = stdout.strip().split('\n')[-1]
    return json.loads(result_line)


if __name__ == "__main__":
    # Test
    import config
    audio = config.TEMP_DIR / "test_audio.wav"
    if audio.exists():
        result = transcribe_isolated(str(audio))
        print(result)
