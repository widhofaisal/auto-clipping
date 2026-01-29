"""
Highlight detector service
Auto-detect highlight moments dari video berdasarkan:
1. Audio energy (volume tinggi)
2. Silence detection (jeda natural)
3. Keyword detection (kata penting)
4. Face detection (optional)
"""
from typing import List, Dict, Tuple
from pathlib import Path
import config
from app.utils.audio_utils import (
    detect_silence_segments,
    detect_high_energy_segments,
    detect_speech_segments,
)


class HighlightDetector:
    """
    Service untuk mendeteksi highlight moments dalam video
    """
    
    def __init__(self):
        self.keywords = config.HIGHLIGHT_KEYWORDS
    
    def detect_highlights(
        self,
        audio_path: str,
        transcription: Dict,
        video_duration: float,
        mode: str = "auto",
        max_clips: int = None
    ) -> List[Dict]:
        """
        Detect highlight moments menggunakan berbagai metode
        OPTIMIZED: Only keep top N clips during detection (not after)
        
        Args:
            audio_path: Path ke audio file
            transcription: Transcription result dari Transcriber
            video_duration: Total durasi video dalam seconds
            mode: "auto", "audio", "keywords", "silence"
            max_clips: Maximum clips to detect (optimize by limiting early)
            
        Returns:
            list: List of highlight dictionaries dengan start, end, score, reason
        """
        highlights = []
        
        if mode in ["auto", "audio"]:
            # Audio-based detection
            audio_highlights = self._detect_audio_highlights(audio_path)
            highlights.extend(audio_highlights)
        
        if mode in ["auto", "keywords"]:
            # Keyword-based detection
            keyword_highlights = self._detect_keyword_highlights(transcription)
            highlights.extend(keyword_highlights)
        
        if mode in ["auto", "silence"]:
            # Silence-based segmentation
            silence_highlights = self._detect_silence_based_segments(
                audio_path,
                video_duration
            )
            highlights.extend(silence_highlights)
        
        # Merge overlapping highlights
        highlights = self._merge_highlights(highlights)
        
        # Score dan rank highlights
        highlights = self._score_highlights(highlights)
        
        # OPTIMIZATION: Keep only top N if max_clips specified
        if max_clips and len(highlights) > max_clips:
            print(f"Optimizing: Keeping top {max_clips} of {len(highlights)} highlights")
            highlights = highlights[:max_clips]
        
        return highlights
    
    def _detect_audio_highlights(self, audio_path: str) -> List[Dict]:
        """
        Detect highlights berdasarkan audio energy
        Focus on PEAK MOMENTS (sudden spikes) not just sustained high energy
        """
        print("Detecting audio-based highlights (peak moments)...")
        
        high_energy_segments = detect_high_energy_segments(
            audio_path,
            energy_threshold=config.VOLUME_THRESHOLD,
            window_size=config.VOLUME_WINDOW_SIZE,
        )
        
        highlights = []
        for start, end in high_energy_segments:
            duration = end - start
            
            # Prioritize shorter bursts (5-15s) = likely punchlines/reactions
            if 5 <= duration <= 15:
                score = 10.0  # Peak moment - HIGHEST viral potential
                reason = 'Peak energy moment (likely punchline/reaction)'
            elif duration <= 5:
                score = 8.0  # Short burst - high engagement
                reason = 'Quick energy spike'
            else:
                score = 6.0  # Sustained energy
                reason = 'High audio energy detected'
            
            highlights.append({
                'start': start,
                'end': end,
                'duration': duration,
                'type': 'audio_energy',
                'score': score,
                'reason': reason,
            })
        
        print(f"✓ Found {len(highlights)} audio-based highlights")
        return highlights
    
    def _detect_keyword_highlights(self, transcription: Dict) -> List[Dict]:
        """
        Detect highlights berdasarkan keyword dalam transcription
        FOKUS: Viral/FYP keywords (hooks, questions, emotional triggers)
        """
        print("Detecting keyword-based highlights...")
        
        highlights = []
        segments = transcription.get('segments', [])
        
        for segment in segments:
            text = segment['text'].lower()
            
            # Check if segment contains any highlight keywords
            matched_keywords = [kw for kw in self.keywords if kw.lower() in text]
            
            if matched_keywords:
                # Classify keyword type for better scoring
                hook_words = {'rahasia', 'secret', 'ternyata', 'shocking', 'gila', 'wow'}
                money_words = {'juta', 'miliar', 'million', 'uang', 'money', 'kaya', 'untung'}
                question_words = {'kenapa', 'mengapa', 'bagaimana', 'why', 'how', 'apa'}
                
                matched_set = set(kw.lower() for kw in matched_keywords)
                
                # Higher score for high-engagement keywords
                if matched_set & hook_words:
                    score = len(matched_keywords) * 5.0  # Hook words = HIGHEST priority (viral opener)
                    reason_prefix = "HOOK"
                elif matched_set & money_words:
                    score = len(matched_keywords) * 4.0  # Money topics = very high engagement
                    reason_prefix = "MONEY"
                elif matched_set & question_words:
                    score = len(matched_keywords) * 4.0  # Questions = curiosity trigger
                    reason_prefix = "QUESTION"
                else:
                    score = len(matched_keywords) * 3.0  # Other keywords still valuable
                    reason_prefix = "KEYWORD"
                
                highlights.append({
                    'start': segment['start'],
                    'end': segment['end'],
                    'duration': segment['end'] - segment['start'],
                    'type': 'keyword',
                    'score': score,
                    'reason': f"{reason_prefix}: {', '.join(matched_keywords[:3])}",  # Show max 3
                    'text': segment['text'],
                })
        
        print(f"✓ Found {len(highlights)} keyword-based highlights")
        return highlights
    
    def _detect_silence_based_segments(
        self,
        audio_path: str,
        video_duration: float
    ) -> List[Dict]:
        """
        Segment video berdasarkan silence (jeda natural)
        Ini untuk memotong di tempat yang natural
        """
        print("Detecting silence-based segments...")
        
        silence_segments = detect_silence_segments(
            audio_path,
            silence_threshold=config.SILENCE_THRESHOLD,
            min_silence_duration=config.MIN_SILENCE_DURATION,
        )
        
        # Create segments between silences
        highlights = []
        prev_end = 0
        
        for silence_start, silence_end in silence_segments:
            # Segment sebelum silence
            if silence_start - prev_end >= config.MIN_CLIP_DURATION:
                highlights.append({
                    'start': prev_end,
                    'end': silence_start,
                    'duration': silence_start - prev_end,
                    'type': 'silence_based',
                    'score': 5.0,  # Base score for natural segments
                    'reason': 'Natural speech segment',
                })
            
            prev_end = silence_end
        
        # Last segment
        if video_duration - prev_end >= config.MIN_CLIP_DURATION:
            highlights.append({
                'start': prev_end,
                'end': video_duration,
                'duration': video_duration - prev_end,
                'type': 'silence_based',
                'score': 5.0,  # Base score for natural segments
                'reason': 'Natural speech segment',
            })
        
        print(f"✓ Found {len(highlights)} silence-based segments")
        return highlights
    
    def _merge_highlights(self, highlights: List[Dict]) -> List[Dict]:
        """
        Merge overlapping highlights
        """
        if not highlights:
            return []
        
        # Sort by start time
        highlights = sorted(highlights, key=lambda x: x['start'])
        
        merged = []
        current = highlights[0].copy()
        
        for next_highlight in highlights[1:]:
            # Check if overlapping
            if next_highlight['start'] <= current['end']:
                # Merge
                current['end'] = max(current['end'], next_highlight['end'])
                current['score'] += next_highlight['score']
                current['reason'] += f"; {next_highlight['reason']}"
            else:
                # No overlap, add current and move to next
                current['duration'] = current['end'] - current['start']
                merged.append(current)
                current = next_highlight.copy()
        
        # Add last highlight
        current['duration'] = current['end'] - current['start']
        merged.append(current)
        
        return merged
    
    def _score_highlights(self, highlights: List[Dict]) -> List[Dict]:
        """
        Score highlights berdasarkan berbagai faktor
        ABSOLUTE SCORING: Each clip scored on its own merit (0-10 scale)
        Higher base scores = viral potential elements detected
        """
        
        for highlight in highlights:
            base_score = highlight.get('score', 0)
            
            # Duration bonus/penalty
            duration = highlight['duration']
            if config.MIN_CLIP_DURATION <= duration <= config.MAX_CLIP_DURATION:
                duration_multiplier = 1.2  # 20% bonus for optimal duration
            elif duration < config.MIN_CLIP_DURATION:
                duration_multiplier = 0.7  # 30% penalty for too short
            else:
                # Penalty for too long clips
                duration_multiplier = max(0.5, config.MAX_CLIP_DURATION / duration)
            
            # Calculate final score (cap at 10.0)
            final_score = min(10.0, base_score * duration_multiplier)
            
            # Round to 1 decimal
            highlight['score'] = round(final_score, 1)
        
        # Sort by score descending
        highlights = sorted(highlights, key=lambda x: x['score'], reverse=True)
        
        return highlights
    
    def split_into_clips(
        self,
        highlights: List[Dict],
        target_duration: float = None,
        max_clips: int = None,
        video_duration: float = None
    ) -> List[Dict]:
        """
        Split highlights menjadi clips dengan durasi target
        
        Args:
            highlights: List of highlights
            target_duration: Target durasi per clip (default: optimal duration)
            max_clips: Maximum number of clips to create
            video_duration: Total video duration untuk validasi (optional)
            
        Returns:
            list: List of clip dictionaries
        """
        target_duration = target_duration or config.OPTIMAL_CLIP_DURATION
        
        clips = []
        
        for highlight in highlights:
            duration = highlight['duration']
            start_time = highlight['start']
            end_time = highlight['end']
            
            # Skip clips beyond video duration
            if video_duration is not None:
                if start_time >= video_duration:
                    print(f"Warning: Skipping clip starting at {start_time:.2f}s (beyond video duration {video_duration:.2f}s)")
                    continue
                if end_time > video_duration:
                    print(f"Warning: Clipping end time from {end_time:.2f}s to {video_duration:.2f}s")
                    end_time = video_duration
                    duration = end_time - start_time
            
            # Jika highlight sudah pas durasi target
            if config.MIN_CLIP_DURATION <= duration <= config.MAX_CLIP_DURATION:
                clips.append({
                    'start': start_time,
                    'end': end_time,
                    'duration': duration,
                    'score': highlight['score'],
                    'reason': highlight['reason'],
                })
            
            # Jika highlight terlalu panjang, split menjadi beberapa clips
            elif duration > config.MAX_CLIP_DURATION:
                num_clips = int(duration / target_duration) + 1
                clip_duration = duration / num_clips
                
                for i in range(num_clips):
                    clip_start = start_time + i * clip_duration
                    clip_end = min(clip_start + clip_duration, end_time)
                    
                    # Skip if beyond video duration
                    if video_duration is not None and clip_start >= video_duration:
                        continue
                    if video_duration is not None and clip_end > video_duration:
                        clip_end = video_duration
                    
                    clips.append({
                        'start': clip_start,
                        'end': clip_end,
                        'duration': clip_end - clip_start,
                        'score': highlight['score'] / num_clips,
                        'reason': f"{highlight['reason']} (part {i+1}/{num_clips})",
                    })
            
            # Skip highlight yang terlalu pendek
            # (atau extend jika memungkinkan)
        
        # Limit jumlah clips
        if max_clips and len(clips) > max_clips:
            clips = sorted(clips, key=lambda x: x['score'], reverse=True)[:max_clips]
        
        # Sort by start time
        clips = sorted(clips, key=lambda x: x['start'])
        
        # Add clip numbers
        for i, clip in enumerate(clips):
            clip['clip_number'] = i + 1
        
        return clips
    
    def suggest_best_clips(
        self,
        highlights: List[Dict],
        num_clips: int = 5
    ) -> List[Dict]:
        """
        Suggest best clips berdasarkan score
        
        Args:
            highlights: List of highlights
            num_clips: Number of clips to suggest
            
        Returns:
            list: Top N clips sorted by score
        """
        # Get all clips
        clips = self.split_into_clips(highlights)
        
        # Sort by score
        clips = sorted(clips, key=lambda x: x['score'], reverse=True)
        
        # Return top N
        return clips[:num_clips]


# Example usage
if __name__ == "__main__":
    detector = HighlightDetector()
    
    # Mock data untuk testing
    mock_transcription = {
        'segments': [
            {'start': 10, 'end': 15, 'text': 'Jadi kesimpulannya adalah ini penting'},
            {'start': 30, 'end': 35, 'text': 'Ini adalah bagian yang biasa saja'},
            {'start': 50, 'end': 55, 'text': 'Ingat, ini sangat penting untuk diingat'},
        ]
    }
    
    # Test keyword detection
    keyword_highlights = detector._detect_keyword_highlights(mock_transcription)
    print(f"Found {len(keyword_highlights)} keyword highlights")
