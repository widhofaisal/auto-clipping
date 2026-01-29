"""
Transcription service menggunakan faster-whisper
Model berjalan di CPU dengan optimization int8
"""
import os
import json
import hashlib
from pathlib import Path
from typing import List, Dict, Optional, Callable
from faster_whisper import WhisperModel
import config


class Transcriber:
    """
    Service untuk transcribe audio menggunakan faster-whisper
    """
    
    def __init__(
        self,
        model_size: str = None,
        device: str = None,
        compute_type: str = None,
        use_cache: bool = True
    ):
        """
        Initialize Whisper model
        
        Args:
            model_size: Model size (tiny, base, small, medium, large)
            device: cpu or cuda
            compute_type: int8, int16, float16, float32
            use_cache: Enable transcription caching to avoid re-transcribing
        """
        self.model_size = model_size or config.WHISPER_MODEL
        self.device = device or config.WHISPER_DEVICE
        self.compute_type = compute_type or config.WHISPER_COMPUTE_TYPE
        self.use_cache = use_cache
        
        self.model = None
        # LAZY LOADING: Don't load model here, load when needed
        # This prevents crash when importing in main Qt thread
        self.use_subprocess = True  # Force subprocess mode for Qt compatibility
    
    def _load_model(self):
        """
        Load Whisper model
        Model akan didownload otomatis saat pertama kali dijalankan
        """
        # Try different compute types if one fails
        compute_types_to_try = [self.compute_type, "default", "float32"]
        
        last_error = None
        for compute_type in compute_types_to_try:
            try:
                print(f"Loading Whisper model: {self.model_size} on {self.device}...")
                print(f"Compute type: {compute_type}")
                
                # Download directory untuk model
                download_root = str(config.MODELS_DIR)
                print(f"Model directory: {download_root}")
                
                # Ensure models directory exists
                config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
                
                # Import faster_whisper here to catch import errors
                from faster_whisper import WhisperModel
                
                self.model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=compute_type,
                    download_root=download_root,
                    cpu_threads=min(config.FFMPEG_THREADS, 4),  # Limit threads to avoid issues
                    num_workers=1  # Single worker to avoid threading issues
                )
                
                self.compute_type = compute_type  # Update to working type
                print(f"✓ Whisper model loaded successfully with compute_type={compute_type}")
                return
                
            except ImportError as e:
                import traceback
                print(f"ERROR: Failed to import faster-whisper: {e}")
                print(traceback.format_exc())
                raise RuntimeError(f"faster-whisper import failed. Try reinstalling: pip install --force-reinstall faster-whisper\n\nDetails: {e}")
            except Exception as e:
                last_error = e
                print(f"Failed with compute_type={compute_type}: {e}")
                if compute_type == compute_types_to_try[-1]:
                    # Last attempt failed
                    import traceback
                    print(f"ERROR loading model: {e}")
                    print(traceback.format_exc())
                    raise RuntimeError(f"Failed to load Whisper model with all compute types.\n\nLast error: {e}\n\nDetails: {traceback.format_exc()}")
                else:
                    print(f"Trying next compute type...")
                    continue
    
    def _get_cache_key(self, audio_path: str) -> str:
        """
        Generate cache key from audio file
        Uses file hash + model size for uniqueness
        """
        # Get file hash for content verification
        hasher = hashlib.md5()
        with open(audio_path, 'rb') as f:
            # Read first and last 64KB for fast hashing
            hasher.update(f.read(65536))
            f.seek(-min(65536, os.path.getsize(audio_path)), 2)
            hasher.update(f.read(65536))
        
        file_hash = hasher.hexdigest()
        return f"{file_hash}_{self.model_size}"
    
    def _load_from_cache(self, audio_path: str) -> Optional[Dict]:
        """
        Load transcription from cache if available
        """
        if not self.use_cache:
            return None
        
        try:
            cache_key = self._get_cache_key(audio_path)
            cache_file = config.CACHE_DIR / f"{cache_key}.json"
            
            if cache_file.exists():
                print(f"✓ Loading transcription from cache: {cache_file.name}")
                with open(cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Warning: Failed to load cache: {e}")
        
        return None
    
    def _save_to_cache(self, audio_path: str, transcription: Dict):
        """
        Save transcription to cache
        """
        if not self.use_cache:
            return
        
        try:
            cache_key = self._get_cache_key(audio_path)
            cache_file = config.CACHE_DIR / f"{cache_key}.json"
            
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(transcription, f, ensure_ascii=False, indent=2)
            
            print(f"✓ Transcription saved to cache: {cache_file.name}")
        except Exception as e:
            print(f"Warning: Failed to save cache: {e}")
    
    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        task: str = "transcribe",
        progress_callback: Optional[Callable] = None
    ) -> Dict:
        """
        Transcribe audio file
        
        Args:
            audio_path: Path ke audio file (WAV recommended)
            language: Language code (None = auto-detect, "id" = Indonesian, "en" = English)
            task: "transcribe" or "translate" (translate = translate to English)
            progress_callback: Callback function untuk progress (dict dengan progress 0-100, text, total_segments)
            
        Returns:
            dict: Transcription result dengan segments dan full text
        """
        # Check cache first
        cached = self._load_from_cache(audio_path)
        if cached:
            print("✓ Using cached transcription (skipping re-transcribe)")
            if progress_callback:
                progress_callback({
                    'progress': 100,
                    'text': 'Loaded from cache',
                    'total_segments': len(cached.get('segments', []))
                })
            return cached
        
        # Force use subprocess to avoid Qt threading conflicts
        if self.use_subprocess:
            print("Using subprocess mode for Qt compatibility...")
            from .transcriber_subprocess import transcribe_isolated
            try:
                result = transcribe_isolated(audio_path, self.model_size, language, progress_callback=progress_callback)
                
                # Save to cache
                self._save_to_cache(audio_path, result)
                
                if progress_callback:
                    progress_callback({'progress': 100, 'text': 'Complete', 'total_segments': len(result['segments'])})
                print(f"✓ Transcription complete: {len(result['segments'])} segments")
                return result
            except Exception as e:
                import traceback
                error_msg = f"Subprocess transcription failed: {e}"
                print(error_msg)
                print(traceback.format_exc())
                raise RuntimeError(f"{error_msg}\n\nDetails: {traceback.format_exc()}")
        
        # Direct mode (fallback)
        if not self.model:
            # Lazy load model on first use
            try:
                self._load_model()
            except Exception as e:
                print(f"WARNING: Failed to load model directly: {e}")
                print("Trying subprocess fallback...")
                
                # Fallback to subprocess isolation
                try:
                    from .transcriber_subprocess import transcribe_isolated
                    result = transcribe_isolated(audio_path, self.model_size, language)
                    if progress_callback:
                        progress_callback({'segment': len(result['segments']), 'text': 'Complete'})
                    return result
                except Exception as e2:
                    raise RuntimeError(f"All transcription methods failed.\nDirect: {e}\nSubprocess: {e2}")
        
        language = language or config.WHISPER_LANGUAGE
        
        try:
            print(f"Transcribing: {audio_path}")
            print(f"Language: {language if language else 'auto-detect'}")
            print(f"Task: {task}")
            
            # Check if file exists
            if not os.path.exists(audio_path):
                raise FileNotFoundError(f"Audio file not found: {audio_path}")
            
            # Transcribe dengan faster-whisper
            print("Starting transcription...")
            segments, info = self.model.transcribe(
                audio_path,
                language=language,
                task=task,
                vad_filter=True,  # Voice Activity Detection untuk skip silence
                vad_parameters=dict(
                    threshold=0.5,
                    min_speech_duration_ms=250,
                    min_silence_duration_ms=1000,
                ),
                beam_size=5,
                best_of=5,
                temperature=0.0,
            )
            
            print("Transcription segments received, processing...")
            
            # Collect segments
            segments_list = []
            full_text = []
            
            for i, segment in enumerate(segments):
                segment_dict = {
                    'id': i,
                    'start': segment.start,
                    'end': segment.end,
                    'text': segment.text.strip(),
                    'words': [],
                }
                
                # Extract word-level timestamps if available
                if hasattr(segment, 'words') and segment.words:
                    for word in segment.words:
                        segment_dict['words'].append({
                            'word': word.word,
                            'start': word.start,
                            'end': word.end,
                            'probability': word.probability,
                        })
                
                segments_list.append(segment_dict)
                full_text.append(segment.text.strip())
                
                # Progress callback
                if progress_callback:
                    try:
                        progress_callback({
                            'segment': i,
                            'text': segment.text,
                            'progress': (i + 1) * 10  # Approximate progress
                        })
                    except Exception as cb_error:
                        print(f"Warning: Progress callback error: {cb_error}")
            
            result = {
                'language': info.language,
                'language_probability': info.language_probability,
                'duration': info.duration,
                'segments': segments_list,
                'text': ' '.join(full_text),
            }
            
            print(f"✓ Transcription complete: {len(segments_list)} segments")
            print(f"✓ Detected language: {info.language} (probability: {info.language_probability:.2f})")
            
            return result
            
        except FileNotFoundError as e:
            print(f"ERROR: {e}")
            raise
        except Exception as e:
            import traceback
            error_msg = f"Transcription failed: {e}"
            print(error_msg)
            print(traceback.format_exc())
            raise RuntimeError(f"{error_msg}\n\nDetails: {traceback.format_exc()}")
    
    def transcribe_segment(
        self,
        audio_path: str,
        start_time: float,
        end_time: float,
        language: Optional[str] = None
    ) -> str:
        """
        Transcribe specific segment dari audio
        
        Args:
            audio_path: Path ke audio file
            start_time: Start time dalam seconds
            end_time: End time dalam seconds
            language: Language code
            
        Returns:
            str: Transcribed text untuk segment tersebut
        """
        # Extract segment menggunakan FFmpeg
        from app.utils.ffmpeg_utils import cut_video
        
        temp_audio = config.TEMP_DIR / f"temp_segment_{start_time}_{end_time}.wav"
        cut_video(audio_path, str(temp_audio), start_time, end_time, copy_codec=False)
        
        try:
            result = self.transcribe(str(temp_audio), language=language)
            return result['text']
        finally:
            # Cleanup temp file
            temp_audio.unlink(missing_ok=True)
    
    def get_word_timestamps(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> List[Dict]:
        """
        Get word-level timestamps
        Berguna untuk subtitle yang lebih presisi
        
        Args:
            audio_path: Path ke audio file
            language: Language code
            
        Returns:
            list: List of word dictionaries with timestamps
        """
        result = self.transcribe(audio_path, language=language)
        
        all_words = []
        for segment in result['segments']:
            all_words.extend(segment.get('words', []))
        
        return all_words
    
    def detect_language(self, audio_path: str) -> tuple:
        """
        Detect language dari audio tanpa full transcription
        
        Args:
            audio_path: Path ke audio file
            
        Returns:
            tuple: (language_code, probability)
        """
        # Transcribe only first 30 seconds for language detection
        from app.utils.ffmpeg_utils import cut_video
        
        temp_audio = config.TEMP_DIR / "temp_language_detect.wav"
        cut_video(audio_path, str(temp_audio), 0, 30, copy_codec=False)
        
        try:
            result = self.transcribe(str(temp_audio))
            return result['language'], result['language_probability']
        finally:
            temp_audio.unlink(missing_ok=True)
    
    def change_model(self, model_size: str):
        """
        Change model size
        
        Args:
            model_size: New model size (tiny, base, small, etc)
        """
        self.model_size = model_size
        self._load_model()


# Example usage
if __name__ == "__main__":
    # Test transcriber
    transcriber = Transcriber(model_size="base")
    
    # Test dengan audio file
    # result = transcriber.transcribe("test_audio.wav")
    # print(result['text'])
    # print(f"Language: {result['language']}")
