from collections.abc import Callable

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

from et3290.application.health import CheckDatabase
from et3290.domain.errors import ConfigurationError, DatabasePolicyError
from et3290.presentation.window_layout import fit_window


class HealthWorker(QObject):
    succeeded = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, build_check: Callable[[], CheckDatabase]):
        super().__init__()
        self.build_check = build_check

    @Slot()
    def run(self):
        try:
            self.succeeded.emit(self.build_check().execute())
        except (ConfigurationError, DatabasePolicyError) as exc:
            self.failed.emit(str(exc))
        except Exception:
            self.failed.emit("Chưa kết nối được CSDL. Kiểm tra dịch vụ, cấu hình, chứng chỉ và quyền tài khoản Windows.")
        finally:
            self.finished.emit()


class MainWindow(QMainWindow):
    def __init__(self, build_check: Callable[[], CheckDatabase]):
        super().__init__()
        self.build_check = build_check
        self.thread = None
        self.worker = None
        self.setWindowTitle("ET3290 — Quản lý dụng cụ y tế")
        fit_window(self, 820, 360)
        widget = QWidget()
        layout = QVBoxLayout(widget)
        title = QLabel("Quản lý dụng cụ y tế")
        title.setStyleSheet("font-size: 22px; font-weight: bold")
        layout.addWidget(title)
        layout.addWidget(QLabel("Đang chuẩn bị ứng dụng. Các chức năng đăng nhập và tiếp nhận sẽ được bổ sung ở đợt sau."))
        self.status = QLabel("Chưa kiểm tra kết nối cơ sở dữ liệu.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.check_button = QPushButton("Kiểm tra kết nối")
        self.check_button.clicked.connect(self.start_check)
        layout.addWidget(self.check_button)
        layout.addStretch()
        self.setCentralWidget(widget)

    @Slot()
    def start_check(self):
        if self.thread is not None:
            return
        self.check_button.setEnabled(False)
        self.status.setText("Đang kiểm tra kết nối…")
        self.thread = QThread(self)
        self.worker = HealthWorker(self.build_check)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.succeeded.connect(self.on_success)
        self.worker.failed.connect(self.status.setText)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.on_finished)
        self.thread.finished.connect(self.thread.deleteLater)
        self.thread.start()

    @Slot(object)
    def on_success(self, result):
        self.status.setText(f"Đã kết nối CSDL {result.database}; {result.migration_count} bản cập nhật cấu trúc đã áp dụng.")

    @Slot()
    def on_finished(self):
        # finished có thể được phát trước khi dọn TLS của luồng hoàn tất.
        # Giữ wrapper đến lúc join, rồi mới cho phép đóng/tạo tác vụ tiếp.
        self.thread.wait()
        self.thread = None
        self.worker = None
        self.check_button.setEnabled(True)

    def closeEvent(self, event):
        if self.thread is not None:
            self.status.setText("Đang kiểm tra kết nối; vui lòng chờ trước khi đóng cửa sổ.")
            event.ignore()
        else:
            event.accept()
