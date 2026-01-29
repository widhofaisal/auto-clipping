"""
Face Detection Service using MediaPipe
Detects face positions in video to optimize cropping for vertical format
"""

import cv2
import numpy as np
from typing import Optional, Tuple, List
from pathlib import Path


class FaceDetector:
    """
    Face detector using OpenCV cascade classifier (lightweight, no extra dependencies)
    Falls back to center crop if no face detected
    """
    
    def __init__(self):
        """Initialize face detector with Haar Cascade"""
        # Use OpenCV's built-in Haar Cascade (fast and lightweight)
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        
        if self.face_cascade.empty():
            print("⚠️ Warning: Face detection model not loaded. Will use center crop.")
            self.face_cascade = None
    
    def detect_face_position(
        self,
        video_path: str,
        sample_frames: int = 15  # Balance: not too few, not too many
    ) -> Optional[Tuple[int, int]]:
        """
        Detect dominant face position in video
        Conservative approach: only use confident face detections
        
        Args:
            video_path: Path to video file
            sample_frames: Number of frames to sample (evenly distributed)
            
        Returns:
            (x, y): Center position of detected face, or None if no face found
        """
        if not self.face_cascade:
            print("⚠️ No face detector available. Using center crop.")
            return None
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            print(f"❌ Cannot open video: {video_path}")
            return None
        
        try:
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            duration = total_frames / fps if fps > 0 else 0
            
            if total_frames == 0:
                return None
            
            print(f"📹 Analyzing video: {total_frames} frames, {duration:.1f}s, {fps:.1f} fps")
            
            # Adaptive sampling based on duration
            if duration < 5:  # Very short clip
                sample_frames = min(total_frames, 10)
            elif duration < 30:  # Short clip
                sample_frames = min(total_frames, 15)
            else:  # Longer clip
                sample_frames = min(total_frames, 25)
            
            sample_indices = np.linspace(0, total_frames - 1, sample_frames, dtype=int)
            
            face_positions = []
            frames_checked = 0
            
            for frame_idx in sample_indices:
                cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                ret, frame = cap.read()
                
                if not ret:
                    continue
                
                frames_checked += 1
                
                # Convert to grayscale for face detection
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                
                # BALANCED detection parameters - not too strict, not too lenient
                faces = self.face_cascade.detectMultiScale(
                    gray,
                    scaleFactor=1.1,     # Standard sensitivity
                    minNeighbors=4,      # Balance between strict (5) and lenient (3)
                    minSize=(40, 40),    # Reasonable minimum size
                    flags=cv2.CASCADE_SCALE_IMAGE
                )
                
                if len(faces) > 0:
                    # Take the LARGEST face only (most likely the main subject)
                    largest_face = max(faces, key=lambda f: f[2] * f[3])
                    x, y, w, h = largest_face
                    
                    # Only accept faces that are reasonably sized
                    # (avoid false positives from small artifacts)
                    face_area = w * h
                    frame_area = frame.shape[0] * frame.shape[1]
                    face_ratio = face_area / frame_area
                    
                    # Face should be at least 2% of frame (not too small)
                    # and not more than 80% (not too close/weird detection)
                    if 0.02 < face_ratio < 0.8:
                        center_x = x + w // 2
                        center_y = y + h // 2
                        face_positions.append((center_x, center_y, w, h))
            
            print(f"🔍 Face detection: {len(face_positions)} confident faces found in {frames_checked} frames")
            
            if not face_positions:
                print("❌ No confident face detections. Using smart fallback.")
                return None
            
            # Use MEDIAN instead of average (more robust to outliers)
            # This helps ignore occasional bad detections
            x_positions = [pos[0] for pos in face_positions]
            y_positions = [pos[1] for pos in face_positions]
            
            median_x = int(np.median(x_positions))
            median_y = int(np.median(y_positions))
            
            detection_rate = (len(face_positions) / frames_checked * 100) if frames_checked > 0 else 0
            print(f"✅ Face centered at ({median_x}, {median_y}) - {detection_rate:.1f}% confidence")
            
            return (median_x, median_y)
            
        finally:
            cap.release()
    
    def get_optimal_crop_position(
        self,
        video_path: str,
        input_width: int,
        input_height: int,
        crop_width: int,
        crop_height: int
    ) -> Tuple[int, int]:
        """
        Get optimal crop position based on face detection
        CONSERVATIVE approach: Only use face position if confident
        
        Args:
            video_path: Path to video
            input_width: Original video width
            input_height: Original video height
            crop_width: Target crop width
            crop_height: Target crop height
            
        Returns:
            (crop_x, crop_y): Top-left position for crop
        """
        # Try face detection
        face_pos = self.detect_face_position(video_path)
        
        if face_pos:
            # SUCCESS: Face detected with confidence
            face_x, face_y = face_pos
            
            print(f"🎯 Face detected at ({face_x}, {face_y})")
            
            # Calculate crop position (centered on face)
            crop_x = face_x - crop_width // 2
            crop_y = face_y - crop_height // 2
            
            # Ensure crop stays within video boundaries
            crop_x = max(0, min(crop_x, input_width - crop_width))
            crop_y = max(0, min(crop_y, input_height - crop_height))
            
            print(f"✅ Using face-centered crop at ({crop_x}, {crop_y})")
            return (crop_x, crop_y)
        
        else:
            # FALLBACK: No confident face detection
            print("⚠️ No confident face detection - using smart center crop")
            
            if input_width > input_height:
                # Landscape video -> center crop horizontally
                crop_x = (input_width - crop_width) // 2
                crop_y = 0
                
                print(f"📐 Landscape: horizontal center crop at ({crop_x}, {crop_y})")
                
            else:
                # Portrait/square video -> smart vertical crop
                crop_x = 0
                
                # For portrait: use center crop (most reliable)
                # This is the SAFEST option when no face detected
                crop_y = (input_height - crop_height) // 2
                crop_y = max(0, min(crop_y, input_height - crop_height))
                
                print(f"📐 Portrait: vertical center crop at ({crop_x}, {crop_y})")
            
            return (crop_x, crop_y)


# Global instance
_face_detector = None


def get_face_detector() -> FaceDetector:
    """Get global face detector instance (singleton)"""
    global _face_detector
    if _face_detector is None:
        _face_detector = FaceDetector()
    return _face_detector
