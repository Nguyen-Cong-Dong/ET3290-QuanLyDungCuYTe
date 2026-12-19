"""Fit top-level windows to the usable area in Qt logical pixels."""
from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QApplication, QScrollArea, QVBoxLayout, QWidget


def _available_geometry(widget):
    parent = widget.parentWidget()
    screen = parent.screen() if parent is not None else None
    screen = screen or widget.screen() or QApplication.primaryScreen()
    return screen.availableGeometry() if screen is not None else None


def _fit(widget, preferred_width, preferred_height, *, center=False):
    available = _available_geometry(widget)
    if available is None or not available.isValid():
        return

    # The real frame depends on the platform and may only be known after show.
    frame = widget.frameGeometry()
    margin_width = max(32, frame.width() - widget.width())
    margin_height = max(56, frame.height() - widget.height())
    widget.resize(
        min(preferred_width, max(480, available.width() - margin_width)),
        min(preferred_height, max(360, available.height() - margin_height)),
    )
    frame = widget.frameGeometry()
    if center:
        frame.moveCenter(available.center())
    widget.move(
        max(available.left(), min(frame.left(), available.right() - frame.width() + 1)),
        max(available.top(), min(frame.top(), available.bottom() - frame.height() + 1)),
    )


class _FitOnFirstShow(QObject):
    def __init__(self, widget, width, height):
        super().__init__(widget)
        self.widget = widget
        self.width = width
        self.height = height
        widget.installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Show:
            watched.removeEventFilter(self)
            # Let the platform settle the frame and parent-relative position first.
            QTimer.singleShot(0, watched, self.fit)
        return False

    def fit(self):
        if self.widget.isVisible() and not (self.widget.isMaximized() or self.widget.isFullScreen()):
            _fit(self.widget, min(self.width, self.widget.width()), min(self.height, self.widget.height()))
        self.deleteLater()


def fit_window(widget, preferred_width, preferred_height, *, allow_maximize=False):
    if allow_maximize:
        widget.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint)
    _fit(widget, preferred_width, preferred_height, center=True)
    _FitOnFirstShow(widget, preferred_width, preferred_height)


def scroll_body(outer_layout):
    """Add a scrolling body between the fixed elements of a vertical layout."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    content = QWidget()
    body = QVBoxLayout(content)
    scroll.setWidget(content)
    outer_layout.addWidget(scroll, 1)
    return body
