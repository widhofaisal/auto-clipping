"""
YouTube video downloader service
Menggunakan yt-dlp untuk download video dari YouTube
"""
import os
from pathlib import Path
from typing import Optional, Callable
import yt_dlp
import config


class YouTubeDownloader:
    """
    Service untuk download video YouTube menggunakan yt-dlp
    """
    
    def __init__(self):
        self.download_dir = config.DOWNLOADS_DIR
        
    def get_video_info(self, url: str) -> dict:
        """
        Get informasi video tanpa download
        
        Args:
            url: YouTube URL
            
        Returns:
            dict: Video info (title, duration, thumbnail, etc)
        """
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            # Anti-403 options
            'extractor_args': {
                'youtube': {
                    'player_client': ['android', 'web'],
                    'player_skip': ['webpage', 'configs'],
                }
            },
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                
                return {
                    'title': info.get('title', 'Unknown'),
                    'duration': info.get('duration', 0),
                    'thumbnail': info.get('thumbnail', ''),
                    'description': info.get('description', ''),
                    'uploader': info.get('uploader', 'Unknown'),
                    'view_count': info.get('view_count', 0),
                    'upload_date': info.get('upload_date', ''),
                    'id': info.get('id', ''),
                }
        except Exception as e:
            raise RuntimeError(f"Failed to get video info: {e}")
    
    def download_video(
        self,
        url: str,
        output_filename: Optional[str] = None,
        progress_callback: Optional[Callable] = None
    ) -> str:
        """
        Download video dari YouTube
        
        Args:
            url: YouTube URL
            output_filename: Custom output filename (optional)
            progress_callback: Callback function(progress_dict) untuk progress updates
            
        Returns:
            str: Path ke video yang sudah didownload
        """
        # Setup output template
        if output_filename:
            # Remove extension if provided
            output_filename = Path(output_filename).stem
            output_template = str(self.download_dir / f"{output_filename}.%(ext)s")
        else:
            output_template = str(self.download_dir / "%(title)s.%(ext)s")
        
        # yt-dlp options with anti-403 measures
        ydl_opts = {
            'format': config.YT_FORMAT,
            'outtmpl': output_template,
            'quiet': False,
            'no_warnings': False,
            'progress_hooks': [self._progress_hook(progress_callback)] if progress_callback else [],
            # Anti-403 options
            'extractor_args': {
                'youtube': {
                    'player_client': ['android', 'web'],
                    'player_skip': ['webpage', 'configs'],
                }
            },
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-us,en;q=0.5',
                'Sec-Fetch-Mode': 'navigate',
            }
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # Download video
                info = ydl.extract_info(url, download=True)
                
                # Get downloaded filename
                filename = ydl.prepare_filename(info)
                
                return filename
                
        except Exception as e:
            raise RuntimeError(f"Failed to download video: {e}")
    
    def _progress_hook(self, callback: Callable):
        """
        Create progress hook untuk yt-dlp
        """
        def hook(d):
            if callback:
                if d['status'] == 'downloading':
                    # Extract progress info
                    total = d.get('total_bytes') or d.get('total_bytes_estimate', 0)
                    downloaded = d.get('downloaded_bytes', 0)
                    speed = d.get('speed', 0)
                    eta = d.get('eta', 0)
                    
                    progress_info = {
                        'status': 'downloading',
                        'total_bytes': total,
                        'downloaded_bytes': downloaded,
                        'percentage': (downloaded / total * 100) if total > 0 else 0,
                        'speed': speed,
                        'eta': eta,
                    }
                    callback(progress_info)
                    
                elif d['status'] == 'finished':
                    progress_info = {
                        'status': 'finished',
                        'filename': d.get('filename', ''),
                    }
                    callback(progress_info)
        
        return hook
    
    def download_audio_only(
        self,
        url: str,
        output_filename: Optional[str] = None,
        progress_callback: Optional[Callable] = None
    ) -> str:
        """
        Download audio saja (tanpa video)
        Lebih cepat untuk testing transcription
        
        Args:
            url: YouTube URL
            output_filename: Custom output filename
            progress_callback: Progress callback
            
        Returns:
            str: Path ke audio file
        """
        if output_filename:
            output_filename = Path(output_filename).stem
            output_template = str(self.download_dir / f"{output_filename}.%(ext)s")
        else:
            output_template = str(self.download_dir / "%(title)s.%(ext)s")
        
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': output_template,
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'wav',
            }],
            'quiet': False,
            'no_warnings': False,
            'progress_hooks': [self._progress_hook(progress_callback)] if progress_callback else [],
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                # Audio akan disimpan dengan extension .wav
                filename = ydl.prepare_filename(info)
                audio_filename = Path(filename).with_suffix('.wav')
                return str(audio_filename)
                
        except Exception as e:
            raise RuntimeError(f"Failed to download audio: {e}")
    
    def validate_url(self, url: str) -> bool:
        """
        Validasi apakah URL adalah YouTube URL yang valid
        
        Args:
            url: URL to validate
            
        Returns:
            bool: True jika valid YouTube URL
        """
        try:
            with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
                ydl.extract_info(url, download=False)
                return True
        except:
            return False
    
    def get_available_formats(self, url: str) -> list:
        """
        Get list available formats untuk video
        
        Args:
            url: YouTube URL
            
        Returns:
            list: Available formats
        """
        try:
            with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
                info = ydl.extract_info(url, download=False)
                formats = info.get('formats', [])
                
                format_list = []
                for f in formats:
                    format_list.append({
                        'format_id': f.get('format_id', ''),
                        'ext': f.get('ext', ''),
                        'resolution': f.get('resolution', 'audio only'),
                        'filesize': f.get('filesize', 0),
                    })
                
                return format_list
        except Exception as e:
            raise RuntimeError(f"Failed to get formats: {e}")


# Example usage
if __name__ == "__main__":
    downloader = YouTubeDownloader()
    
    # Test URL validation
    test_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    
    if downloader.validate_url(test_url):
        print("✓ URL valid")
        
        # Get video info
        info = downloader.get_video_info(test_url)
        print(f"Title: {info['title']}")
        print(f"Duration: {info['duration']} seconds")
        
        # Download video (uncomment to test)
        # filepath = downloader.download_video(test_url)
        # print(f"Downloaded to: {filepath}")
    else:
        print("✗ URL tidak valid")
