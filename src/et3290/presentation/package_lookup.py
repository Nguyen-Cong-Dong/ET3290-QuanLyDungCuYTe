from pathlib import Path
from itertools import groupby

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from et3290.application.receiving import local_iso
from et3290.presentation.package_qr import qr_image, read_package_qr


def display_time(value):
    normalized = local_iso(value)
    return normalized.replace("T", " ") if normalized else "—"


def describe_package(result):
    package = result["package"]
    lifecycle = {"GO-01": "Mã đang hoạt động", "GO-02": "Mã đã kết thúc"}
    lines = [
        f'{package["MaGoi"]} · {lifecycle[package["TrangThaiGO"]]}',
        f'Phiếu nhận {package["MaPhieu"]} · {package["TenKhoaLucLap"]}',
        f'Đóng gói lúc {display_time(package["MocDongGoi"])}',
        "", "Nguồn và thành phần",
    ]
    for allocation in result["allocations"]:
        unit = "bộ" if allocation["DonVi"] == "BO" else "chiếc"
        lines.append(f'• {allocation["TenLoaiLucDong"]}: {allocation["SoLuong"]} {unit}'
                     f' · dòng nguồn {allocation["DongId"]}')
        for component in allocation["components"]:
            lines.append(f'   {component["TenLoaiLucDong"]}: {component["SoLuong"]} chiếc')
    keeping = result["keeping"]
    lines += ["", "Lưu giữ hiện hành"]
    if keeping:
        lines += [f'Vị trí đã ghi: {keeping["ViTri"]}',
                  f'Hạn dùng đã ghi: {display_time(keeping["HanDung"])}']
    else:
        lines.append("Chưa ghi nhận lưu giữ hiện hành.")

    history = result["history"]
    if history is None:
        return "\n".join(lines)
    lines += ["", "Chuỗi mã: " + " → ".join(history["chain"]), "", "Lần xử lý và chất lượng"]
    grades = {"CL-02": "Đạt", "CL-03": "Không đạt"}
    stages = {"LX-01": "Đang ghi hồ sơ", "LX-02": "Chờ đánh giá", "LX-03": "Đã đánh giá"}
    for (number, cycle, stage), assessments in groupby(
            history["runs"], key=lambda row: (row["SoLan"], row["MaChuTrinh"], row["TrangThaiLX"])):
        lines.append(f'• Lần {number} · {cycle} · {stages[stage]}')
        for row in assessments:
            if row["KetLuan"]:
                basis = "hiệu lực" if row["HieuLuc"] else "lịch sử"
                lines.append(f'   {grades[row["KetLuan"]]} ({basis}) · {row["NguoiXacNhan"]}'
                             f' · {display_time(row["MocXacNhan"])}')
    if not history["runs"]:
        lines.append("Chưa có lần xử lý.")
    lines += ["", "Lượt giao và nhận lại"]
    for row in history["deliveries"]:
        lines.append(f'• Lần {row["SoLan"]} · {row["MaDot"]} · Giao {display_time(row["MocGiao"])}')
        lines.append(f'   {row["NguoiGiao"]} → {row["NguoiNhan"]}')
        if row["MocGiao"] != row["MocGiaoGoc"]:
            lines.append(f'   Mốc giao đã ghi ban đầu: {display_time(row["MocGiaoGoc"])}')
        if row["MocNhanLai"]:
            lines.append(f'   Nhận lại {display_time(row["MocNhanLai"])} · {row["NguoiTra"]} → {row["NguoiNhanLai"]}')
    if not history["deliveries"]:
        lines.append("Chưa có lượt thực nhận.")
    return "\n".join(lines)


class PackageLookupPage(QWidget):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.result_code = None
        self.image = None
        layout = QVBoxLayout(self)
        self.code = QLineEdit()
        self.code.setPlaceholderText("Mã gói, ví dụ GO-19")
        search = QPushButton("Tra cứu / Làm mới")
        image = QPushButton("Mở ảnh QR")
        search.clicked.connect(self.lookup)
        self.code.returnPressed.connect(self.lookup)
        image.clicked.connect(self.open_image)
        self.code.textChanged.connect(self.clear_result)
        inputs = QHBoxLayout()
        for control in (self.code, search, image):
            inputs.addWidget(control)
        layout.addLayout(inputs)
        self.details = QPlainTextEdit(readOnly=True)
        layout.addWidget(self.details, 1)
        self.links = QComboBox()
        self.links.setAccessibleName("Mã liên kết trong chuỗi")
        self.open_link = QPushButton("Tra mã liên kết")
        self.open_link.clicked.connect(self.lookup_link)
        self.preview = QLabel()
        self.preview.setAccessibleName("Ảnh QR của gói hiện tại")
        self.save_button = QPushButton("Lưu ảnh QR PNG")
        self.save_button.clicked.connect(self.save_image)
        options = QHBoxLayout()
        for control in (self.links, self.open_link, self.preview, self.save_button):
            options.addWidget(control)
        options.addStretch()
        layout.addLayout(options)
        self.clear_result()

    def clear_result(self):
        self.result_code = None
        self.image = None
        self.details.clear()
        self.links.clear()
        self.links.setEnabled(False)
        self.open_link.setEnabled(False)
        self.preview.clear()
        self.preview.hide()
        self.save_button.setEnabled(False)

    def lookup(self, *, path=None):
        if self.window._thread is not None:
            return
        self.clear_result()
        session = self.window.session
        value = self.code.text()
        service = self.window.services.package_lookup

        def read():
            result = service.get(session, value if path is None else read_package_qr(path))
            return result, qr_image(result["package"]["MaGoi"])

        self.window.run_job(read, self.loaded)

    def loaded(self, outcome):
        result, image = outcome
        code = result["package"]["MaGoi"]
        self.code.setText(code)
        self.details.setPlainText(describe_package(result))
        self.result_code = code
        self.image = image
        self.preview.setPixmap(QPixmap.fromImage(image).scaled(
            116, 116, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation))
        self.preview.show()
        self.save_button.setEnabled(True)
        if result["history"]:
            self.links.addItems([link for link in result["history"]["chain"] if link != code])
        self.links.setEnabled(self.links.count() > 0)
        self.open_link.setEnabled(self.links.count() > 0)
        self.window.statusBar().showMessage(f"Đã tải hồ sơ {code}.")

    def lookup_link(self):
        if self.links.currentText():
            self.code.setText(self.links.currentText())
            self.lookup()

    def open_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "Mở ảnh mã QR", "", "Ảnh (*.png *.jpg *.jpeg)")
        if path:
            self.code.clear()
            self.lookup(path=path)

    def save_image(self):
        if self.image is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Lưu ảnh mã QR", f"{self.result_code}.png", "PNG (*.png)")
        if not path:
            return
        if Path(path).suffix.lower() != ".png":
            path += ".png"
        if not self.image.save(path, "PNG"):
            QMessageBox.warning(self, "Lưu ảnh QR", "Không ghi được ảnh ở đường dẫn đã chọn.")
