from copy import deepcopy
from datetime import datetime,timedelta,timezone

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QCheckBox,QComboBox,QDialog,QDialogButtonBox,QFormLayout,
    QHBoxLayout,QLabel,QLineEdit,QListWidget,QListWidgetItem,QMenu,QMessageBox,QPlainTextEdit,
    QPushButton,QScrollArea,QSpinBox,QStyle,QVBoxLayout,QWidget)

from et3290.domain.errors import BusinessError
from et3290.domain.receipt import DraftLine,InspectionLine,SetInspection
from et3290.presentation.models import UNIT_NAMES
from et3290.presentation import presets
from et3290.presentation.window_layout import fit_window


def number(value):
    value=value.strip()
    if not value:return None
    try:
        if not value.isdecimal():raise ValueError()
        return int(value)
    except ValueError:raise BusinessError("Số lượng phải là số nguyên không âm; để trống nghĩa là chưa ghi.") from None


class TimeInput(QLineEdit):
    ZONE = timezone(timedelta(hours=7))
    FORMAT = "%d/%m/%Y %H:%M:%S"

    def __init__(self,value=None,parent=None,*,show_now=True):
        super().__init__(parent)
        self.setPlaceholderText("dd/MM/yyyy HH:mm:ss — để trống nếu chưa biết")
        if value:
            value=datetime.fromisoformat(value.replace("Z","+00:00")) if isinstance(value,str) else value
            self.setText(value.astimezone(self.ZONE).strftime(self.FORMAT))
        self.now_action = None
        if show_now:
            icon = QPixmap(18, 18)
            icon.fill(Qt.GlobalColor.transparent)
            with QPainter(icon) as painter:
                painter.setFont(QFont("Segoe UI Emoji", 10))
                painter.drawText(icon.rect(), Qt.AlignmentFlag.AlignCenter, "🕒")
            self.now_action = self.addAction(QIcon(icon), QLineEdit.ActionPosition.TrailingPosition)
            self.now_action.setObjectName("currentTime")
            self.now_action.setText("Lấy giờ hiện tại UTC+07:00")
            self.now_action.setToolTip(self.now_action.text())
            self.now_action.triggered.connect(self.set_current_time)
        self.expiry_action = None

    def set_current_time(self):
        if presets.editable(self):
            self.setText(datetime.now(self.ZONE).strftime(self.FORMAT))

    def add_expiry_options(self, anchor):
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_ArrowDown)
        self.expiry_action = self.addAction(icon, QLineEdit.ActionPosition.TrailingPosition)
        self.expiry_action.setObjectName("expiryPresets")
        self.expiry_action.setText("Chọn khoảng hạn dùng mô phỏng")
        self.expiry_action.setToolTip(self.expiry_action.text())
        menu = QMenu(self)
        for days in (7, 14, 30):
            menu.addAction(f"+{days} ngày").triggered.connect(
                lambda checked=False, days=days: self.apply_expiry(anchor, days)
            )

        def show_menu():
            if presets.editable(self):
                menu.popup(self.mapToGlobal(self.rect().bottomLeft()))

        self.expiry_action.triggered.connect(show_menu)
        self.expiry_action.setEnabled(presets.editable(self))

    def apply_expiry(self, anchor, days):
        if not presets.editable(self):
            return
        try:
            value = anchor.value()
            start = datetime.fromisoformat(value) if value else datetime.now(self.ZONE)
            expiry = start + timedelta(days=days)
        except (BusinessError, OverflowError):
            QMessageBox.warning(self, "Cần kiểm tra dữ liệu", "Mốc lưu giữ không hợp lệ để tính hạn dùng.")
            return
        self.setText(expiry.strftime(self.FORMAT))

    def event(self, event):
        if event.type() in (QEvent.Type.ReadOnlyChange, QEvent.Type.EnabledChange):
            for action in (getattr(self, "now_action", None), getattr(self, "expiry_action", None)):
                if action is not None:
                    action.setEnabled(presets.editable(self))
        return super().event(event)

    def value(self):
        if not self.text().strip():return None
        try:return datetime.strptime(self.text().strip(),self.FORMAT).replace(tzinfo=self.ZONE).isoformat()
        except ValueError:raise BusinessError("Nhập ngày giờ theo dd/MM/yyyy HH:mm:ss (UTC+07:00), hoặc để trống nếu chưa biết.") from None


class FormDialog(QDialog):
    def __init__(self,title,parent=None):
        super().__init__(parent)
        self.setWindowTitle(title);fit_window(self, 580, 420, allow_maximize=True)
        self.root=QVBoxLayout(self);scroll=QScrollArea();scroll.setWidgetResizable(True)
        content=QWidget();self.form=QFormLayout(content);scroll.setWidget(content);self.root.addWidget(scroll)
        self.result_data=None
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Đồng ý")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Hủy")
        buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject)
        self.root.addWidget(buttons)

    def extract(self):return {}

    def accept(self):
        try:self.result_data=self.extract()
        except BusinessError as exc:
            QMessageBox.warning(self,"Cần kiểm tra dữ liệu",str(exc));return
        super().accept()


class DraftLineDialog(FormDialog):
    def __init__(self,types,line=None,parent=None):
        super().__init__("Dòng kê khai",parent)
        self.line=line or DraftLine(None,None)
        self.kind=QComboBox();self.kind.addItem("Chưa chọn",None)
        for t in types:
            if t["ConSuDung"] or t["LoaiId"]==self.line.type_id:
                self.kind.addItem(f"{t['MaLoai']} — {t['TenLoai']} ({UNIT_NAMES[t['DonVi']]})",t["LoaiId"])
        self.kind.setCurrentIndex(max(0,self.kind.findData(self.line.type_id)))
        self.amount=QLineEdit("" if self.line.amount is None else str(self.line.amount))
        self.note=QLineEdit(self.line.note)
        presets.attach_presets(self.note, presets.NORMAL_NOTES)
        self.form.addRow("Dụng cụ / bộ",self.kind);self.form.addRow("Số lượng",self.amount);self.form.addRow("Ghi chú",self.note)

    def extract(self):return DraftLine(self.kind.currentData(),number(self.amount.text()),self.line.line_id,self.note.text())


class SetDetailsDialog(FormDialog):
    def __init__(self,count,definition,sets,parent=None):
        super().__init__("Kiểm thành phần riêng từng bộ",parent)
        self.count=count;self.definition=definition
        self.sets={s.number:deepcopy(s) for s in sets if 1<=s.number<=count}
        self.current=1;self.loading=False;self.changed=False
        self.selector=QSpinBox();self.selector.setRange(1,count)
        self.form.addRow("Bộ thứ (trong dòng nhận)",self.selector)
        self.inputs={}
        for c in definition["components"]:
            edit=QLineEdit();edit.setPlaceholderText("Chưa kiểm")
            edit.textChanged.connect(self.mark_changed)
            self.inputs[c["LoaiDungCuId"]]=edit
            self.form.addRow(f"{c['TenLoai']} — định mức {c['SoLuong']} chiếc",edit)
        self.wrong=QCheckBox("Có sai quy cách khác dù số lượng đủ")
        self.note=QLineEdit()
        presets.attach_presets(self.note, presets.NORMAL_NOTES + presets.INSPECTION_CONDITIONS)
        self.form.addRow(self.wrong);self.form.addRow("Ghi chú bộ này",self.note)
        self.indicator=QLabel();self.form.addRow(self.indicator)
        self.form.addRow(QLabel("Không lấy thành phần bộ này bù cho bộ khác.\nChi tiết mới chỉ ở bản đang nhập; bấm Lưu kết quả tại phiếu để ghi CSDL."))
        save=QPushButton("Ghi bộ đang xem vào bản nhập");save.clicked.connect(self.save_current)
        self.form.addRow(save)
        self.wrong.toggled.connect(self.mark_changed);self.note.textChanged.connect(self.mark_changed)
        self.selector.valueChanged.connect(self.switch);self.load_current()

    def mark_changed(self,*args):
        if not self.loading:self.changed=True

    def load_current(self):
        self.loading=True;item=self.sets.get(self.current)
        for key,edit in self.inputs.items():edit.setText(str(item.components[key]) if item and item.components.get(key) is not None else "")
        self.wrong.setChecked(item.wrong_spec if item else False);self.note.setText(item.note if item else "")
        self.indicator.setText(f"Đã ghi {len(self.sets)}/{self.count} bộ trong bản nhập.")
        self.loading=False;self.changed=False

    def store_current(self):
        values={key:number(edit.text()) for key,edit in self.inputs.items()}
        if any(v is None for v in values.values()):raise BusinessError("Cần nhập số thực kiểm từng thành phần; số 0 phải được nhập rõ.")
        self.sets[self.current]=SetInspection(self.current,values,self.wrong.isChecked(),self.note.text())
        self.changed=False

    def save_current(self):
        try:self.store_current();self.indicator.setText(f"Đã ghi {len(self.sets)}/{self.count} bộ trong bản nhập.")
        except BusinessError as exc:QMessageBox.warning(self,"Chưa ghi bộ",str(exc))

    def switch(self,target):
        if self.loading:return
        if self.changed:
            result=QMessageBox.question(self,"Chi tiết chưa ghi","Ghi chi tiết bộ đang xem vào bản nhập trước khi chuyển?",QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel)
            if result==QMessageBox.StandardButton.Save:
                try:self.store_current()
                except BusinessError as exc:
                    QMessageBox.warning(self,"Chưa ghi bộ",str(exc));result=QMessageBox.StandardButton.Cancel
            if result==QMessageBox.StandardButton.Cancel:
                self.selector.blockSignals(True);self.selector.setValue(self.current);self.selector.blockSignals(False);return
        self.current=target;self.load_current()

    def extract(self):
        if self.changed:self.store_current()
        if len(self.sets)!=self.count:raise BusinessError("Chưa kiểm đủ từng bộ. Có thể Hủy để quay lại và giữ bản nhập trước khi mở hộp thoại.")
        return [self.sets[i] for i in sorted(self.sets)]


class InspectionDialog(FormDialog):
    def __init__(self,declared,line,definitions,parent=None):
        super().__init__("Kiểm nhận — "+declared["TenLoaiLucKhai"],parent)
        self.declared=declared;self.line=deepcopy(line)
        self.definitions={d["DinhMucId"]:d for d in definitions if d["LoaiBoId"]==declared["LoaiId"]}
        self.counted=QLineEdit("" if line.counted is None else str(line.counted))
        self.accepted=QLineEdit("" if line.accepted is None else str(line.accepted))
        self.returned=QLineEdit("" if line.returned is None else str(line.returned))
        self.reason=QLineEdit(line.reason);self.condition=QLineEdit(line.condition)
        self.at=TimeInput(line.received_at);self.delivered=QLineEdit(line.delivered_by);self.received=QLineEdit(line.received_by)
        self.form.addRow("Khoa kê khai",QLabel(f"{declared['SoLuong']} {UNIT_NAMES[declared['DonVi']]} — chỉ đọc"))
        for label,edit in (("Số thực kiểm",self.counted),("Số nhận hợp lệ",self.accepted),("Số trả",self.returned),
                            ("Lý do trả",self.reason),("Tình trạng",self.condition),("Giờ giao nhận thực tế (UTC+07:00)",self.at),
                            ("Người giao thực tế",self.delivered),("Người nhận thực tế",self.received)):
            self.form.addRow(label,edit)
        self.definition=QComboBox();self.definition_reason=QLineEdit(line.definition_reason)
        presets.attach_presets(self.delivered, presets.STAFF_CLINICAL)
        presets.attach_presets(self.received, presets.STAFF_KSNK_INTAKE_WASH)
        presets.attach_presets(self.condition, presets.INSPECTION_CONDITIONS)
        presets.attach_presets(self.reason, presets.RETURN_REASONS_RECEIPT)
        presets.attach_presets(self.definition_reason, presets.AMEND_REASONS)
        if declared["DonVi"]=="BO":
            for d in self.definitions.values():self.definition.addItem(f"Bản định mức {d['SoPhienBan']} — {d['CanCu']}",d["DinhMucId"])
            self.definition.setCurrentIndex(max(0,self.definition.findData(line.definition_id or declared["DinhMucLucGuiId"])))
            self.form.addRow("Căn cứ áp dụng",self.definition);self.form.addRow("Căn cứ nếu đổi định mức",self.definition_reason)
            button=QPushButton("Kiểm thành phần từng bộ…");button.clicked.connect(self.edit_sets);self.form.addRow(button)
            self.accepted.setReadOnly(True);self.returned.setReadOnly(True)
            self.counted.textChanged.connect(self.count_changed)
        self.form.addRow(QLabel("Ô trống là chưa kiểm, khác với số 0. Không lấy giờ lưu thay giờ thực tế."))

    def count_changed(self,value):
        if not value.strip():
            self.accepted.clear();self.returned.clear();self.line.sets=[]
        elif value.strip().isdecimal() and int(value)==0:
            self.accepted.setText("0");self.returned.setText("0");self.line.sets=[]
        else:
            self.accepted.clear();self.returned.clear()

    def edit_sets(self):
        try:
            count=number(self.counted.text())
            if count is None or count<=0:raise BusinessError("Nhập số bộ thực kiểm lớn hơn 0 trước khi mở chi tiết.")
            definition=self.definitions.get(self.definition.currentData())
            if not definition:raise BusinessError("Chưa có căn cứ định mức.")
            dialog=SetDetailsDialog(count,definition,self.line.sets,self)
            if dialog.exec()==QDialog.DialogCode.Accepted:
                self.line.sets=dialog.result_data
                expected={c["LoaiDungCuId"]:c["SoLuong"] for c in definition["components"]}
                good=sum(not s.wrong_spec and s.components==expected for s in self.line.sets)
                self.accepted.setText(str(good));self.returned.setText(str(count-good))
        except BusinessError as exc:QMessageBox.warning(self,"Chưa mở chi tiết",str(exc))

    def extract(self):
        return InspectionLine(self.line.line_id,number(self.counted.text()),number(self.accepted.text()),number(self.returned.text()),
              self.reason.text(),self.condition.text(),self.at.value(),self.delivered.text(),self.received.text(),self.line.sets,
              self.definition.currentData() if self.declared["DonVi"]=="BO" else None,self.definition_reason.text())


class SignatureDialog(FormDialog):
    def __init__(self,version,parent=None,signatures=None):
        super().__init__(f"Căn cứ ký giấy — nội dung nhận bản {version}",parent)
        self.side=QComboBox();self.side.addItem("Bên giao — khoa","GIAO_KHOA");self.side.addItem("Bên nhận — KSNK","NHAN_KSNK")
        self.name=QLineEdit();self.paper=QLineEdit();self.at=TimeInput();self.signed=QCheckBox("Đã đối chiếu giấy: người này thực tế đã ký cho nội dung đang xét")
        self.previous=QComboBox();self.previous.addItem("Thêm căn cứ mới",None);self.signatures=signatures or []
        for s in self.signatures:self.previous.addItem(f"Sửa căn cứ: {s['TenNguoiKy']} — {s['ThamChieuGiay']}",s["CanCuKyId"])
        self.correction_reason=QLineEdit();self.form.addRow("Ý định ghi",self.previous)
        names = presets.attach_presets(
            self.name, lambda: presets.STAFF_CLINICAL if self.side.currentData() == "GIAO_KHOA"
            else presets.STAFF_KSNK_INTAKE_WASH
        )
        self.side.currentIndexChanged.connect(names.refresh)
        presets.attach_presets(self.paper, presets.PAPER_REFS_RECEIPT)
        presets.attach_presets(self.correction_reason, presets.AMEND_REASONS)
        for label,field in (("Bên ký",self.side),("Người ký thực tế",self.name),("Tham chiếu giấy",self.paper),("Giờ ký nếu biết (UTC+07:00)",self.at)):self.form.addRow(label,field)
        self.form.addRow(self.signed)
        self.form.addRow("Lý do nếu sửa căn cứ đã ghi",self.correction_reason)
        self.previous.currentIndexChanged.connect(self.select_previous)

    def select_previous(self):
        selected=next((s for s in self.signatures if s["CanCuKyId"]==self.previous.currentData()),None)
        if selected:
            self.side.setCurrentIndex(self.side.findData(selected["BenKy"]));self.name.setText(selected["TenNguoiKy"]);self.paper.setText(selected["ThamChieuGiay"])
        self.signed.setChecked(False)

    def extract(self):
        if not self.signed.isChecked():raise BusinessError("Không ghi đã ký nếu chưa đối chiếu việc ký thực tế.")
        return {"side":self.side.currentData(),"name":self.name.text(),"paper":self.paper.text(),"signed_at":self.at.value(),"actually_signed":True,"previous_signature_id":self.previous.currentData(),"reason":self.correction_reason.text()}


class ReportDialog(FormDialog):
    def __init__(self,declared,parent=None):
        super().__init__("Hồ sơ biên bản thiếu / sai quy cách",parent)
        self.nature=QComboBox();self.nature.addItem("Thiếu thực tế","THIEU_THUC_TE");self.nature.addItem("Sai quy cách","SAI_QUY_CACH")
        self.place=QLineEdit();self.description=QPlainTextEdit();self.detected=TimeInput();self.transferred=TimeInput()
        presets.attach_presets(self.place, presets.REPORT_PLACES)
        self.lines=QListWidget()
        for d in declared:
            item=QListWidgetItem(d["TenLoaiLucKhai"]);item.setData(Qt.ItemDataRole.UserRole,d["DongId"]);item.setCheckState(Qt.CheckState.Unchecked);self.lines.addItem(item)
        for label,field in (("Tình huống thực tế",self.nature),("Địa điểm phát hiện",self.place),("Nội dung",self.description),
                           ("Giờ phát hiện (UTC+07:00)",self.detected),("Giờ chuyển Điều dưỡng trưởng nếu đã chuyển",self.transferred),("Dòng liên quan",self.lines)):self.form.addRow(label,field)
        self.form.addRow(QLabel("Hồ sơ ghi nhận để đối chiếu, không tự tạo chữ ký hoặc thay mẫu giấy bệnh viện.\nKê khai nhầm đơn thuần không là thiếu thực tế."))
        self.paper=QLineEdit();self.form.addRow("Tham chiếu giấy biên bản nếu có",self.paper)
        presets.attach_presets(self.paper, presets.PAPER_REFS_RECEIPT)
        self.signers=[]
        for side,witness in (("Bên giao",False),("Bên nhận",False),("Người chứng kiến nếu có",True)):
            name=QLineEdit();signed=QCheckBox("Đã đối chiếu người này ký thực tế trên giấy")
            staff = presets.STAFF_CLINICAL if side == "Bên giao" else presets.STAFF_KSNK_INTAKE_WASH
            presets.attach_presets(name, presets.STAFF_CLINICAL + presets.STAFF_KSNK_INTAKE_WASH if witness else staff)
            self.form.addRow(side,name);self.form.addRow(signed);self.signers.append((side,witness,name,signed))

    def extract(self):
        signatures=[]
        for side,witness,name,signed in self.signers:
            if name.text().strip() or signed.isChecked():
                if not name.text().strip() or not signed.isChecked() or not self.paper.text().strip():
                    raise BusinessError("Căn cứ ký biên bản cần người ký, tham chiếu giấy và xác nhận ký thực tế; chưa có thì để trống.")
                signatures.append({"side":side,"name":name.text(),"witness":witness,"paper":self.paper.text()})
        return {"nature":self.nature.currentData(),"place":self.place.text(),"description":self.description.toPlainText(),
                "detected_at":self.detected.value(),"transferred_at":self.transferred.value(),
                "line_ids":[self.lines.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.lines.count()) if self.lines.item(i).checkState()==Qt.CheckState.Checked],"signatures":signatures}
