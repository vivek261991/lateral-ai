import sys
import os
import time
import pyperclip
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QPoint, QTimer
from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget, QListWidget, QListWidgetItem, QFrame, QHBoxLayout, QGraphicsDropShadowEffect, QProgressBar, QSystemTrayIcon, QPushButton
from PyQt6.QtGui import QColor, QFont, QCursor

# Replaced SearchLineEdit with LineEdit to remove the search icon
from qfluentwidgets import LineEdit, CaptionLabel, BodyLabel, setTheme, Theme, ProgressBar

from lateral_engine import LateralEngine

# Worker for Saving (Commit)
class SaveWorker(QThread):
    saved = pyqtSignal(str) # Emits saved ID
    finished = pyqtSignal(list) # Emits list of result dicts (fresh context)

    def __init__(self, engine, text):
        super().__init__()
        self.engine = engine
        self.text = text

    def run(self):
        # 1. Save
        saved_id = self.engine.save_thought(self.text)
        self.saved.emit(saved_id)

        # 2. Retrieve context (exclude self)
        results = self.engine.retrieve_related(self.text, n_results=3, exclude_id=saved_id)
        self.finished.emit(results)

# Worker for Search-As-You-Type (Read Only)
class SearchWorker(QThread):
    finished = pyqtSignal(list)

    def __init__(self, engine, text):
        super().__init__()
        self.engine = engine
        self.text = text

    def run(self):
        # Retrieve only
        results = self.engine.retrieve_related(self.text, n_results=3)
        self.finished.emit(results)

class SummaryWorker(QThread):
    finished = pyqtSignal(dict)

    def __init__(self, engine):
        super().__init__()
        self.engine = engine

    def run(self):
        summary = self.engine.get_30_day_category_summary()
        self.finished.emit(summary)

class CategoryWorker(QThread):
    finished = pyqtSignal(list)

    def __init__(self, engine, category):
        super().__init__()
        self.engine = engine
        self.category = category

    def run(self):
        results = self.engine.retrieve_by_category(self.category)
        self.finished.emit(results)

class ClipboardMonitor(QThread):
    match_found = pyqtSignal(str, str) # related_text, score

    def __init__(self, engine):
        super().__init__()
        self.engine = engine
        self.running = True
        self.last_clipboard = ""

    def run(self):
        while self.running:
            try:
                content = pyperclip.paste()
                if content and content != self.last_clipboard:
                    self.last_clipboard = content
                    # Only check if content has decent length and is text
                    if len(content.strip()) > 5:
                        # Query DB (Retrieve only, don't save clipboard)
                        results = self.engine.retrieve_related(content, n_results=1)
                        if results:
                            best = results[0]
                            # Threshold for "notification worthy" (e.g. 60% match / < 0.4 distance)
                            if best['score'] < 0.4:
                                self.match_found.emit(best['text'], str(int((1 - best['score']) * 100)))
            except Exception as e:
                print(f"Clipboard monitor error: {e}")

            time.sleep(2) # Poll every 2 seconds

    def stop(self):
        self.running = False
        self.wait()

class ResultItem(QWidget):
    def __init__(self, text, timestamp, score, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(15, 10, 15, 10)
        self.layout.setSpacing(4)

        # Timestamp/Score
        # score is cosine distance (lower is better, 0 is exact match).
        # Similarity % approx = (1 - distance) * 100
        similarity = int((1 - score) * 100)
        date_str = timestamp[:10] if timestamp else "Unknown Date"
        meta_text = f"{date_str} • {similarity}% Match"

        self.metaLabel = CaptionLabel(meta_text, self)
        self.metaLabel.setTextColor(QColor(150, 150, 150), QColor(150, 150, 150))

        # Text
        self.textLabel = BodyLabel(text, self)
        self.textLabel.setWordWrap(True)
        # Increase font size slightly for readability
        f = self.textLabel.font()
        f.setPointSize(11)
        self.textLabel.setFont(f)

        self.layout.addWidget(self.metaLabel)
        self.layout.addWidget(self.textLabel)

class CategoryItem(QWidget):
    def __init__(self, category_name, count, parent=None):
        super().__init__(parent)
        self.category_name = category_name # Store for retrieval
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(15, 10, 15, 10)
        self.layout.setSpacing(10)

        # Icon (Using Emoji as folder icon)
        self.iconLabel = BodyLabel("📂", self)
        f = self.iconLabel.font()
        f.setPointSize(14)
        self.iconLabel.setFont(f)

        # Category Name
        self.nameLabel = BodyLabel(f"#{category_name}", self)
        f = self.nameLabel.font()
        f.setPointSize(11)
        self.nameLabel.setFont(f)

        # Count
        self.countLabel = CaptionLabel(f"{count} thoughts", self)
        self.countLabel.setTextColor(QColor(150, 150, 150), QColor(150, 150, 150))

        self.layout.addWidget(self.iconLabel)
        self.layout.addWidget(self.nameLabel)
        self.layout.addStretch()
        self.layout.addWidget(self.countLabel)

class LateralApp(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.engine = engine
        self.initUI()
        self.save_worker = None
        self.search_worker = None
        self.summary_worker = None
        self.category_worker = None
        self.monitor = None
        self.tray_icon = None

        # Debounce Timer
        self.search_timer = QTimer()
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(300) # 300ms debounce
        self.search_timer.timeout.connect(self.perform_search)

        # Window dragging logic
        self.startPos = None

        # Init Monitors
        self.setup_tray()
        self.start_monitor()

    def setup_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        # Use a standard system icon as fallback
        icon = self.style().standardIcon(self.style().StandardPixmap.SP_ComputerIcon)
        self.tray_icon.setIcon(icon)
        self.tray_icon.setToolTip("Lateral Native")
        self.tray_icon.show()

    def start_monitor(self):
        self.monitor = ClipboardMonitor(self.engine)
        self.monitor.match_found.connect(self.on_monitor_match)
        self.monitor.start()

    def on_monitor_match(self, text, score):
        if self.tray_icon and self.tray_icon.isSystemTrayAvailable():
            # Truncate text
            preview = (text[:75] + '..') if len(text) > 75 else text
            self.tray_icon.showMessage(
                f"Lateral Recall ({score}%)",
                f"Related to your clipboard: {preview}",
                QSystemTrayIcon.MessageIcon.Information,
                3000
            )

    def closeEvent(self, event):
        if self.monitor:
            self.monitor.stop()
        super().closeEvent(event)

    def initUI(self):
        # Frameless and centered
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # Main Layout
        self.vbox = QVBoxLayout(self)
        self.vbox.setContentsMargins(10, 10, 10, 10) # Margin for shadow

        # Container (to hold style and shadow)
        self.container = QFrame(self)
        self.container.setObjectName("MainContainer")
        self.container.setStyleSheet("""
            QFrame#MainContainer {
                background-color: #202020;
                border-radius: 12px;
                border: 1px solid #333333;
            }
        """)

        # Add Shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setXOffset(0)
        shadow.setYOffset(5)
        shadow.setColor(QColor(0, 0, 0, 150))
        self.container.setGraphicsEffect(shadow)

        self.vbox.addWidget(self.container)

        self.layout = QVBoxLayout(self.container)
        self.layout.setContentsMargins(20, 20, 20, 20)
        self.layout.setSpacing(10)

        # Window Controls (Mac Style)
        self.titleBarLayout = QHBoxLayout()
        self.titleBarLayout.setSpacing(8)

        self.btnClose = QPushButton(self)
        self.btnClose.setFixedSize(12, 12)
        self.btnClose.setStyleSheet("background-color: #FF5F56; border-radius: 6px; border: none;")
        self.btnClose.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btnClose.clicked.connect(self.close)

        self.btnMin = QPushButton(self)
        self.btnMin.setFixedSize(12, 12)
        self.btnMin.setStyleSheet("background-color: #FFBD2E; border-radius: 6px; border: none;")
        self.btnMin.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btnMin.clicked.connect(self.showMinimized)

        self.btnMax = QPushButton(self)
        self.btnMax.setFixedSize(12, 12)
        self.btnMax.setStyleSheet("background-color: #27C93F; border-radius: 6px; border: none;")
        self.btnMax.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btnMax.clicked.connect(self.toggle_maximize)

        self.titleBarLayout.addWidget(self.btnClose)
        self.titleBarLayout.addWidget(self.btnMin)
        self.titleBarLayout.addWidget(self.btnMax)
        self.titleBarLayout.addStretch()

        self.layout.addLayout(self.titleBarLayout)

        # Input
        self.searchBar = LineEdit(self) # Changed from SearchLineEdit
        self.searchBar.setPlaceholderText("Lateral thought...")
        self.searchBar.setClearButtonEnabled(True)
        self.searchBar.setFixedSize(560, 45) # Bigger input
        # Increase font
        f = self.searchBar.font()
        f.setPointSize(12)
        self.searchBar.setFont(f)

        # Signals
        self.searchBar.returnPressed.connect(self.on_enter_pressed)
        self.searchBar.textChanged.connect(self.on_text_changed)

        self.layout.addWidget(self.searchBar)

        # Results List
        self.resultList = QListWidget(self)
        self.resultList.setStyleSheet("""
            QListWidget {
                border: none;
                background: transparent;
                outline: none;
            }
            QListWidget::item {
                background: transparent;
                padding: 5px;
            }
            QListWidget::item:hover {
                background: #333333;
                border-radius: 6px;
            }
        """)
        self.resultList.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff) # Cleaner look
        self.resultList.itemClicked.connect(self.on_item_clicked) # Handle clicks
        self.resultList.hide() # Hidden initially
        self.layout.addWidget(self.resultList)

        # Memory Battery Indicator (Moved to Bottom)
        self.statsLayout = QHBoxLayout()
        self.statsLayout.setContentsMargins(5, 0, 5, 0)

        stats = self.engine.get_memory_stats()

        # Updated label to show size
        self.memLabel = CaptionLabel(f"Memory: {stats['count']} thoughts ({stats.get('size_mb', 0)} MB)", self)
        self.memLabel.setTextColor(QColor(150, 150, 150), QColor(150, 150, 150))

        self.batteryBar = ProgressBar(self)
        self.batteryBar.setRange(0, 100)
        self.batteryBar.setValue(stats['percentage'])
        self.batteryBar.setFixedHeight(6)
        self.batteryBar.setFixedWidth(100)

        self.statsLayout.addWidget(self.memLabel)
        self.statsLayout.addStretch()
        self.statsLayout.addWidget(self.batteryBar)

        self.layout.addLayout(self.statsLayout)

        # Set initial size
        self.resize(620, 85)
        self.center()

    def center(self):
        # Center on screen
        qr = self.frameGeometry()
        cp = self.screen().availableGeometry().center()
        # Move slightly up for "Spotlight" feel
        cp.setY(int(cp.y() * 0.7))
        qr.moveCenter(cp)
        self.move(qr.topLeft())

    def toggle_maximize(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.startPos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton and self.startPos:
            self.move(event.globalPosition().toPoint() - self.startPos)
            event.accept()

    def on_text_changed(self, text):
        # Trigger debounce timer
        self.search_timer.start()

    def perform_search(self):
        text = self.searchBar.text().strip()
        if not text:
            self.resultList.hide()
            self.resize_window_compact()
            return

        if text == "/summary":
            return

        # Start Search Worker (Read Only)
        # If a previous search is running, we could cancel it, but for now let's just fire a new one
        # Python threads aren't easily cancellable, but since we are just doing a quick query, it's okay.
        self.search_worker = SearchWorker(self.engine, text)
        self.search_worker.finished.connect(self.update_results)
        self.search_worker.start()

    def on_enter_pressed(self):
        text = self.searchBar.text().strip()
        if not text:
            return

        # Check for /summary command
        if text == "/summary":
            self.searchBar.setEnabled(False)
            self.resultList.clear()
            self.resultList.hide()
            self.resize_window_compact()

            self.summary_worker = SummaryWorker(self.engine)
            self.summary_worker.finished.connect(self.show_summary)
            self.summary_worker.start()
            return

        # Show busy state
        self.searchBar.setEnabled(False)
        self.searchBar.setPlaceholderText("Memorizing...")

        # Clear previous results immediately
        self.resultList.clear()
        self.resultList.hide()
        self.resize_window_compact()

        # Start Save Worker
        self.save_worker = SaveWorker(self.engine, text)
        self.save_worker.saved.connect(self.on_saved)
        self.save_worker.finished.connect(self.on_save_finished)
        self.save_worker.start()

    def on_saved(self, uid):
        # Could show a toast or indicator
        pass

    def on_save_finished(self, results):
        self.searchBar.setEnabled(True)
        self.searchBar.setPlaceholderText("Lateral thought...")
        self.searchBar.setText("") # Clear input
        self.searchBar.setFocus()

        # Update Stats
        stats = self.engine.get_memory_stats()
        self.memLabel.setText(f"Memory: {stats['count']} thoughts ({stats.get('size_mb', 0)} MB)")
        self.batteryBar.setValue(stats['percentage'])

        self.update_results(results)

    def update_results(self, results):
        self.resultList.clear()

        if not results:
            self.resultList.hide()
            self.resize_window_compact()
            return

        # Populate list
        self.resultList.show()
        for res in results:
            item_widget = ResultItem(res['text'], res['timestamp'], res['score'])

            item = QListWidgetItem(self.resultList)
            item.setSizeHint(QSize(self.resultList.width(), 80))

            self.resultList.addItem(item)
            self.resultList.setItemWidget(item, item_widget)

        # Resize window to fit results
        self.resize_window_expanded(len(results))

    def resize_window_compact(self):
        self.resize(620, 85)

    def resize_window_expanded(self, num_results):
        total_h = 85 + (80 * num_results) + 20
        self.resize(620, total_h)

    def show_summary(self, summary_data):
        self.searchBar.setEnabled(True)
        self.searchBar.setFocus()
        self.resultList.clear()

        if not summary_data:
            return

        self.resultList.show()

        # Sort by count (descending)
        sorted_cats = sorted(summary_data.items(), key=lambda x: x[1], reverse=True)

        for cat, count in sorted_cats:
            if count == 0:
                continue
            item_widget = CategoryItem(cat, count)

            item = QListWidgetItem(self.resultList)
            item.setSizeHint(QSize(self.resultList.width(), 60))

            self.resultList.addItem(item)
            self.resultList.setItemWidget(item, item_widget)

        self.resize_window_expanded(len(sorted_cats))

    def on_item_clicked(self, item):
        widget = self.resultList.itemWidget(item)
        if isinstance(widget, CategoryItem):
            # Retrieve thoughts for this category
            cat = widget.category_name

            self.searchBar.setText(f"#{cat}") # Update UI context
            self.searchBar.setEnabled(False)

            self.resultList.clear() # Clear summary list

            self.category_worker = CategoryWorker(self.engine, cat)
            self.category_worker.finished.connect(self.show_category_results)
            self.category_worker.start()

    def show_category_results(self, results):
        self.searchBar.setEnabled(True)
        self.resultList.clear()

        if not results:
            self.resultList.hide()
            self.resize_window_compact()
            return

        # Populate list with thoughts
        self.resultList.show()
        for res in results:
            item_widget = ResultItem(res['text'], res['timestamp'], res['score'])

            item = QListWidgetItem(self.resultList)
            item.setSizeHint(QSize(self.resultList.width(), 80))

            self.resultList.addItem(item)
            self.resultList.setItemWidget(item, item_widget)

        self.resize_window_expanded(len(results))

if __name__ == '__main__':
    # High DPI scaling
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

    app = QApplication(sys.argv)
    # Force Dark Theme
    setTheme(Theme.DARK)

    # Pre-load engine
    print("----------------------------------------------------------------")
    print("   LATERAL NATIVE - LOADING BRAIN ENGINE (Please Wait...)")
    print("----------------------------------------------------------------")

    try:
        engine = LateralEngine()
    except Exception as e:
        print(f"Error loading engine: {e}")
        sys.exit(1)

    w = LateralApp(engine)
    w.show()

    sys.exit(app.exec())
