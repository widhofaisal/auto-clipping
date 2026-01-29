"""
Video cutter service
Memotong video menjadi multiple clips dan convert ke format shorts
"""
import os
from pathlib import Path
from typing import List, Dict, Optional, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
import config
from app.utils.ffmpeg_utils import (
    cut_video,
    convert_to_vertical,
    burn_subtitles,
    get_video_info,
)


class VideoCutter:
    """
    Service untuk memotong dan memproses video clips
    """
    
    def __init__(self, output_dir: Path = None):
        self.output_dir = output_dir or config.OUTPUTS_DIR
        self.output_dir.mkdir(exist_ok=True)
    
    def create_clips(
        self,
        video_path: str,
        clips: List[Dict],
        project_name: str,
        convert_vertical: bool = True,
        add_subtitles: bool = True,
        subtitle_data: Optional[Dict] = None,
        edited_subtitle_paths: Optional[Dict] = None,
        progress_callback: Optional[Callable] = None,
        parallel: bool = False,
        crop_mode: str = "letterbox"
    ) -> List[str]:
        """
        Create multiple clips dari video
        
        Args:
            video_path: Path ke video input
            clips: List of clip dictionaries dengan 'start' dan 'end'
            project_name: Nama project untuk output folder
            convert_vertical: Convert ke format 9:16
            add_subtitles: Burn subtitles ke video
            subtitle_data: Subtitle data untuk each clip (auto-generated)
            edited_subtitle_paths: Dict {clip_index: subtitle_path} for pre-edited subtitles
            progress_callback: Callback(clip_number, total_clips, status)
            parallel: Process clips in parallel (faster tapi CPU intensive)
            crop_mode: "auto" (face detection), "center" (center crop), or "letterbox" (no crop, add black bars)
            
        Returns:
            list: Paths ke semua clips yang sudah dibuat
        """
        # Sanitize project name (remove invalid chars, max length)
        import re
        project_name_clean = re.sub(r'[<>:"/\\|?*]', '_', project_name)
        project_name_clean = project_name_clean[:50]  # Limit length
        
        # Remove file extension if present
        if project_name_clean.endswith(('.mp4', '.avi', '.mkv', '.mov')):
            project_name_clean = project_name_clean.rsplit('.', 1)[0]
        
        # Create output directory for this project
        project_dir = self.output_dir / project_name_clean
        project_dir.mkdir(exist_ok=True, parents=True)
        
        print(f"Output directory: {project_dir}")
        
        # CRITICAL: Validate video duration first
        from app.utils.ffmpeg_utils import get_video_info
        try:
            video_info = get_video_info(video_path)
            video_duration = video_info['duration']
            print(f"Video duration: {video_duration:.2f}s ({video_duration/60:.2f} minutes)")
        except Exception as e:
            raise RuntimeError(f"Failed to get video info before cutting: {e}")
        
        # Validate all clips are within video duration
        invalid_clips = []
        for clip in clips:
            start = clip['start']
            end = clip['end']
            if start >= video_duration or end > video_duration:
                invalid_clips.append({
                    'clip': clip.get('clip_number', 0),
                    'start': start,
                    'end': end,
                    'duration': video_duration
                })
        
        if invalid_clips:
            error_msg = f"Found {len(invalid_clips)} clips with timestamps beyond video duration ({video_duration:.2f}s):\n"
            for ic in invalid_clips[:5]:  # Show first 5
                error_msg += f"  - Clip {ic['clip']}: {ic['start']:.2f}s - {ic['end']:.2f}s\n"
            error_msg += f"\nVideo is only {video_duration:.2f}s ({video_duration/60:.2f} minutes) long!"
            raise ValueError(error_msg)
        
        clip_paths = []
        
        if parallel:
            # Process clips in parallel
            clip_paths = self._create_clips_parallel(
                video_path,
                clips,
                project_dir,
                convert_vertical,
                add_subtitles,
                subtitle_data,
                progress_callback
            )
        else:
            # Process clips sequentially
            total_clips = len(clips)
            
            for i, clip in enumerate(clips):
                clip_number = clip.get('clip_number', 0)
                
                if progress_callback:
                    progress_callback(clip_number, total_clips, 'processing')
                
                # Check if user edited subtitle for this clip
                edited_subtitle = edited_subtitle_paths.get(i) if edited_subtitle_paths else None
                
                clip_path = self._create_single_clip(
                    video_path,
                    clip,
                    project_dir,
                    convert_vertical,
                    add_subtitles,
                    subtitle_data,
                    edited_subtitle,
                    crop_mode
                )
                
                clip_paths.append(clip_path)
                
                if progress_callback:
                    progress_callback(clip_number, total_clips, 'completed')
        
        return clip_paths
    
    def _create_single_clip(
        self,
        video_path: str,
        clip: Dict,
        output_dir: Path,
        convert_vertical: bool,
        add_subtitles: bool,
        subtitle_data: Optional[Dict],
        edited_subtitle_path: Optional[str] = None,
        crop_mode: str = "letterbox"
    ) -> str:
        """
        Create single clip dari video
        
        Args:
            edited_subtitle_path: Path to pre-edited subtitle file (if user edited it)
            crop_mode: "auto" (face detection), "center" (center crop), or "letterbox" (no crop, add black bars)
        """
        clip_number = clip.get('clip_number', 0)
        start_time = clip['start']
        end_time = clip['end']
        
        # Output filename
        clip_filename = f"clip_{clip_number:03d}.mp4"
        
        # Debug: Check input video
        import os
        print(f"\n{'='*60}")
        print(f"Creating clip {clip_number}:")
        print(f"  Input video: {video_path}")
        print(f"  Input size: {os.path.getsize(video_path)/1024/1024:.2f} MB")
        print(f"  Time: {start_time:.2f}s - {end_time:.2f}s")
        print(f"  Output dir: {output_dir}")
        print(f"{'='*60}\n")
        
        # Step 1: Cut video
        temp_cut = output_dir / f"temp_cut_{clip_number}.mp4"
        print(f"Cutting clip {clip_number}: {start_time:.2f}s - {end_time:.2f}s")
        
        try:
            cut_video(video_path, str(temp_cut), start_time, end_time)
        except Exception as e:
            print(f"ERROR cutting video: {e}")
            raise
        
        # Validate temp_cut file before proceeding
        if not temp_cut.exists():
            raise RuntimeError(f"Cut video file not created: {temp_cut}")
        
        temp_cut_size = temp_cut.stat().st_size
        if temp_cut_size == 0:
            raise RuntimeError(f"Cut video file is empty: {temp_cut}")
        
        print(f"✓ Cut successful: {temp_cut} ({temp_cut_size/1024/1024:.2f} MB)")
        
        # Step 2: Convert to vertical (if needed)
        if convert_vertical:
            temp_vertical = output_dir / f"temp_vertical_{clip_number}.mp4"
            
            print(f"Converting clip {clip_number} to vertical format (crop mode: {crop_mode})")
            
            try:
                convert_to_vertical(str(temp_cut), str(temp_vertical), crop_mode=crop_mode)
            except Exception as e:
                print(f"ERROR converting to vertical: {e}")
                # Clean up temp file
                if temp_cut.exists():
                    temp_cut.unlink()
                raise
            
            temp_cut.unlink()  # Delete temp file
            current_file = temp_vertical
        else:
            current_file = temp_cut
        
        # Step 3: Burn subtitles (if needed)
        if add_subtitles:
            subtitle_file = None
            
            # Use edited subtitle if available
            if edited_subtitle_path and Path(edited_subtitle_path).exists():
                print(f"Using pre-edited subtitle: {edited_subtitle_path}")
                subtitle_file = Path(edited_subtitle_path)
                
                # Copy to output directory for reference
                import shutil
                output_subtitle = output_dir / f"subtitle_{clip_number:03d}.srt"
                shutil.copy2(edited_subtitle_path, output_subtitle)
                subtitle_file = output_subtitle
            
            # Otherwise generate from transcription
            elif subtitle_data:
                print(f"Creating subtitle for clip {clip_number}...")
                subtitle_file = self._create_clip_subtitle(
                    subtitle_data,
                    clip,
                    output_dir,
                    clip_number
                )
            
            if subtitle_file and subtitle_file.exists():
                final_output = output_dir / clip_filename
                print(f"Burning subtitles to clip {clip_number}")
                print(f"Subtitle file: {subtitle_file} (size: {subtitle_file.stat().st_size} bytes)")
                
                try:
                    burn_subtitles(
                        str(current_file),
                        str(final_output),
                        str(subtitle_file),
                        font_size=32,
                        position="bottom"
                    )
                    current_file.unlink()  # Delete temp file
                    # Keep subtitle file for reference
                    print(f"✓ Subtitles burned and .srt saved: {subtitle_file}")
                except Exception as e:
                    print(f"WARNING: Failed to burn subtitle: {e}")
                    # Fallback: just rename video without subtitle
                    current_file.rename(final_output)
                    print(f"Video saved without embedded subtitle, .srt available: {subtitle_file}")
            else:
                print(f"No subtitle segments found for clip {clip_number}")
                # No subtitle, rename current file as final
                final_output = output_dir / clip_filename
                current_file.rename(final_output)
        else:
            if not add_subtitles:
                print(f"Subtitles disabled for clip {clip_number}")
            elif not subtitle_data:
                print(f"No subtitle data provided for clip {clip_number}")
            # No subtitle processing, rename as final
            final_output = output_dir / clip_filename
            current_file.rename(final_output)
        
        print(f"✓ Clip {clip_number} created: {final_output}")
        return str(final_output)
    
    def _create_clips_parallel(
        self,
        video_path: str,
        clips: List[Dict],
        output_dir: Path,
        convert_vertical: bool,
        add_subtitles: bool,
        subtitle_data: Optional[Dict],
        progress_callback: Optional[Callable]
    ) -> List[str]:
        """
        Create clips in parallel menggunakan ThreadPoolExecutor
        """
        clip_paths = []
        total_clips = len(clips)
        
        # Limit max workers berdasarkan CPU threads
        max_workers = min(config.FFMPEG_THREADS, len(clips))
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks
            future_to_clip = {}
            for clip in clips:
                future = executor.submit(
                    self._create_single_clip,
                    video_path,
                    clip,
                    output_dir,
                    convert_vertical,
                    add_subtitles,
                    subtitle_data
                )
                future_to_clip[future] = clip
            
            # Collect results as they complete
            for future in as_completed(future_to_clip):
                clip = future_to_clip[future]
                clip_number = clip.get('clip_number', 0)
                
                try:
                    clip_path = future.result()
                    clip_paths.append(clip_path)
                    
                    if progress_callback:
                        progress_callback(clip_number, total_clips, 'completed')
                        
                except Exception as e:
                    print(f"✗ Error creating clip {clip_number}: {e}")
                    if progress_callback:
                        progress_callback(clip_number, total_clips, 'error')
        
        # Sort by clip number
        clip_paths = sorted(clip_paths)
        
        return clip_paths
    
    def _create_clip_subtitle(
        self,
        subtitle_data: Dict,
        clip: Dict,
        output_dir: Path,
        clip_number: int
    ) -> Optional[Path]:
        """
        Create subtitle file untuk specific clip
        
        Args:
            subtitle_data: Full subtitle data dengan segments
            clip: Clip dictionary dengan start/end time
            output_dir: Output directory
            clip_number: Clip number
            
        Returns:
            Path ke subtitle file atau None
        """
        clip_start = clip['start']
        clip_end = clip['end']
        
        # Filter segments yang ada di dalam clip time range
        segments = subtitle_data.get('segments', [])
        clip_segments = []
        
        for segment in segments:
            seg_start = segment['start']
            seg_end = segment['end']
            
            # Check if segment overlaps with clip
            if seg_start < clip_end and seg_end > clip_start:
                # Adjust segment time relative to clip start
                adjusted_segment = {
                    'start': max(0, seg_start - clip_start),
                    'end': min(clip_end - clip_start, seg_end - clip_start),
                    'text': segment['text'],
                }
                clip_segments.append(adjusted_segment)
        
        if not clip_segments:
            return None
        
        # Create SRT file
        subtitle_file = output_dir / f"subtitle_{clip_number:03d}.srt"
        self._write_srt_file(subtitle_file, clip_segments)
        
        return subtitle_file
    
    def _write_srt_file(self, filepath: Path, segments: List[Dict]):
        """
        Write segments ke SRT file format
        """
        with open(filepath, 'w', encoding='utf-8') as f:
            for i, segment in enumerate(segments, 1):
                start_time = self._format_srt_time(segment['start'])
                end_time = self._format_srt_time(segment['end'])
                text = segment['text'].strip()
                
                f.write(f"{i}\n")
                f.write(f"{start_time} --> {end_time}\n")
                f.write(f"{text}\n\n")
    
    def _format_srt_time(self, seconds: float) -> str:
        """
        Format time untuk SRT (HH:MM:SS,mmm)
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
    
    def create_preview_clip(
        self,
        video_path: str,
        start_time: float,
        duration: float = 5.0,
        output_name: str = "preview.mp4"
    ) -> str:
        """
        Create preview clip untuk testing
        
        Args:
            video_path: Path ke video
            start_time: Start time
            duration: Preview duration
            output_name: Output filename
            
        Returns:
            str: Path ke preview clip
        """
        output_path = self.output_dir / output_name
        end_time = start_time + duration
        
        cut_video(video_path, str(output_path), start_time, end_time)
        
        return str(output_path)


# Example usage
if __name__ == "__main__":
    cutter = VideoCutter()
    
    # Mock clips
    mock_clips = [
        {'clip_number': 1, 'start': 10, 'end': 40, 'score': 0.9},
        {'clip_number': 2, 'start': 60, 'end': 90, 'score': 0.8},
    ]
    
    # Test create clips (uncomment dengan video nyata)
    # clip_paths = cutter.create_clips(
    #     "test_video.mp4",
    #     mock_clips,
    #     "test_project",
    #     convert_vertical=True,
    #     add_subtitles=False
    # )
    # print(f"Created {len(clip_paths)} clips")
