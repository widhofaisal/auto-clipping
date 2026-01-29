"""
Subtitle generator service
Generate subtitle files (.srt) dari transcription
"""
from pathlib import Path
from typing import List, Dict
import config


class SubtitleGenerator:
    """
    Service untuk generate subtitle files
    """
    
    def __init__(self):
        pass
    
    def generate_srt(
        self,
        transcription: Dict,
        output_path: str,
        max_chars_per_line: int = 42,
        max_lines: int = 2
    ) -> str:
        """
        Generate SRT file dari transcription
        
        Args:
            transcription: Transcription result dari Transcriber
            output_path: Output path untuk SRT file
            max_chars_per_line: Maximum characters per line
            max_lines: Maximum lines per subtitle
            
        Returns:
            str: Path ke SRT file yang sudah dibuat
        """
        segments = transcription.get('segments', [])
        
        # Process segments untuk optimal subtitle display
        processed_segments = self._process_segments_for_display(
            segments,
            max_chars_per_line,
            max_lines
        )
        
        # Write SRT file
        with open(output_path, 'w', encoding='utf-8') as f:
            for i, segment in enumerate(processed_segments, 1):
                start_time = self._format_srt_time(segment['start'])
                end_time = self._format_srt_time(segment['end'])
                text = segment['text'].strip()
                
                f.write(f"{i}\n")
                f.write(f"{start_time} --> {end_time}\n")
                f.write(f"{text}\n\n")
        
        print(f"✓ Subtitle file created: {output_path}")
        return output_path
    
    def generate_vtt(
        self,
        transcription: Dict,
        output_path: str,
        max_chars_per_line: int = 42
    ) -> str:
        """
        Generate WebVTT file (untuk web players)
        
        Args:
            transcription: Transcription result
            output_path: Output path
            max_chars_per_line: Max chars per line
            
        Returns:
            str: Path ke VTT file
        """
        segments = transcription.get('segments', [])
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("WEBVTT\n\n")
            
            for i, segment in enumerate(segments, 1):
                start_time = self._format_vtt_time(segment['start'])
                end_time = self._format_vtt_time(segment['end'])
                text = segment['text'].strip()
                
                # Split long text
                if len(text) > max_chars_per_line:
                    text = self._split_text(text, max_chars_per_line)
                
                f.write(f"{i}\n")
                f.write(f"{start_time} --> {end_time}\n")
                f.write(f"{text}\n\n")
        
        print(f"✓ VTT file created: {output_path}")
        return output_path
    
    def generate_word_level_srt(
        self,
        transcription: Dict,
        output_path: str,
        words_per_subtitle: int = 3
    ) -> str:
        """
        Generate SRT dengan word-level timing (untuk subtitle yang lebih presisi)
        
        Args:
            transcription: Transcription dengan word timestamps
            output_path: Output path
            words_per_subtitle: Number of words per subtitle segment
            
        Returns:
            str: Path ke SRT file
        """
        # Collect all words dengan timestamps
        all_words = []
        for segment in transcription.get('segments', []):
            words = segment.get('words', [])
            if words:
                all_words.extend(words)
        
        if not all_words:
            # Fallback to regular SRT jika no word timestamps
            return self.generate_srt(transcription, output_path)
        
        # Group words into subtitle segments
        subtitle_segments = []
        for i in range(0, len(all_words), words_per_subtitle):
            word_group = all_words[i:i + words_per_subtitle]
            
            subtitle_segments.append({
                'start': word_group[0]['start'],
                'end': word_group[-1]['end'],
                'text': ' '.join([w['word'] for w in word_group])
            })
        
        # Write SRT
        with open(output_path, 'w', encoding='utf-8') as f:
            for i, segment in enumerate(subtitle_segments, 1):
                start_time = self._format_srt_time(segment['start'])
                end_time = self._format_srt_time(segment['end'])
                text = segment['text'].strip()
                
                f.write(f"{i}\n")
                f.write(f"{start_time} --> {end_time}\n")
                f.write(f"{text}\n\n")
        
        print(f"✓ Word-level subtitle created: {output_path}")
        return output_path
    
    def _process_segments_for_display(
        self,
        segments: List[Dict],
        max_chars_per_line: int,
        max_lines: int
    ) -> List[Dict]:
        """
        Process segments untuk optimal display
        Split long texts dan merge short ones
        """
        processed = []
        
        for segment in segments:
            text = segment['text'].strip()
            
            # Check if text is too long
            if len(text) > max_chars_per_line * max_lines:
                # Split into multiple segments
                split_segments = self._split_segment(
                    segment,
                    max_chars_per_line * max_lines
                )
                processed.extend(split_segments)
            else:
                # Format text untuk multiline jika perlu
                if len(text) > max_chars_per_line:
                    text = self._split_text(text, max_chars_per_line)
                
                processed.append({
                    'start': segment['start'],
                    'end': segment['end'],
                    'text': text
                })
        
        return processed
    
    def _split_segment(
        self,
        segment: Dict,
        max_chars: int
    ) -> List[Dict]:
        """
        Split segment yang terlalu panjang
        """
        text = segment['text'].strip()
        words = text.split()
        
        duration = segment['end'] - segment['start']
        chars_per_second = len(text) / duration if duration > 0 else 1
        
        segments = []
        current_text = []
        current_chars = 0
        
        for word in words:
            word_len = len(word) + 1  # +1 for space
            
            if current_chars + word_len > max_chars and current_text:
                # Create new segment
                segment_text = ' '.join(current_text)
                segment_duration = len(segment_text) / chars_per_second
                
                segments.append({
                    'start': segment['start'] + len(' '.join(segments)) / chars_per_second,
                    'end': segment['start'] + (len(' '.join(segments)) + len(segment_text)) / chars_per_second,
                    'text': segment_text
                })
                
                current_text = [word]
                current_chars = word_len
            else:
                current_text.append(word)
                current_chars += word_len
        
        # Add remaining text
        if current_text:
            segment_text = ' '.join(current_text)
            segments.append({
                'start': segment['start'] + (duration - len(segment_text) / chars_per_second),
                'end': segment['end'],
                'text': segment_text
            })
        
        return segments
    
    def _split_text(self, text: str, max_chars: int) -> str:
        """
        Split text menjadi multiple lines
        """
        words = text.split()
        lines = []
        current_line = []
        current_length = 0
        
        for word in words:
            word_len = len(word) + 1  # +1 for space
            
            if current_length + word_len > max_chars and current_line:
                lines.append(' '.join(current_line))
                current_line = [word]
                current_length = word_len
            else:
                current_line.append(word)
                current_length += word_len
        
        if current_line:
            lines.append(' '.join(current_line))
        
        return '\n'.join(lines)
    
    def _format_srt_time(self, seconds: float) -> str:
        """
        Format time untuk SRT (HH:MM:SS,mmm)
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
    
    def _format_vtt_time(self, seconds: float) -> str:
        """
        Format time untuk WebVTT (HH:MM:SS.mmm)
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"
    
    def export_text_only(self, transcription: Dict, output_path: str) -> str:
        """
        Export transcription sebagai plain text
        
        Args:
            transcription: Transcription result
            output_path: Output path
            
        Returns:
            str: Path ke text file
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(transcription.get('text', ''))
        
        print(f"✓ Text file created: {output_path}")
        return output_path
    
    def export_json(self, transcription: Dict, output_path: str) -> str:
        """
        Export transcription sebagai JSON (dengan timestamps)
        
        Args:
            transcription: Transcription result
            output_path: Output path
            
        Returns:
            str: Path ke JSON file
        """
        import json
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(transcription, f, ensure_ascii=False, indent=2)
        
        print(f"✓ JSON file created: {output_path}")
        return output_path


# Example usage
if __name__ == "__main__":
    generator = SubtitleGenerator()
    
    # Mock transcription
    mock_transcription = {
        'language': 'id',
        'segments': [
            {'start': 0.0, 'end': 3.5, 'text': 'Halo semuanya, ini adalah contoh subtitle'},
            {'start': 3.5, 'end': 7.0, 'text': 'Yang akan digunakan untuk testing'},
            {'start': 7.0, 'end': 10.5, 'text': 'Semoga berfungsi dengan baik'},
        ],
        'text': 'Halo semuanya, ini adalah contoh subtitle Yang akan digunakan untuk testing Semoga berfungsi dengan baik'
    }
    
    # Test generate SRT
    # generator.generate_srt(mock_transcription, "test_subtitle.srt")
