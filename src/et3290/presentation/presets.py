"""Gợi ý dữ liệu mô phỏng cho các trường nhập ở giao diện."""
from functools import partial

from PySide6.QtCore import QEvent, QObject, QPersistentModelIndex, QStringListModel, Qt
from PySide6.QtWidgets import QCompleter, QLineEdit, QMenu, QPushButton, QStyle


STAFF_CLINICAL = (
    "ĐD. Nguyễn Minh Anh (Khoa A)",
    "ĐD. Trần Thu Hà (Khoa A)",
    "ĐD. Lê Quốc Bảo (Khoa B)",
)
STAFF_KSNK_INTAKE_WASH = (
    "KTV. Phạm Văn Hùng (KSNK — Nhận & Rửa)",
    "KTV. Vũ Thị Lan (KSNK — Nhận & Rửa)",
    "KTV. Đặng Hoàng Nam (KSNK — Nhận & Rửa)",
)
STAFF_KSNK_PACK = (
    "KTV. Nguyễn Thị Mai (KSNK — Đóng gói)",
    "KTV. Bùi Đức Thành (KSNK — Đóng gói)",
)
STAFF_KSNK_STERILE_STORE = (
    "KTV. Trần Văn Dũng (KSNK — Tiệt khuẩn & Kho)",
    "KTV. Hoàng Thị Hương (KSNK — Tiệt khuẩn & Kho)",
    "KTV. Lê Minh Tuấn (KSNK — Tiệt khuẩn & Kho)",
)
STAFF_MACHINE_OWNER = (
    "KS. Nguyễn Quang Huy (Kỹ thuật thiết bị)",
    "KTV. Trần Văn Dũng (KSNK — Phụ trách máy)",
)
STORAGE_LOCATIONS = (
    "Kệ vô khuẩn A1 — Kho KSNK", "Kệ vô khuẩn A2 — Kho KSNK",
    "Kệ vô khuẩn B1 — Kho KSNK", "Tủ lưu giữ vô khuẩn T1 — Kho KSNK",
)
RETURN_LOCATIONS = (
    "Quầy tiếp nhận đồ trả lại — KSNK", "Kệ cách ly chờ xử lý lại — KSNK",
    "Khu vực kiểm đếm nhận lại — KSNK",
)
REPORT_PLACES = ("Quầy tiếp nhận dụng cụ bẩn — KSNK", "Khu vực bàn giao dụng cụ — KSNK")
WRAPPING_TYPES = (
    "Túi giấy-nhựa ép nhiệt 2 lớp", "Khay inox bọc vải không dệt 2 lớp",
    "Hộp tiệt khuẩn có khóa niêm phong",
)
EXPIRY_BASES = (
    "Quy định hạn dùng mô phỏng — túi giấy-nhựa ép nhiệt (30 ngày)",
    "Quy định hạn dùng mô phỏng — vải không dệt 2 lớp (14 ngày)",
    "Quy định hạn dùng mô phỏng — hộp kín có khóa (7 ngày)",
)
NORMAL_NOTES = (
    "Bình thường, đúng hiện trạng thực tế",
    "Đã kiểm tra đủ thông tin, không có bất thường",
)
TEMP_UNITS = ("°C", "C")
DURATION_UNITS = ("phút", "giây")
INSPECTION_CONDITIONS = (
    "Dụng cụ nguyên vẹn, đã sơ bộ", "Dụng cụ bẩn, còn nguyên hình dạng",
    "Thiếu thành phần so với định mức", "Hỏng / cong vênh không đủ điều kiện",
)
RETURN_REASONS_RECEIPT = (
    "Thiếu thành phần trong bộ", "Sai quy cách dụng cụ",
    "Hỏng / nứt vỡ không đủ điều kiện xử lý",
)
PAPER_REFS_RECEIPT = (
    "Phiếu giao nhận dụng cụ bẩn — bản giấy đối chiếu", "Sổ tiếp nhận dụng cụ KSNK",
)
PAPER_REFS_HANDOVER = (
    "Phiếu bàn giao dụng cụ vô khuẩn — bản giấy đối chiếu",
    "Sổ bàn giao KSNK – Khoa lâm sàng",
)
STAGE_RESULTS = {
    "LAM_SACH": ("Đã làm sạch đạt yêu cầu trực quan", "Đã rửa siêu âm và tráng sạch"),
    "KHU_KHUAN": ("Đã khử khuẩn đúng quy trình mô phỏng",),
    "LAM_KHO": ("Đã sấy khô hoàn toàn, không còn ẩm",),
}
STAGE_BASES = (
    "Sổ theo dõi công đoạn xử lý KSNK", "Bảng kiểm công đoạn xử lý mô phỏng",
    "Đã đối chiếu đủ 3 công đoạn Làm sạch – Khử khuẩn – Làm khô đúng trình tự",
)
STAGE_MISSING_ISSUES = ("Còn cặn bẩn, cần làm sạch lại", "Chưa khô hoàn toàn, cần sấy bổ sung")
PACKAGING_BASES = ("Bảng kiểm đóng gói KSNK", "Phiếu đối chiếu lượng và thành phần đóng gói")
SOURCE_RECONCILIATION_BASES = (
    "Đã đối chiếu bản nhận chính thức mới theo dòng nguồn, số lượng và căn cứ công đoạn liên quan",
)
RETURN_COMPONENT_NOTES = ("Đã kiểm đếm đủ số lượng bộ/chiếc theo thành phần gói gốc",)
RETURN_CONFIRMATION_BASES = (
    "Đã đối chiếu lượng phân bổ, thành phần thực nhận lại và hiện trạng bao gói",
)
MACHINE_INFOS = (
    "Nồi hấp tiệt khuẩn hơi nước 134°C (mô phỏng)", "Máy tiệt khuẩn hơi nước 2 cửa (mô phỏng)",
)
MACHINE_BASES = (
    "Kiểm định / hiệu chuẩn còn hạn (mô phỏng)", "Thử nghiệm Bowie-Dick đầu ngày đạt (mô phỏng)",
    "Tạm ngừng bảo trì kỹ thuật định kỳ",
)
CYCLE_BASES = ("Biểu đồ in từ máy tiệt khuẩn mô phỏng", "Nhật ký vận hành máy tiệt khuẩn KSNK")
MONITORING_ROW_PRESETS = {
    ("CO_HOC", None): ("Đạt thông số nhiệt độ, áp suất, thời gian", "Đồng hồ và biểu đồ máy"),
    ("HOA_HOC", None): ("Chỉ thị hóa học đổi màu chuẩn", "Băng / que chỉ thị hóa học"),
    ("SINH_HOC", "SH-02"): ("", "Mẻ dụng cụ thường không bắt buộc ống sinh học (mô phỏng)"),
    ("SINH_HOC", "SH-04"): ("Âm tính sau thời gian ủ mô phỏng", "Phiếu đọc ống chỉ thị sinh học"),
}
QUALITY_BASES = {
    "CL-02": "Đủ thông số vận hành, biểu đồ và chỉ thị Cơ–Hóa–Sinh theo hồ sơ",
    "CL-03": "Thông số hoặc chỉ thị chưa đạt / có bất thường cần xử lý lại",
    "DISMISS": "Giữ nguyên kết luận hiện hành, không áp dụng đề nghị sửa",
}
HANDOVER_REJECT_REASONS = (
    "Bao gói ẩm/rách khi kiểm nhận tại khoa", "Không đúng gói dụng cụ khoa đang yêu cầu",
)
INCIDENT_TEMPLATES = {
    "K": (
        "Phát hiện bao gói bị rách trước khi sử dụng tại khoa",
        "Dụng cụ trong gói có dấu hiệu hỏng/kẹt khớp, chưa sử dụng",
    ),
    "N": (
        "KSNK đã tiếp nhận phản ánh và đối chiếu hồ sơ lượt giao",
        "Đã kiểm tra lại hiện trạng gói dụng cụ theo phản ánh của khoa",
    ),
}
REPROCESSING_CONDITIONS = (
    "Gói đã mở bao gói, cần đóng gói lại một–một",
    "Bao gói còn nguyên nhưng quá hạn/không đạt, giữ mã xử lý lại",
    "Bao gói bị rách tại kho KSNK, cần đóng lại",
)
REPROCESSING_BASES = (
    "Căn cứ bản xác nhận nhận lại đã đối chiếu khớp",
    "Căn cứ kết luận Không đạt / hỏng bao gói tại KSNK",
)
PREPARATION_BASES = ("Đã hoàn tất đối chiếu 3 công đoạn và lượng mở đóng lại khớp",)
AMEND_REASONS = (
    "Bổ sung thông tin thực tế còn thiếu",
    "Hiệu chỉnh lỗi ghi chép hành chính theo giấy đối chiếu",
    "Cập nhật bản kiểm đếm bổ sung đủ thành phần",
)


def editable(edit):
    return edit.isEnabled() and not edit.isReadOnly()


class _LinePresets(QObject):
    def __init__(self, edit, items, tooltip):
        super().__init__(edit)
        self.edit = edit
        self.items = items
        self.model = QStringListModel(self)
        self.completer = QCompleter(self.model, self)
        self.completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        icon = edit.style().standardIcon(QStyle.StandardPixmap.SP_ArrowDown)
        self.action = edit.addAction(icon, QLineEdit.ActionPosition.TrailingPosition)
        self.action.setText(tooltip)
        self.action.setToolTip(tooltip)
        self.action.setObjectName("inputPresets")
        self.action.triggered.connect(self.show_menu)
        self.menu = QMenu(edit)
        self.menu.setObjectName("inputPresetsMenu")
        edit.installEventFilter(self)
        self.sync_state()
        self.refresh()

    def refresh(self):
        values = list(self.items() if callable(self.items) else self.items)
        if values != self.model.stringList():
            self.completer.popup().hide()
            self.model.setStringList(values)
        return values

    def sync_state(self):
        active = editable(self.edit)
        self.action.setEnabled(active)
        if not active:
            self.menu.hide()
            self.completer.popup().hide()
        self.edit.setCompleter(self.completer if active else None)

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.EnabledChange, QEvent.Type.ReadOnlyChange):
            self.sync_state()
        elif callable(self.items) and event.type() in (QEvent.Type.FocusIn, QEvent.Type.KeyPress):
            self.refresh()
        return False

    def apply(self, value):
        if editable(self.edit) and value in self.refresh():
            self.edit.setText(value)

    def show_menu(self):
        if not editable(self.edit):
            return
        self.menu.clear()
        for value in self.refresh():
            action = self.menu.addAction(value.replace("&", "&&"))
            action.triggered.connect(partial(self.apply, value))
        if self.menu.actions():
            self.menu.popup(self.edit.mapToGlobal(self.edit.rect().bottomLeft()))


def attach_presets(edit: QLineEdit, items, *, tooltip="Chọn đề xuất nhập nhanh (mô phỏng)"):
    return _LinePresets(edit, items, tooltip)


def attach_row_presets(layout, grid, options):
    """Each option is (label, column, text) for the current row."""
    button = QPushButton("Đề xuất cho dòng đang chọn")
    button.setToolTip("Chọn văn bản mô phỏng để điền vào dòng đang chọn")
    layout.addWidget(button)
    menu = QMenu(button)
    button.setMenu(menu)

    def target(row, column):
        item = grid.item(row, column)
        required = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsEditable
        if grid.isEnabled() and item is not None and item.flags() & required == required:
            return item
        return None

    def apply(index, option):
        if not index.isValid() or index.row() != grid.currentRow():
            return
        if option in options(index.row()):
            item = target(index.row(), index.column())
            if item is not None:
                item.setText(option[2])

    def populate():
        menu.clear()
        row = grid.currentRow()
        if row >= 0 and grid.isEnabled():
            for option in options(row):
                label, column, _ = option
                if target(row, column) is not None:
                    index = QPersistentModelIndex(grid.model().index(row, column))
                    menu.addAction(label.replace("&", "&&")).triggered.connect(partial(apply, index, option))
        if not menu.actions():
            menu.addAction("Chọn dòng có văn bản chỉnh sửa được").setEnabled(False)

    menu.aboutToShow.connect(populate)
    return button
