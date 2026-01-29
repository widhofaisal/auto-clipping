"""
Subtitle Editor Dialog
Dialog untuk edit subtitle sebelum burning ke video
"""
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QTextEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QSpinBox, QGroupBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from pathlib import Path
import re


class SubtitleEditorDialog(QDialog):
    """
    Dialog untuk edit subtitle per clip
    """
    
    def __init__(self, subtitle_path: str, parent=None):
        super().__init__(parent)
        self.subtitle_path = subtitle_path
        self.subtitle_data = []
        self.setWindowTitle(f"Edit Subtitle - {Path(subtitle_path).name}")
        self.setMinimumSize(900, 650)
        self.setModal(True)
        
        self._load_subtitle()
        self._init_ui()
    
    def _load_subtitle(self):
        """Load subtitle dari file .srt"""
        if not Path(self.subtitle_path).exists():
            return
        
        with open(self.subtitle_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Parse SRT format
        blocks = content.strip().split('\n\n')
        
        for block in blocks:
            lines = block.strip().split('\n')
            if len(lines) < 3:
                continue
            
            # Parse number
            try:
                number = int(lines[0])
            except ValueError:
                continue
            
            # Parse timecode
            timecode_line = lines[1]
            if '-->' not in timecode_line:
                continue
            
            start_str, end_str = timecode_line.split('-->')
            start_str = start_str.strip()
            end_str = end_str.strip()
            
            # Parse text (preserve original capitalization)
            text = '\n'.join(lines[2:])
            
            self.subtitle_data.append({
                'number': number,
                'start': start_str,
                'end': end_str,
                'text': text
            })
    
    def _init_ui(self):
        """Initialize UI components"""
        layout = QVBoxLayout()
        
        # Info label
        info_label = QLabel(
            "Edit subtitle below. You can add, remove, reorder segments, and edit text/timing. Capitalization is preserved."
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)
        
        # Table untuk edit subtitle
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(['#', 'Start', 'End', 'Text'])
        self._populate_table()
        
        # Set column widths
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        
        layout.addWidget(self.table)
        
        # Action buttons for segments
        action_group = QGroupBox("Segment Actions")
        action_layout = QHBoxLayout()
        
        self.add_btn = QPushButton("➕ Add Segment")
        self.add_btn.clicked.connect(self._add_segment)
        action_layout.addWidget(self.add_btn)
        
        self.delete_btn = QPushButton("❌ Delete Selected")
        self.delete_btn.clicked.connect(self._delete_segment)
        action_layout.addWidget(self.delete_btn)
        
        self.move_up_btn = QPushButton("⬆️ Move Up")
        self.move_up_btn.clicked.connect(self._move_segment_up)
        action_layout.addWidget(self.move_up_btn)
        
        self.move_down_btn = QPushButton("⬇️ Move Down")
        self.move_down_btn.clicked.connect(self._move_segment_down)
        action_layout.addWidget(self.move_down_btn)
        
        action_group.setLayout(action_layout)
        layout.addWidget(action_group)
        
        # Statistics
        stats_group = QGroupBox("Statistics")
        stats_layout = QHBoxLayout()
        
        self.stats_label = QLabel(f"Total segments: {len(self.subtitle_data)}")
        stats_layout.addWidget(self.stats_label)
        
        stats_group.setLayout(stats_layout)
        layout.addWidget(stats_group)
        
        # Save/Cancel buttons
        button_layout = QHBoxLayout()
        
        self.save_btn = QPushButton("💾 Save Changes")
        self.save_btn.clicked.connect(self._save_changes)
        button_layout.addWidget(self.save_btn)
        
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_btn)
        
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def _populate_table(self):
        """Populate table with subtitle data"""
        self.table.setRowCount(len(self.subtitle_data))
        
        for row, entry in enumerate(self.subtitle_data):
            # Number (read-only, will be renumbered)
            num_item = QTableWidgetItem(str(entry['number']))
            num_item.setFlags(num_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 0, num_item)
            
            # Start time (editable)
            start_item = QTableWidgetItem(entry['start'])
            self.table.setItem(row, 1, start_item)
            
            # End time (editable)
            end_item = QTableWidgetItem(entry['end'])
            self.table.setItem(row, 2, end_item)
            
            # Text (editable)
            text_item = QTableWidgetItem(entry['text'])
            self.table.setItem(row, 3, text_item)
    
    def _add_segment(self):
        """Add new subtitle segment"""
        current_row = self.table.currentRow()
        
        # Default values for new segment
        if current_row >= 0 and current_row < len(self.subtitle_data):
            # Insert after current row
            prev_segment = self.subtitle_data[current_row]
            new_start = prev_segment['end']
            # Parse time and add 1 second
            new_end = self._add_seconds_to_time(new_start, 1.0)
        else:
            # Add at end
            if self.subtitle_data:
                last_segment = self.subtitle_data[-1]
                new_start = last_segment['end']
                new_end = self._add_seconds_to_time(new_start, 1.0)
            else:
                new_start = "00:00:00,000"
                new_end = "00:00:01,000"
        
        new_segment = {
            'number': len(self.subtitle_data) + 1,
            'start': new_start,
            'end': new_end,
            'text': 'new subtitle text'
        }
        
        insert_pos = current_row + 1 if current_row >= 0 else len(self.subtitle_data)
        self.subtitle_data.insert(insert_pos, new_segment)
        
        self._renumber_segments()
        self._populate_table()
        self._update_stats()
        
        # Select new row
        self.table.setCurrentCell(insert_pos, 3)
    
    def _delete_segment(self):
        """Delete selected segment"""
        current_row = self.table.currentRow()
        
        if current_row < 0 or current_row >= len(self.subtitle_data):
            QMessageBox.warning(self, "No Selection", "Please select a segment to delete.")
            return
        
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Delete segment #{current_row + 1}?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            del self.subtitle_data[current_row]
            self._renumber_segments()
            self._populate_table()
            self._update_stats()
    
    def _move_segment_up(self):
        """Move selected segment up"""
        current_row = self.table.currentRow()
        
        if current_row <= 0:
            return
        
        # Swap with previous
        self.subtitle_data[current_row], self.subtitle_data[current_row - 1] = \
            self.subtitle_data[current_row - 1], self.subtitle_data[current_row]
        
        self._renumber_segments()
        self._populate_table()
        self.table.setCurrentCell(current_row - 1, 3)
    
    def _move_segment_down(self):
        """Move selected segment down"""
        current_row = self.table.currentRow()
        
        if current_row < 0 or current_row >= len(self.subtitle_data) - 1:
            return
        
        # Swap with next
        self.subtitle_data[current_row], self.subtitle_data[current_row + 1] = \
            self.subtitle_data[current_row + 1], self.subtitle_data[current_row]
        
        self._renumber_segments()
        self._populate_table()
        self.table.setCurrentCell(current_row + 1, 3)
    
    def _renumber_segments(self):
        """Renumber all segments sequentially"""
        for i, segment in enumerate(self.subtitle_data, 1):
            segment['number'] = i
    
    def _update_stats(self):
        """Update statistics label"""
        self.stats_label.setText(f"Total segments: {len(self.subtitle_data)}")
    
    def _add_seconds_to_time(self, time_str: str, seconds: float) -> str:
        """Add seconds to SRT time format"""
        try:
            # Parse SRT time format: HH:MM:SS,mmm
            parts = time_str.replace(',', '.').split(':')
            hours = int(parts[0])
            minutes = int(parts[1])
            secs = float(parts[2])
            
            total_seconds = hours * 3600 + minutes * 60 + secs + seconds
            
            new_hours = int(total_seconds // 3600)
            new_minutes = int((total_seconds % 3600) // 60)
            new_secs = total_seconds % 60
            
            return f"{new_hours:02d}:{new_minutes:02d}:{new_secs:06.3f}".replace('.', ',')
        except:
            return time_str
    
    def _save_changes(self):
        """Save edited subtitle ke file"""
        # Collect data dari table
        for row in range(self.table.rowCount()):
            if row < len(self.subtitle_data):
                start_item = self.table.item(row, 1)
                end_item = self.table.item(row, 2)
                text_item = self.table.item(row, 3)
                
                if start_item:
                    self.subtitle_data[row]['start'] = start_item.text()
                if end_item:
                    self.subtitle_data[row]['end'] = end_item.text()
                if text_item:
                    # Preserve user's capitalization
                    self.subtitle_data[row]['text'] = text_item.text()
        
        # Write ke file .srt
        try:
            with open(self.subtitle_path, 'w', encoding='utf-8') as f:
                for entry in self.subtitle_data:
                    f.write(f"{entry['number']}\n")
                    f.write(f"{entry['start']} --> {entry['end']}\n")
                    f.write(f"{entry['text']}\n\n")
            
            QMessageBox.information(
                self,
                "Success",
                "Subtitle saved successfully!"
            )
            self.accept()
            
        except Exception as e:
            QMessageBox.critical(
                self,
                "Error",
                f"Failed to save subtitle: {str(e)}"
            )
    
    @staticmethod
    def edit_subtitle(subtitle_path: str, parent=None) -> bool:
        """
        Static method untuk open dialog dan edit subtitle
        
        Returns:
            bool: True jika user save changes, False jika cancel
        """
        dialog = SubtitleEditorDialog(subtitle_path, parent)
        return dialog.exec_() == QDialog.Accepted
