"""
Main window UI untuk Local Video Clipper
PyQt5 GUI dengan complete workflow
"""
import sys
import os
from pathlib import Path
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QLineEdit, QTextEdit, QProgressBar, QListWidget,
    QGroupBox, QRadioButton, QSpinBox, QCheckBox, QFileDialog,
    QMessageBox, QTabWidget, QTableWidget, QTableWidgetItem,
    QComboBox, QSlider, QApplication
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QFont, QPixmap, QIcon, QColor
import config
from app.services import (
    YouTubeDownloader,
    Transcriber,
    HighlightDetector,
    VideoCutter,
    SubtitleGenerator,
)
from app.utils import check_ffmpeg_installed, get_video_info, extract_audio
from app.ui.subtitle_editor_dialog import SubtitleEditorDialog


class ProcessThread(QThread):
    """
    Worker thread untuk processing video
    Mencegah UI freeze saat processing
    """
    progress = pyqtSignal(str)  # Status message
    error = pyqtSignal(str)  # Error message
    finished = pyqtSignal(dict)  # Result data
    
    def __init__(self, task_type, **kwargs):
        super().__init__()
        self.task_type = task_type
        self.kwargs = kwargs
        self._is_running = True
    
    def stop(self):
        """Stop the thread gracefully"""
        self._is_running = False
        self.quit()
        self.wait()
    
    def run(self):
        try:
            if not self._is_running:
                return
                
            if self.task_type == "download":
                self._download_video()
            elif self.task_type == "transcribe":
                self._transcribe_video()
            elif self.task_type == "detect_highlights":
                self._detect_highlights()
            elif self.task_type == "create_clips":
                self._create_clips()
            elif self.task_type == "full_process":
                self._full_process()
        except Exception as e:
            if self._is_running:  # Only emit error if not stopped
                import traceback
                error_msg = f"{str(e)}\n\n{traceback.format_exc()}"
                print(f"ERROR in ProcessThread: {error_msg}")
                self.error.emit(error_msg)
    
    def _download_video(self):
        """Download video dari YouTube"""
        url = self.kwargs['url']
        downloader = YouTubeDownloader()
        
        self.progress.emit("Getting video info...")
        info = downloader.get_video_info(url)
        
        self.progress.emit(f"Downloading: {info['title']}")
        
        def progress_callback(progress_info):
            if progress_info['status'] == 'downloading':
                self.progress.emit(
                    f"Downloading: {progress_info['percentage']:.1f}%"
                )
        
        video_path = downloader.download_video(url, progress_callback=progress_callback)
        
        self.finished.emit({
            'video_path': video_path,
            'video_info': info,
        })
    
    def _transcribe_video(self):
        """Transcribe audio dari video"""
        video_path = self.kwargs['video_path']
        
        try:
            self.progress.emit("Extracting audio from video...")
            audio_path = extract_audio(video_path, str(config.TEMP_DIR / "audio.wav"))
            self.progress.emit("✓ Audio extracted")
            
            # Check if transcription is cached
            self.progress.emit("Checking cache...")
            
            # CRITICAL: Create model in worker thread, not main thread
            # This prevents Qt event loop conflicts
            import sys
            import gc
            sys.stdout.flush()  # Flush output buffer
            
            # Force garbage collection before loading heavy model
            gc.collect()
            
            # Instantiate transcriber with cache enabled
            transcriber = Transcriber(use_cache=True)
            
            self.progress.emit("Loading Whisper model (first time may download ~100MB)...")
            self.progress.emit("✓ Model loaded")
            
            self.progress.emit("Transcribing audio... (this may take a few minutes)")
            
            # Enhanced progress callback with percentage
            last_progress = [0]  # Track last progress to avoid spam
            
            def progress_callback(progress_info):
                try:
                    progress = progress_info.get('progress', 0)
                    text_preview = progress_info.get('text', '')[:40]
                    total_segments = progress_info.get('total_segments', 0)
                    
                    # Update only if progress changed by at least 1%
                    if abs(progress - last_progress[0]) >= 1 or progress >= 100:
                        last_progress[0] = progress
                        if total_segments > 0:
                            self.progress.emit(f"🎙️ Transcribing: {progress:.1f}% ({total_segments} segments) - {text_preview}...")
                        else:
                            self.progress.emit(f"🎙️ Transcribing: {progress:.1f}% - {text_preview}...")
                except:
                    pass  # Ignore callback errors
            
            transcription = transcriber.transcribe(audio_path, progress_callback=progress_callback)
            
            self.progress.emit("✓ Transcription complete! (cached for future use)")
            
            # Clean up
            del transcriber
            gc.collect()
            
            self.finished.emit({
                'transcription': transcription,
                'audio_path': audio_path,
            })
            
        except FileNotFoundError as e:
            self.error.emit(f"File not found: {e}")
            raise
        except RuntimeError as e:
            self.error.emit(f"Transcription error: {e}")
            raise
        except Exception as e:
            import traceback
            self.error.emit(f"Unexpected error during transcription:\n{e}\n\n{traceback.format_exc()}")
            raise
    
    def _detect_highlights(self):
        """Detect highlights dari video"""
        audio_path = self.kwargs['audio_path']
        transcription = self.kwargs['transcription']
        video_duration = self.kwargs['video_duration']
        mode = self.kwargs.get('mode', 'auto')
        max_clips = self.kwargs.get('max_clips', 10)
        
        self.progress.emit("Detecting highlights...")
        
        detector = HighlightDetector()
        # Pass max_clips for early optimization
        highlights = detector.detect_highlights(
            audio_path,
            transcription,
            video_duration,
            mode=mode,
            max_clips=max_clips
        )
        
        self.progress.emit("Creating clip suggestions...")
        clips = detector.split_into_clips(
            highlights, 
            max_clips=max_clips,
            video_duration=video_duration
        )
        
        self.finished.emit({
            'highlights': highlights,
            'clips': clips,
        })
    
    def _create_clips(self):
        """Create clips dari video"""
        video_path = self.kwargs['video_path']
        clips = self.kwargs['clips']
        project_name = self.kwargs['project_name']
        convert_vertical = self.kwargs.get('convert_vertical', True)
        add_subtitles = self.kwargs.get('add_subtitles', True)
        transcription = self.kwargs.get('transcription')
        edited_subtitles = self.kwargs.get('edited_subtitles', {})  # {clip_index: subtitle_path}
        crop_mode = self.kwargs.get('crop_mode', 'letterbox')  # NEW: Crop mode (auto/center/letterbox)
        
        self.progress.emit("Creating clips...")
        
        cutter = VideoCutter()
        
        def progress_callback(clip_num, total, status):
            self.progress.emit(f"Processing clip {clip_num}/{total}: {status}")
        
        # If user edited subtitles, copy them to output directory
        # Otherwise VideoCutter will generate from transcription
        prepared_subtitles = transcription if not edited_subtitles else None
        
        clip_paths = cutter.create_clips(
            video_path,
            clips,
            project_name,
            convert_vertical=convert_vertical,
            add_subtitles=add_subtitles,
            subtitle_data=prepared_subtitles,
            edited_subtitle_paths=edited_subtitles,  # Pass edited subtitle paths
            progress_callback=progress_callback,
            parallel=False,  # Sequential untuk stability
            crop_mode=crop_mode  # NEW: Pass crop mode
        )
        
        self.finished.emit({
            'clip_paths': clip_paths,
        })
    
    def _full_process(self):
        """Full process: download -> transcribe -> detect -> create clips"""
        url = self.kwargs['url']
        project_name = self.kwargs['project_name']
        
        # Step 1: Download
        self.progress.emit("Step 1/4: Downloading video...")
        downloader = YouTubeDownloader()
        video_path = downloader.download_video(url)
        
        # Step 2: Transcribe
        self.progress.emit("Step 2/4: Transcribing audio...")
        audio_path = extract_audio(video_path, str(config.TEMP_DIR / "audio.wav"))
        transcriber = Transcriber()
        transcription = transcriber.transcribe(audio_path)
        
        # Step 3: Detect highlights
        self.progress.emit("Step 3/4: Detecting highlights...")
        video_info = get_video_info(video_path)
        detector = HighlightDetector()
        # Optimize: only detect top 10 clips
        highlights = detector.detect_highlights(
            audio_path,
            transcription,
            video_info['duration'],
            max_clips=10
        )
        clips = detector.split_into_clips(
            highlights, 
            max_clips=10,
            video_duration=video_info['duration']
        )
        
        # Step 4: Create clips
        self.progress.emit("Step 4/4: Creating clips...")
        cutter = VideoCutter()
        clip_paths = cutter.create_clips(
            video_path,
            clips,
            project_name,
            convert_vertical=True,
            add_subtitles=True,
            subtitle_data=transcription
        )
        
        self.finished.emit({
            'video_path': video_path,
            'transcription': transcription,
            'clips': clips,
            'clip_paths': clip_paths,
        })


class MainWindow(QMainWindow):
    """
    Main application window
    """
    
    def __init__(self):
        super().__init__()
        
        self.video_path = None
        self.audio_path = None
        self.transcription = None
        self.clips = []
        self.clip_subtitles = {}  # Store preview subtitles {clip_index: subtitle_path}
        self.current_thread = None  # Track active thread
        
        self.init_ui()
        self.check_dependencies()
    
    def closeEvent(self, event):
        """Handle window close event"""
        # Stop any running threads
        if self.current_thread and self.current_thread.isRunning():
            reply = QMessageBox.question(
                self,
                'Confirm Exit',
                'A process is still running. Are you sure you want to exit?',
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                self.current_thread.stop()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()
    
    def init_ui(self):
        """Initialize UI components"""
        self.setWindowTitle(config.WINDOW_TITLE)
        self.setGeometry(100, 100, config.WINDOW_WIDTH, config.WINDOW_HEIGHT)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QVBoxLayout()
        central_widget.setLayout(main_layout)
        
        # Header
        header = QLabel("Local Video Clipper")
        header.setFont(QFont("Arial", 20, QFont.Bold))
        header.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(header)
        
        # Tabs
        tabs = QTabWidget()
        main_layout.addWidget(tabs)
        
        # Tab 1: Download & Process
        tab1 = self.create_download_tab()
        tabs.addTab(tab1, "1. Download & Transcribe")
        
        # Tab 2: Highlight Detection
        tab2 = self.create_highlight_tab()
        tabs.addTab(tab2, "2. Detect Highlights")
        
        # Tab 3: Create Clips
        tab3 = self.create_clips_tab()
        tabs.addTab(tab3, "3. Create Clips")
        
        # Tab 4: Settings
        tab4 = self.create_settings_tab()
        tabs.addTab(tab4, "Settings")
        
        # Status bar
        self.status_label = QLabel("Ready")
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        
        status_layout = QHBoxLayout()
        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.progress_bar)
        
        main_layout.addLayout(status_layout)
    
    def create_download_tab(self):
        """Tab untuk download dan transcribe"""
        widget = QWidget()
        layout = QVBoxLayout()
        widget.setLayout(layout)
        
        # URL input group
        url_group = QGroupBox("YouTube Video")
        url_layout = QVBoxLayout()
        
        url_input_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Enter YouTube URL here...")
        url_input_layout.addWidget(QLabel("URL:"))
        url_input_layout.addWidget(self.url_input)
        url_layout.addLayout(url_input_layout)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        self.download_btn = QPushButton("Download Video")
        self.download_btn.clicked.connect(self.download_video)
        button_layout.addWidget(self.download_btn)
        
        self.load_local_btn = QPushButton("Load Local Video")
        self.load_local_btn.clicked.connect(self.load_local_video)
        button_layout.addWidget(self.load_local_btn)
        
        url_layout.addLayout(button_layout)
        url_group.setLayout(url_layout)
        layout.addWidget(url_group)
        
        # Video info group
        info_group = QGroupBox("Video Information")
        info_layout = QVBoxLayout()
        
        self.video_info_text = QTextEdit()
        self.video_info_text.setReadOnly(True)
        self.video_info_text.setMaximumHeight(100)
        info_layout.addWidget(self.video_info_text)
        
        info_group.setLayout(info_layout)
        layout.addWidget(info_group)
        
        # Feature toggles group
        features_group = QGroupBox("Features (Optional)")
        features_layout = QVBoxLayout()
        
        features_info = QLabel(
            "💡 Simple Mode (Default): Just cut video with manual timestamps\n"
            "Enable features below for advanced processing:"
        )
        features_info.setStyleSheet("color: #0066cc; font-weight: bold; padding: 5px;")
        features_layout.addWidget(features_info)
        
        self.enable_subtitles_check = QCheckBox("Enable Subtitle Generation")
        self.enable_subtitles_check.setChecked(False)  # Default: disabled
        self.enable_subtitles_check.setToolTip("Generate and burn subtitles into video")
        self.enable_subtitles_check.toggled.connect(self._on_subtitle_toggle)
        features_layout.addWidget(self.enable_subtitles_check)
        
        self.enable_auto_detect_check = QCheckBox("Enable Auto-Detect Highlights")
        self.enable_auto_detect_check.setChecked(False)  # Default: disabled
        self.enable_auto_detect_check.setToolTip("Automatically detect interesting moments in video")
        self.enable_auto_detect_check.toggled.connect(self._on_auto_detect_toggle)
        features_layout.addWidget(self.enable_auto_detect_check)
        
        features_group.setLayout(features_layout)
        layout.addWidget(features_group)
        
        # Transcription group
        transcribe_group = QGroupBox("Transcription")
        transcribe_layout = QVBoxLayout()
        
        self.transcribe_btn = QPushButton("Start Transcription")
        self.transcribe_btn.clicked.connect(self.transcribe_video)
        self.transcribe_btn.setEnabled(False)
        transcribe_layout.addWidget(self.transcribe_btn)
        
        self.transcription_text = QTextEdit()
        self.transcription_text.setReadOnly(True)
        self.transcription_text.setPlaceholderText("Transcription will appear here...")
        transcribe_layout.addWidget(self.transcription_text)
        
        transcribe_group.setLayout(transcribe_layout)
        layout.addWidget(transcribe_group)
        
        return widget
    
    def create_highlight_tab(self):
        """Tab untuk detect highlights"""
        widget = QWidget()
        layout = QVBoxLayout()
        widget.setLayout(layout)
        
        # Detection mode group
        mode_group = QGroupBox("Detection Mode")
        mode_layout = QVBoxLayout()
        
        self.mode_auto = QRadioButton("Auto (Audio + Keywords + Silence)")
        self.mode_auto.setChecked(True)
        self.mode_audio = QRadioButton("Audio Energy Only")
        self.mode_keywords = QRadioButton("Keywords Only")
        self.mode_silence = QRadioButton("Silence-based Segmentation")
        
        mode_layout.addWidget(self.mode_auto)
        mode_layout.addWidget(self.mode_audio)
        mode_layout.addWidget(self.mode_keywords)
        mode_layout.addWidget(self.mode_silence)
        
        # Add scoring info
        score_info = QLabel(
            "Scoring System (5-10 scale):\n"
            "• Audio energy + Keywords + Optimal duration = higher score\n"
            "🟢 8-10 = Excellent | 🟡 6-8 = Good | 🟠 5-6 = Fair\n"
            "All clips start at minimum 5.0/10. Best clips ranked first."
        )
        score_info.setStyleSheet("color: gray; font-size: 10px; margin-top: 10px;")
        score_info.setWordWrap(True)
        mode_layout.addWidget(score_info)
        
        mode_group.setLayout(mode_layout)
        layout.addWidget(mode_group)
        
        # Parameters
        params_group = QGroupBox("Parameters")
        params_layout = QVBoxLayout()
        
        max_clips_layout = QHBoxLayout()
        max_clips_layout.addWidget(QLabel("Max Clips:"))
        self.max_clips_spin = QSpinBox()
        self.max_clips_spin.setMinimum(1)
        self.max_clips_spin.setMaximum(50)
        self.max_clips_spin.setValue(10)
        max_clips_layout.addWidget(self.max_clips_spin)
        max_clips_layout.addStretch()
        params_layout.addLayout(max_clips_layout)
        
        params_group.setLayout(params_layout)
        layout.addWidget(params_group)
        
        # Detect button
        self.detect_btn = QPushButton("Detect Highlights")
        self.detect_btn.clicked.connect(self.detect_highlights)
        self.detect_btn.setEnabled(False)
        layout.addWidget(self.detect_btn)
        
        # Results table
        results_group = QGroupBox("Detected Clips")
        results_layout = QVBoxLayout()
        
        self.clips_table = QTableWidget()
        self.clips_table.setColumnCount(5)
        self.clips_table.setHorizontalHeaderLabels(["#", "Start", "End", "Duration", "Score"])
        results_layout.addWidget(self.clips_table)
        
        # Subtitle editing buttons
        subtitle_button_row = QHBoxLayout()
        
        # Add button to preview/edit subtitle
        self.preview_subtitle_btn = QPushButton("✏️ Preview & Edit Subtitle for Selected Clip")
        self.preview_subtitle_btn.clicked.connect(self.preview_edit_subtitle)
        self.preview_subtitle_btn.setEnabled(False)
        subtitle_button_row.addWidget(self.preview_subtitle_btn)
        
        # Add button to clear edited subtitles
        self.clear_edits_btn = QPushButton("🔄 Reset All Subtitle Edits")
        self.clear_edits_btn.clicked.connect(self._clear_all_edited_subtitles)
        self.clear_edits_btn.setEnabled(False)
        subtitle_button_row.addWidget(self.clear_edits_btn)
        
        results_layout.addLayout(subtitle_button_row)
        
        results_group.setLayout(results_layout)
        layout.addWidget(results_group)
        
        return widget
    
    def create_clips_tab(self):
        """Tab untuk create clips"""
        widget = QWidget()
        layout = QVBoxLayout()
        widget.setLayout(layout)
        
        # Mode selection
        mode_group = QGroupBox("Clip Creation Mode")
        mode_layout = QVBoxLayout()
        
        mode_info = QLabel(
            "Choose how to create clips:\n"
            "• Manual: Cut video using start/end timestamps (Simple Mode)\n"
            "• Auto: Use auto-detected highlights from Tab 2"
        )
        mode_info.setStyleSheet("color: gray; font-size: 11px;")
        mode_info.setWordWrap(True)
        mode_layout.addWidget(mode_info)
        
        self.manual_mode_radio = QRadioButton("Manual Timestamps (Simple Mode)")
        self.manual_mode_radio.setChecked(True)  # Default
        self.manual_mode_radio.toggled.connect(self._on_clip_mode_changed)
        mode_layout.addWidget(self.manual_mode_radio)
        
        self.auto_mode_radio = QRadioButton("Auto-Detected Highlights")
        self.auto_mode_radio.toggled.connect(self._on_clip_mode_changed)
        mode_layout.addWidget(self.auto_mode_radio)
        
        mode_group.setLayout(mode_layout)
        layout.addWidget(mode_group)
        
        # Manual timestamp input
        self.manual_timestamp_group = QGroupBox("Manual Timestamps (Multiple Clips)")
        manual_layout = QVBoxLayout()
        
        # Instructions
        instruction_label = QLabel(
            "📝 Enter timestamps (one clip per line):\n"
            "Formats:\n"
            "  • Seconds: 0,30 or 110,200\n"
            "  • Minutes: 1:50,3:20 (1m50s to 3m20s)\n"
            "  • Hours: 1:30:00,2:00:00\n"
            "  • Mixed: 0,1:30 or 90-2:15\n"
            "Examples:\n"
            "  0,30        → 0s to 30s\n"
            "  1:50,3:20   → 1m50s to 3m20s (110s to 200s)\n"
            "  0:45-1:15   → 45s to 75s"
        )
        instruction_label.setStyleSheet("color: #0066cc; font-size: 11px; background: #f0f8ff; padding: 8px; border-radius: 4px;")
        instruction_label.setWordWrap(True)
        manual_layout.addWidget(instruction_label)
        
        # Timestamp input area (multi-line)
        self.timestamps_input = QTextEdit()
        self.timestamps_input.setPlaceholderText(
            "Enter timestamps here (one per line):\n"
            "0,30\n"
            "1:50,3:20\n"
            "0:45-1:15"
        )
        self.timestamps_input.setMaximumHeight(150)
        self.timestamps_input.setStyleSheet("font-family: 'Consolas', 'Courier New', monospace;")
        manual_layout.addWidget(self.timestamps_input)
        
        # Parse and validate button
        validate_btn_layout = QHBoxLayout()
        self.validate_timestamps_btn = QPushButton("✓ Validate Timestamps")
        self.validate_timestamps_btn.clicked.connect(self._validate_manual_timestamps)
        self.validate_timestamps_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        validate_btn_layout.addWidget(self.validate_timestamps_btn)
        
        self.clear_timestamps_btn = QPushButton("Clear")
        self.clear_timestamps_btn.clicked.connect(lambda: self.timestamps_input.clear())
        validate_btn_layout.addWidget(self.clear_timestamps_btn)
        validate_btn_layout.addStretch()
        manual_layout.addLayout(validate_btn_layout)
        
        # Validation result
        self.timestamp_validation_label = QLabel("")
        self.timestamp_validation_label.setWordWrap(True)
        manual_layout.addWidget(self.timestamp_validation_label)
        
        # Quick presets
        preset_layout = QHBoxLayout()
        preset_label = QLabel("Quick Presets:")
        preset_layout.addWidget(preset_label)
        
        preset_30s_btn = QPushButton("0-30s")
        preset_30s_btn.clicked.connect(lambda: self.timestamps_input.setText("0,30"))
        preset_30s_btn.setToolTip("Single 30-second clip")
        preset_layout.addWidget(preset_30s_btn)
        
        preset_60s_btn = QPushButton("0-1min")
        preset_60s_btn.clicked.connect(lambda: self.timestamps_input.setText("0,1:00"))
        preset_60s_btn.setToolTip("Single 1-minute clip")
        preset_layout.addWidget(preset_60s_btn)
        
        preset_multi_btn = QPushButton("3x 30s")
        preset_multi_btn.clicked.connect(lambda: self.timestamps_input.setText("0,30\n30,1:00\n1:00,1:30"))
        preset_multi_btn.setToolTip("Three consecutive 30-second clips")
        preset_layout.addWidget(preset_multi_btn)
        
        preset_minute_btn = QPushButton("Minutes")
        preset_minute_btn.clicked.connect(lambda: self.timestamps_input.setText("0:00,1:30\n1:50,3:20\n3:40,5:00"))
        preset_minute_btn.setToolTip("Three clips using minute format")
        preset_layout.addWidget(preset_minute_btn)
        
        preset_layout.addStretch()
        manual_layout.addLayout(preset_layout)
        
        self.manual_timestamp_group.setLayout(manual_layout)
        layout.addWidget(self.manual_timestamp_group)
        
        # Output settings
        output_group = QGroupBox("Output Settings")
        output_layout = QVBoxLayout()
        
        project_layout = QHBoxLayout()
        project_layout.addWidget(QLabel("Project Name:"))
        self.project_name_input = QLineEdit()
        # Generate default name with timestamp
        import datetime
        default_name = f"shorts_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.project_name_input.setText(default_name)
        self.project_name_input.setPlaceholderText("Enter project name (no special chars)")
        project_layout.addWidget(self.project_name_input)
        output_layout.addLayout(project_layout)
        
        self.convert_vertical_check = QCheckBox("Convert to Vertical (9:16)")
        self.convert_vertical_check.setChecked(True)
        self.convert_vertical_check.toggled.connect(self._on_vertical_conversion_toggled)
        output_layout.addWidget(self.convert_vertical_check)
        
        # Crop mode selection (indented under vertical conversion)
        self.crop_mode_group = QGroupBox("Crop Mode")
        crop_mode_layout = QVBoxLayout()
        
        crop_info = QLabel(
            "Choose how to fit video in vertical format:\n"
            "• Smart Crop: Auto-detect face and crop (may lose edges)\n"
            "• Center Crop: Crop from center (no face detection)\n"
            "• Letterbox: Keep full video, add black bars (no cropping)"
        )
        crop_info.setStyleSheet("color: gray; font-size: 10px;")
        crop_info.setWordWrap(True)
        crop_mode_layout.addWidget(crop_info)
        
        self.smart_crop_radio = QRadioButton("Smart Crop (Face Detection)")
        self.smart_crop_radio.setChecked(False)
        crop_mode_layout.addWidget(self.smart_crop_radio)
        
        self.center_crop_radio = QRadioButton("Center Crop")
        self.center_crop_radio.setChecked(False)
        crop_mode_layout.addWidget(self.center_crop_radio)
        
        self.letterbox_radio = QRadioButton("Letterbox (No Crop)")
        self.letterbox_radio.setChecked(True)  # Default
        self.letterbox_radio.setToolTip("Keep entire video, add black bars top/bottom")
        crop_mode_layout.addWidget(self.letterbox_radio)
        
        self.crop_mode_group.setLayout(crop_mode_layout)
        self.crop_mode_group.setEnabled(True)
        output_layout.addWidget(self.crop_mode_group)
        
        self.add_subtitles_check = QCheckBox("Add Subtitles")
        self.add_subtitles_check.setChecked(True)
        output_layout.addWidget(self.add_subtitles_check)
        
        output_group.setLayout(output_layout)
        layout.addWidget(output_group)
        
        # Create clips button
        self.create_clips_btn = QPushButton("Create All Clips")
        self.create_clips_btn.clicked.connect(self.create_clips)
        self.create_clips_btn.setEnabled(False)
        layout.addWidget(self.create_clips_btn)
        
        # Output list
        output_group2 = QGroupBox("Created Clips")
        output_layout2 = QVBoxLayout()
        
        self.output_list = QListWidget()
        output_layout2.addWidget(self.output_list)
        
        open_folder_btn = QPushButton("📁 Open Output Folder")
        open_folder_btn.clicked.connect(self.open_output_folder)
        output_layout2.addWidget(open_folder_btn)
        
        output_group2.setLayout(output_layout2)
        layout.addWidget(output_group2)
        
        return widget
    
    def create_settings_tab(self):
        """Tab untuk settings"""
        widget = QWidget()
        layout = QVBoxLayout()
        widget.setLayout(layout)
        
        # Whisper model settings
        whisper_group = QGroupBox("Whisper Model")
        whisper_layout = QVBoxLayout()
        
        model_layout = QHBoxLayout()
        model_layout.addWidget(QLabel("Model Size:"))
        self.model_combo = QComboBox()
        self.model_combo.addItems(["tiny", "base", "small"])
        self.model_combo.setCurrentText(config.WHISPER_MODEL)
        model_layout.addWidget(self.model_combo)
        model_layout.addStretch()
        whisper_layout.addLayout(model_layout)
        
        whisper_group.setLayout(whisper_layout)
        layout.addWidget(whisper_group)
        
        # FFmpeg settings
        ffmpeg_group = QGroupBox("Video Processing")
        ffmpeg_layout = QVBoxLayout()
        
        threads_layout = QHBoxLayout()
        threads_layout.addWidget(QLabel("CPU Threads:"))
        self.threads_spin = QSpinBox()
        self.threads_spin.setMinimum(1)
        self.threads_spin.setMaximum(32)  # Increased max
        self.threads_spin.setValue(config.FFMPEG_THREADS)
        threads_layout.addWidget(self.threads_spin)
        threads_layout.addStretch()
        ffmpeg_layout.addLayout(threads_layout)
        
        # Add explanation
        threads_info = QLabel(
            "Number of CPU threads for video encoding.\n"
            "Higher = faster processing but uses more CPU.\n"
            "Recommended: 4-8 threads for most systems.\n"
            "Max 32 for high-end CPUs."
        )
        threads_info.setStyleSheet("color: gray; font-size: 10px;")
        threads_info.setWordWrap(True)
        ffmpeg_layout.addWidget(threads_info)
        
        ffmpeg_group.setLayout(ffmpeg_layout)
        layout.addWidget(ffmpeg_group)
        
        # About
        about_group = QGroupBox("About")
        about_layout = QVBoxLayout()
        about_text = QLabel(
            "Local Video Clipper v1.0\n\n"
            "100% Free, Open-Source, Local-Only\n"
            "CPU-Only, No GPU Required\n\n"
            "Technologies:\n"
            "- yt-dlp for YouTube download\n"
            "- faster-whisper for transcription\n"
            "- FFmpeg for video processing\n"
            "- librosa for audio analysis"
        )
        about_layout.addWidget(about_text)
        about_group.setLayout(about_layout)
        layout.addWidget(about_group)
        
        layout.addStretch()
        
        return widget
    
    def check_dependencies(self):
        """Check if required dependencies are installed"""
        if not check_ffmpeg_installed():
            QMessageBox.warning(
                self,
                "FFmpeg Not Found",
                "FFmpeg is not installed or not in PATH.\n"
                "Please install FFmpeg to use this application.\n\n"
                "Download from: https://www.gyan.dev/ffmpeg/builds/"
            )
    
    def download_video(self):
        """Download video dari YouTube"""
        url = self.url_input.text().strip()
        
        if not url:
            QMessageBox.warning(self, "Error", "Please enter a YouTube URL")
            return
        
        self.set_loading(True, "Downloading video...")
        
        thread = ProcessThread("download", url=url)
        thread.progress.connect(self.update_status)
        thread.error.connect(self.show_error)
        thread.finished.connect(self.on_download_finished)
        thread.start()
        
        self.current_thread = thread
    
    def load_local_video(self):
        """Load local video file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Video File",
            str(config.DOWNLOADS_DIR),
            "Video Files (*.mp4 *.mkv *.avi *.mov)"
        )
        
        if file_path:
            self.video_path = file_path
            self.update_video_info()
            
            # Enable transcribe button only if subtitles are enabled
            if self.enable_subtitles_check.isChecked() or self.enable_auto_detect_check.isChecked():
                self.transcribe_btn.setEnabled(True)
            
            # Enable create clips in manual mode
            if self.manual_mode_radio.isChecked():
                self.create_clips_btn.setEnabled(True)
            
            QMessageBox.information(self, "Success", "Video loaded successfully!")
    
    def on_download_finished(self, result):
        """Callback saat download selesai"""
        self.video_path = result['video_path']
        self.update_video_info()
        
        # Enable transcribe button only if subtitles/auto-detect are enabled
        if self.enable_subtitles_check.isChecked() or self.enable_auto_detect_check.isChecked():
            self.transcribe_btn.setEnabled(True)
        
        # Enable create clips in manual mode
        if self.manual_mode_radio.isChecked():
            self.create_clips_btn.setEnabled(True)
        
        self.set_loading(False, "Download complete!")
        QMessageBox.information(self, "Success", "Video downloaded successfully!")
    
    def update_video_info(self):
        """Update video info display"""
        if self.video_path:
            info = get_video_info(self.video_path)
            info_text = (
                f"File: {Path(self.video_path).name}\n"
                f"Duration: {info['duration']:.2f} seconds\n"
                f"Resolution: {info['width']}x{info['height']}\n"
                f"FPS: {info['fps']:.2f}\n"
                f"Codec: {info['video_codec']}"
            )
            self.video_info_text.setText(info_text)
    
    def transcribe_video(self):
        """Transcribe video"""
        if not self.video_path:
            QMessageBox.warning(self, "Error", "Please load a video first")
            return
        
        self.set_loading(True, "Transcribing...")
        
        thread = ProcessThread("transcribe", video_path=self.video_path)
        thread.progress.connect(self.update_status)
        thread.error.connect(self.show_error)
        thread.finished.connect(self.on_transcribe_finished)
        thread.start()
        
        self.current_thread = thread
    
    def on_transcribe_finished(self, result):
        """Callback saat transcription selesai"""
        self.transcription = result['transcription']
        self.audio_path = result['audio_path']
        
        self.transcription_text.setText(self.transcription['text'])
        
        # Enable detect button only if auto-detect is enabled
        if self.enable_auto_detect_check.isChecked():
            self.detect_btn.setEnabled(True)
        
        self.set_loading(False, "Transcription complete!")
        QMessageBox.information(
            self,
            "Success",
            f"Transcription complete!\nLanguage: {self.transcription['language']}"
        )
    
    def detect_highlights(self):
        """Detect highlights"""
        if not self.transcription or not self.audio_path:
            QMessageBox.warning(self, "Error", "Please transcribe the video first")
            return
        
        # Get detection mode
        if self.mode_auto.isChecked():
            mode = "auto"
        elif self.mode_audio.isChecked():
            mode = "audio"
        elif self.mode_keywords.isChecked():
            mode = "keywords"
        else:
            mode = "silence"
        
        video_info = get_video_info(self.video_path)
        max_clips = self.max_clips_spin.value()
        
        self.set_loading(True, "Detecting highlights...")
        
        thread = ProcessThread(
            "detect_highlights",
            audio_path=self.audio_path,
            transcription=self.transcription,
            video_duration=video_info['duration'],
            mode=mode,
            max_clips=max_clips
        )
        thread.progress.connect(self.update_status)
        thread.error.connect(self.show_error)
        thread.finished.connect(self.on_detect_finished)
        thread.start()
        
        self.current_thread = thread
    
    def on_detect_finished(self, result):
        """Callback saat detection selesai"""
        self.clips = result['clips']
        
        # Try to reload previously edited subtitles if they exist
        self._reload_edited_subtitles()
        
        # Update table
        self.clips_table.setRowCount(len(self.clips))
        
        for i, clip in enumerate(self.clips):
            self.clips_table.setItem(i, 0, QTableWidgetItem(str(clip['clip_number'])))
            self.clips_table.setItem(i, 1, QTableWidgetItem(f"{clip['start']:.2f}s"))
            self.clips_table.setItem(i, 2, QTableWidgetItem(f"{clip['end']:.2f}s"))
            self.clips_table.setItem(i, 3, QTableWidgetItem(f"{clip['duration']:.2f}s"))
            
            # Display score with visual indicator
            score = clip['score']
            score_text = f"{score:.1f}/10"
            score_item = QTableWidgetItem(score_text)
            
            # Color code based on score (5-10 scale)
            if score >= 8.0:
                score_item.setBackground(QColor(144, 238, 144))  # Light green
            elif score >= 6.0:
                score_item.setBackground(QColor(255, 255, 153))  # Light yellow
            elif score >= 5.0:
                score_item.setBackground(QColor(255, 200, 153))  # Light orange
            else:
                score_item.setBackground(QColor(255, 182, 193))  # Light red (shouldn't happen)
            
            self.clips_table.setItem(i, 4, score_item)
        
        self.create_clips_btn.setEnabled(True)
        self.preview_subtitle_btn.setEnabled(True)
        
        # Enable clear button if there are edited subtitles
        reloaded_count = len(self.clip_subtitles)
        if reloaded_count > 0:
            self.clear_edits_btn.setEnabled(True)
        
        # Notify user if edited subtitles were reloaded
        if reloaded_count > 0:
            status_msg = f"Found {len(self.clips)} clips! ({reloaded_count} with saved edits)"
        else:
            status_msg = f"Found {len(self.clips)} clips!"
        
        self.set_loading(False, status_msg)
        QMessageBox.information(self, "Success", f"Detected {len(self.clips)} potential clips!")
    
    def _reload_edited_subtitles(self):
        """Reload previously edited subtitles if they exist"""
        persistent_dir = config.TEMP_DIR / "edited_subtitles"
        if not persistent_dir.exists():
            return
        
        # Check for existing edited subtitles
        for i in range(len(self.clips)):
            persistent_path = persistent_dir / f"clip_{i + 1:03d}_edited.srt"
            if persistent_path.exists():
                self.clip_subtitles[i] = str(persistent_path)
                print(f"✓ Reloaded edited subtitle for clip {i + 1}")
    
    def _clear_all_edited_subtitles(self):
        """Clear all edited subtitles and regenerate from transcription"""
        reply = QMessageBox.question(
            self,
            "Confirm Reset",
            "This will delete all saved subtitle edits and regenerate from transcription.\n"
            "Are you sure?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            # Delete persistent storage
            persistent_dir = config.TEMP_DIR / "edited_subtitles"
            if persistent_dir.exists():
                import shutil
                shutil.rmtree(persistent_dir)
                persistent_dir.mkdir(exist_ok=True)
            
            # Clear in-memory storage
            self.clip_subtitles = {}
            
            # Disable clear button
            self.clear_edits_btn.setEnabled(False)
            
            QMessageBox.information(
                self,
                "Reset Complete",
                "All subtitle edits have been cleared.\n"
                "Subtitles will be regenerated from transcription when creating clips."
            )
    
    def preview_edit_subtitle(self):
        """Preview and edit subtitle for selected clip BEFORE generating"""
        current_row = self.clips_table.currentRow()
        
        if current_row < 0 or current_row >= len(self.clips):
            QMessageBox.warning(
                self,
                "No Selection",
                "Please select a clip from the table to preview its subtitle."
            )
            return
        
        clip = self.clips[current_row]
        
        # Generate subtitle preview if not exists
        if current_row not in self.clip_subtitles:
            try:
                subtitle_path = self._generate_subtitle_preview(current_row, clip)
                self.clip_subtitles[current_row] = subtitle_path
            except Exception as e:
                QMessageBox.critical(
                    self,
                    "Error",
                    f"Failed to generate subtitle preview: {str(e)}"
                )
                return
        
        # Open subtitle editor and save to persistent location if edited
        subtitle_path = self.clip_subtitles[current_row]
        if SubtitleEditorDialog.edit_subtitle(subtitle_path, self):
            # User saved changes - copy to persistent location
            self._save_edited_subtitle_permanently(current_row, subtitle_path)
    
    def _save_edited_subtitle_permanently(self, clip_index: int, temp_path: str):
        """Save edited subtitle to persistent location"""
        try:
            # Create persistent subtitle storage
            persistent_dir = config.TEMP_DIR / "edited_subtitles"
            persistent_dir.mkdir(exist_ok=True)
            
            # Copy edited subtitle to persistent location
            import shutil
            persistent_path = persistent_dir / f"clip_{clip_index + 1:03d}_edited.srt"
            shutil.copy2(temp_path, persistent_path)
            
            # Update reference to use persistent path
            self.clip_subtitles[clip_index] = str(persistent_path)
            
            print(f"✓ Saved edited subtitle to: {persistent_path}")
            
        except Exception as e:
            print(f"Warning: Failed to save edited subtitle permanently: {e}")
    
    def _generate_subtitle_preview(self, clip_index: int, clip: dict) -> str:
        """Generate subtitle preview for a clip"""
        from app.services import SubtitleGenerator
        
        # Create temp preview directory
        preview_dir = config.TEMP_DIR / "subtitle_previews"
        preview_dir.mkdir(exist_ok=True)
        
        # Generate subtitle for this clip's time range
        subtitle_path = preview_dir / f"preview_clip_{clip_index + 1:03d}.srt"
        
        # Create filtered transcription for this clip's time range
        clip_transcription = self._filter_transcription_by_time(
            self.transcription,
            clip['start'],
            clip['end']
        )
        
        generator = SubtitleGenerator()
        generator.generate_srt(
            clip_transcription,
            str(subtitle_path)
        )
        
        return str(subtitle_path)
    
    def _filter_transcription_by_time(self, transcription: dict, start: float, end: float) -> dict:
        """Filter transcription segments by time range"""
        segments = transcription.get('segments', [])
        
        clip_duration = end - start
        filtered_segments = []
        
        for segment in segments:
            seg_start = segment['start']
            seg_end = segment['end']
            
            # Include segment if it overlaps with clip time range
            if seg_end > start and seg_start < end:
                # Adjust timestamps relative to clip start
                adjusted_segment = segment.copy()
                
                # Calculate new start (cannot be negative)
                new_start = max(0, seg_start - start)
                
                # Calculate new end (cannot exceed clip duration)
                new_end = min(clip_duration, seg_end - start)
                
                # Only include if segment has positive duration
                if new_end > new_start:
                    adjusted_segment['start'] = new_start
                    adjusted_segment['end'] = new_end
                    filtered_segments.append(adjusted_segment)
        
        return {
            'text': transcription.get('text', ''),
            'segments': filtered_segments,
            'language': transcription.get('language', 'id')
        }
    
    def create_clips(self):
        """Create clips"""
        project_name = self.project_name_input.text().strip()
        if not project_name:
            QMessageBox.warning(self, "Error", "Please enter a project name")
            return
        
        if not self.video_path:
            QMessageBox.warning(self, "Error", "Please load a video first")
            return
        
        # Check mode
        is_manual_mode = self.manual_mode_radio.isChecked()
        
        if is_manual_mode:
            # Manual mode: parse multiple timestamps from text area
            timestamps_text = self.timestamps_input.toPlainText().strip()
            
            if not timestamps_text:
                QMessageBox.warning(
                    self,
                    "No Timestamps",
                    "Please enter at least one timestamp pair.\n\n"
                    "Format: start,end (one per line)\n"
                    "Example:\n"
                    "0,30\n"
                    "45,75"
                )
                return
            
            # Parse timestamps
            parsed_clips = self._parse_manual_timestamps(timestamps_text)
            
            if not parsed_clips:
                QMessageBox.warning(
                    self,
                    "Invalid Timestamps",
                    "Could not parse any valid timestamps.\n\n"
                    "Please check your format:\n"
                    "• Use: start,end or start-end or start end\n"
                    "• One clip per line\n"
                    "• Example: 0,30"
                )
                return
            
            # Validate against video duration
            video_info = get_video_info(self.video_path)
            video_duration = video_info['duration']
            
            # Validate all clips
            invalid_clips = []
            for i, clip in enumerate(parsed_clips):
                if clip['start'] < 0:
                    invalid_clips.append(f"Clip {i+1}: Start time < 0")
                elif clip['end'] <= clip['start']:
                    invalid_clips.append(f"Clip {i+1}: End time <= Start time")
                elif clip['end'] > video_duration:
                    invalid_clips.append(f"Clip {i+1}: End time ({clip['end']:.1f}s) > video duration ({video_duration:.1f}s)")
            
            if invalid_clips:
                QMessageBox.warning(
                    self,
                    "Invalid Timestamps",
                    "Found invalid timestamps:\n\n" + "\n".join(invalid_clips[:5]) +
                    (f"\n... and {len(invalid_clips)-5} more" if len(invalid_clips) > 5 else "")
                )
                return
            
            clips_to_create = parsed_clips
            
            # Confirm if many clips
            if len(clips_to_create) > 10:
                reply = QMessageBox.question(
                    self,
                    "Confirm Multiple Clips",
                    f"You are about to create {len(clips_to_create)} clips.\n\n"
                    f"This may take some time. Continue?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.Yes
                )
                
                if reply != QMessageBox.Yes:
                    return
        else:
            # Auto mode: use detected clips
            if not self.clips:
                QMessageBox.warning(self, "Error", "Please detect highlights first")
                return
            clips_to_create = self.clips
        
        convert_vertical = self.convert_vertical_check.isChecked()
        add_subtitles = self.add_subtitles_check.isChecked()
        
        # Determine crop mode from radio buttons
        if self.smart_crop_radio.isChecked():
            crop_mode = "auto"
        elif self.center_crop_radio.isChecked():
            crop_mode = "center"
        elif self.letterbox_radio.isChecked():
            crop_mode = "letterbox"
        else:
            crop_mode = "letterbox"  # Default fallback
        
        # Check if subtitle generation is requested but transcription missing
        if add_subtitles and not self.transcription and not is_manual_mode:
            reply = QMessageBox.question(
                self,
                "Missing Transcription",
                "Subtitle generation is enabled but video hasn't been transcribed yet.\\n\\n"
                "Do you want to transcribe now?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes
            )
            
            if reply == QMessageBox.Yes:
                QMessageBox.information(
                    self,
                    "Transcribe First",
                    "Please go to 'Download & Transcribe' tab and click 'Start Transcription' first."
                )
                return
            else:
                # Continue without subtitles
                add_subtitles = False
        
        # If subtitles enabled in auto mode, ask user if they want to preview/edit first
        if add_subtitles and self.transcription and not is_manual_mode and not self.clip_subtitles:
            reply = QMessageBox.question(
                self,
                "Preview Subtitles?",
                "Do you want to preview and edit subtitles before creating clips?\\n\\n"
                "You can preview/edit each clip's subtitle in the Detect Highlights tab.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                QMessageBox.information(
                    self,
                    "Preview Subtitles",
                    "Please go to 'Detect Highlights' tab and use the\\n"
                    "'Preview & Edit Subtitle' button for each clip you want to edit."
                )
                return
        
        self.set_loading(True, "Creating clips...")
        
        # Pass edited subtitles if available
        thread = ProcessThread(
            "create_clips",
            video_path=self.video_path,
            clips=clips_to_create,
            project_name=project_name,
            convert_vertical=convert_vertical,
            add_subtitles=add_subtitles,
            transcription=self.transcription,
            edited_subtitles=self.clip_subtitles if not is_manual_mode else {},  # No subtitle edits in manual mode
            crop_mode=crop_mode  # NEW: Pass crop mode (auto/center/letterbox)
        )
        thread.progress.connect(self.update_status)
        thread.error.connect(self.show_error)
        thread.finished.connect(self.on_clips_created)
        thread.start()
        
        self.current_thread = thread
    
    def on_clips_created(self, result):
        """Callback saat clips creation selesai"""
        clip_paths = result['clip_paths']
        
        self.output_list.clear()
        for clip_path in clip_paths:
            self.output_list.addItem(Path(clip_path).name)
        
        self.set_loading(False, f"Created {len(clip_paths)} clips!")
        QMessageBox.information(
            self,
            "Success",
            f"Successfully created {len(clip_paths)} clips!\n"
            f"Output folder: {config.OUTPUTS_DIR}"
        )
    
    def open_output_folder(self):
        """Open output folder in file explorer"""
        import subprocess
        subprocess.Popen(f'explorer "{config.OUTPUTS_DIR}"')
    
    def _on_subtitle_toggle(self, checked):
        """Handle subtitle generation toggle"""
        if checked:
            # Enable transcribe button if video is loaded
            if self.video_path:
                self.transcribe_btn.setEnabled(True)
            
            # Also update the add_subtitles checkbox in Tab 3
            self.add_subtitles_check.setChecked(True)
        else:
            # When disabled, user can skip transcription for simple mode
            # Disable transcribe if auto-detect is also disabled
            if not self.enable_auto_detect_check.isChecked():
                self.transcribe_btn.setEnabled(False)
            
            # Also update the add_subtitles checkbox in Tab 3
            self.add_subtitles_check.setChecked(False)
    
    def _parse_manual_timestamps(self, text: str) -> list:
        """Parse manual timestamps from text input
        
        Supports multiple formats:
        - Seconds: 0,30 or 0.5,30.5
        - Minutes:Seconds: 1:50,3:20 (1m50s to 3m20s)
        - Hours:Minutes:Seconds: 1:30:00,2:00:00
        - Mixed: 0,1:30 or 1:50-200
        - Separators: comma, hyphen, space, "to", arrow
        
        Returns list of clip dicts
        """
        import re
        
        clips = []
        lines = text.strip().split('\n')
        
        for i, line in enumerate(lines):
            line = line.strip()
            if not line or line.startswith('#'):  # Skip empty lines and comments
                continue
            
            # Split by separator first
            separators = [',', '-', ' to ', '->', '  ', ' ']
            parts = None
            used_separator = None
            
            # Try each separator
            for sep in separators:
                if sep in line:
                    test_parts = line.split(sep, 1)  # Split only once
                    if len(test_parts) == 2:
                        parts = [p.strip() for p in test_parts]
                        used_separator = sep
                        break
            
            if not parts or len(parts) != 2:
                print(f"Warning: Could not parse line {i+1}: '{line}' - no valid separator found")
                continue
            
            # Parse each part as time
            start = self._parse_time_string(parts[0])
            end = self._parse_time_string(parts[1])
            
            if start is not None and end is not None:
                clip = {
                    'clip_number': len(clips) + 1,
                    'start': start,
                    'end': end,
                    'duration': end - start,
                    'score': 10.0  # Manual clips always max score
                }
                clips.append(clip)
            else:
                print(f"Warning: Could not parse times on line {i+1}: start={parts[0]}, end={parts[1]}")
        
        return clips
    
    def _parse_time_string(self, time_str: str) -> float:
        """Parse a single time string to seconds
        
        Supports:
        - Seconds: 30, 90.5
        - MM:SS: 1:30, 10:45
        - HH:MM:SS: 1:30:00, 2:15:30
        
        Returns:
            float: total seconds, or None if invalid
        """
        import re
        
        time_str = time_str.strip()
        
        # Check if it's in time format (contains colon)
        if ':' in time_str:
            parts = time_str.split(':')
            
            try:
                if len(parts) == 2:
                    # MM:SS format
                    minutes = float(parts[0])
                    seconds = float(parts[1])
                    return minutes * 60 + seconds
                    
                elif len(parts) == 3:
                    # HH:MM:SS format
                    hours = float(parts[0])
                    minutes = float(parts[1])
                    seconds = float(parts[2])
                    return hours * 3600 + minutes * 60 + seconds
                    
            except (ValueError, IndexError) as e:
                print(f"Error parsing time format '{time_str}': {e}")
                return None
        else:
            # Plain seconds format
            try:
                return float(time_str)
            except ValueError:
                print(f"Error parsing seconds '{time_str}'")
                return None
        
        return None
    
    def _validate_manual_timestamps(self):
        """Validate manual timestamps and show preview"""
        timestamps_text = self.timestamps_input.toPlainText().strip()
        
        if not timestamps_text:
            self.timestamp_validation_label.setText("⚠️ No timestamps entered")
            self.timestamp_validation_label.setStyleSheet("color: orange;")
            return
        
        # Parse timestamps
        clips = self._parse_manual_timestamps(timestamps_text)
        
        if not clips:
            self.timestamp_validation_label.setText("❌ No valid timestamps found. Check format!")
            self.timestamp_validation_label.setStyleSheet("color: red;")
            return
        
        # Validate if video is loaded
        if self.video_path:
            video_info = get_video_info(self.video_path)
            video_duration = video_info['duration']
            
            invalid_clips = []
            for clip in clips:
                if clip['start'] < 0:
                    invalid_clips.append(f"Clip {clip['clip_number']}: start < 0")
                elif clip['end'] <= clip['start']:
                    invalid_clips.append(f"Clip {clip['clip_number']}: end <= start")
                elif clip['end'] > video_duration:
                    invalid_clips.append(f"Clip {clip['clip_number']}: end > video duration")
            
            if invalid_clips:
                error_msg = "❌ Invalid clips:\n" + "\n".join(invalid_clips[:3])
                if len(invalid_clips) > 3:
                    error_msg += f"\n... and {len(invalid_clips)-3} more"
                self.timestamp_validation_label.setText(error_msg)
                self.timestamp_validation_label.setStyleSheet("color: red;")
                return
        
        # Success
        total_duration = sum(c['duration'] for c in clips)
        success_msg = (
            f"✅ Valid! {len(clips)} clip(s) parsed\n"
            f"Total duration: {total_duration:.1f}s\n"
            f"Clips: " + ", ".join([f"{c['start']:.1f}s-{c['end']:.1f}s" for c in clips[:5]])
        )
        if len(clips) > 5:
            success_msg += f" ... +{len(clips)-5} more"
        
        self.timestamp_validation_label.setText(success_msg)
        self.timestamp_validation_label.setStyleSheet("color: green; font-weight: bold;")
    
    def _on_auto_detect_toggle(self, checked):
        """Handle auto-detect highlights toggle"""
        if checked:
            # Enable transcribe button if video is loaded (need transcription for auto-detect)
            if self.video_path:
                self.transcribe_btn.setEnabled(True)
            
            # Enable detect button if transcription exists
            if self.transcription:
                self.detect_btn.setEnabled(True)
            
            # Switch to auto mode in Tab 3
            self.auto_mode_radio.setChecked(True)
        else:
            # When disabled, user can use manual timestamps
            # Disable transcribe if subtitles are also disabled
            if not self.enable_subtitles_check.isChecked():
                self.transcribe_btn.setEnabled(False)
            
            # Disable detect button
            self.detect_btn.setEnabled(False)
            
            # Switch to manual mode in Tab 3
            self.manual_mode_radio.setChecked(True)
    
    def _on_clip_mode_changed(self):
        """Handle clip creation mode change"""
        is_manual = self.manual_mode_radio.isChecked()
        
        # Show/hide relevant sections
        self.manual_timestamp_group.setVisible(is_manual)
        
        # Update create button state
        if is_manual:
            # Manual mode: only need video loaded
            self.create_clips_btn.setEnabled(self.video_path is not None)
        else:
            # Auto mode: need clips detected
            self.create_clips_btn.setEnabled(len(self.clips) > 0)
    
    def _on_vertical_conversion_toggled(self, checked):
        """Handle vertical conversion toggle"""
        # Enable/disable crop mode selection
        self.crop_mode_group.setEnabled(checked)
    
    def set_loading(self, loading: bool, message: str = ""):
        """Set loading state"""
        self.progress_bar.setVisible(loading)
        if loading:
            self.progress_bar.setRange(0, 0)  # Indeterminate progress
        self.update_status(message)
        
        # Disable/enable buttons
        self.download_btn.setEnabled(not loading)
        self.load_local_btn.setEnabled(not loading)
        self.transcribe_btn.setEnabled(not loading and self.video_path is not None)
        self.detect_btn.setEnabled(not loading and self.transcription is not None)
        self.create_clips_btn.setEnabled(not loading and len(self.clips) > 0)
    
    def update_status(self, message: str):
        """Update status message"""
        self.status_label.setText(message)
    
    def show_error(self, error_message: str):
        """Show error message"""
        self.set_loading(False, "Error occurred")
        
        # Truncate very long error messages for display
        display_msg = error_message
        if len(error_message) > 1000:
            display_msg = error_message[:1000] + "\n\n... (error truncated)"
        
        print(f"ERROR: {error_message}")  # Log full error
        
        QMessageBox.critical(
            self, 
            "Error", 
            f"An error occurred:\n\n{display_msg}\n\nCheck console for full details."
        )


def main():
    """Main function untuk launch aplikasi"""
    import sys
    import traceback
    
    try:
        app = QApplication(sys.argv)
        app.setStyle('Fusion')  # Modern style
        
        window = MainWindow()
        window.show()
        
        sys.exit(app.exec_())
    except Exception as e:
        print()
        print("=" * 60)
        print("FATAL ERROR DURING GUI INITIALIZATION")
        print("=" * 60)
        print(f"Error: {e}")
        print()
        traceback.print_exc()
        print("=" * 60)
        input("\nPress Enter to exit...")
        sys.exit(1)


if __name__ == "__main__":
    main()
