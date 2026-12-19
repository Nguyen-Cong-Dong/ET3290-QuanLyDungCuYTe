"""N ghi lưu giữ thực tế; điều kiện chọn giao luôn do dịch vụ đối chiếu."""
from functools import partial
from uuid import uuid4
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox,QPushButton,QHBoxLayout,QFormLayout,QLabel,QLineEdit,QTableWidget,QTableWidgetItem,QMessageBox
from et3290.presentation import presets
from et3290.presentation.cycles import WorkDialog
from et3290.presentation.dialogs import TimeInput
from et3290.domain.errors import BusinessError

POSITIONS={'CHUA_RO':'Chưa xác định','KSNK':'Còn tại KSNK','KHOA':'Đang tại khoa'}
WRAPPINGS={'CHUA_RO':'Chưa xác định','NGUYEN_VEN':'Nguyên vẹn','HONG':'Hỏng / rách / không nguyên vẹn'}


class KeepingContentDialog(WorkDialog):
    def __init__(self,window,parent,package_id):
        super().__init__(window,parent,'Lưu giữ và điều kiện chọn giao — ghi đúng thực tế')
        self.service=window.services.keeping;self.package_id=package_id;self.document=None
        self.summary=QLabel();self.summary.setWordWrap(True);self.summary.setTextFormat(Qt.TextFormat.PlainText);self.body.addWidget(self.summary)
        form=QFormLayout();self.body.addLayout(form)
        self.location=QLineEdit();self.position=QComboBox();self.wrapping=QComboBox()
        for code,label in POSITIONS.items():self.position.addItem(label,code)
        for code,label in WRAPPINGS.items():self.wrapping.addItem(label,code)
        self.expires=TimeInput(show_now=False);self.expiry_basis=QLineEdit();self.responsible=QLineEdit();self.at=TimeInput();self.note=QLineEdit();self.reason=QLineEdit()
        self.expires.add_expiry_options(self.at)
        presets.attach_presets(self.location, presets.STORAGE_LOCATIONS)
        presets.attach_presets(self.expiry_basis, presets.EXPIRY_BASES)
        presets.attach_presets(self.responsible, presets.STAFF_KSNK_STERILE_STORE)
        presets.attach_presets(self.note, presets.NORMAL_NOTES)
        presets.attach_presets(self.reason, presets.AMEND_REASONS)
        self.fields=[self.location,self.expires,self.expiry_basis,self.responsible,self.at,self.note,self.reason]
        for label,w in [('Vị trí lưu giữ thực tế',self.location),('Tình trạng vị trí',self.position),('Bao gói',self.wrapping),('Hết hạn (UTC+07:00), chưa biết để trống',self.expires),('Căn cứ hạn dùng',self.expiry_basis),('Người thực hiện thực tế',self.responsible),('Mốc thực tế nếu biết (UTC+07:00)',self.at),('Ghi chú thực tế',self.note),('Lý do bổ sung / sửa bản đã lưu',self.reason)]:form.addRow(label,w)
        self.issues=QLabel();self.issues.setWordWrap(True);self.issues.setTextFormat(Qt.TextFormat.PlainText);self.body.addWidget(self.issues)
        row=QHBoxLayout();self.save_button=QPushButton('Lưu thực tế');self.refresh_button=QPushButton('Làm mới / kiểm điều kiện')
        self.save_button.clicked.connect(self.save);self.refresh_button.clicked.connect(self.refresh);row.addWidget(self.save_button);row.addWidget(self.refresh_button);self.body.addLayout(row)
        self.history_grid=QTableWidget(0,7);self.history_grid.setHorizontalHeaderLabels(['Bản','Vị trí','Bao gói','Hạn dùng','Người thực hiện','Mốc thực tế','Lý do sửa']);self.body.addWidget(self.history_grid)
        for w in self.fields:w.textChanged.connect(self.changed)
        self.position.currentIndexChanged.connect(self.changed);self.wrapping.currentIndexChanged.connect(self.changed)
        self.writes=[*self.fields,self.position,self.wrapping,self.save_button];self.reads=[self.refresh_button];self.update_buttons()
        for w in self.writes:w.setEnabled(False)

    def load(self):self.job(partial(self.service.get,self.session,self.package_id),self.loaded)
    def loaded(self,data):
        self.loading=True;self.document=data;self.reload_required=False;n=data['content'];h=data['header']
        self.summary.setText(f"{h['MaGoi']} — phiếu {h['PhieuId']} — "+(f"bản lưu giữ {n['SoBan']}" if n else 'chưa có bản lưu giữ'))
        self.restore_fields();self.history_grid.setRowCount(0)
        for i,r in enumerate(data['history']):
            self.history_grid.insertRow(i)
            for j,v in enumerate([r['SoBan'],r['ViTri'],WRAPPINGS.get(r['BaoGoi'],r['BaoGoi']),r['HanDung'],r['NguoiThucHien'],r['MocThucTe'],r['LyDoSua']]):
                item=QTableWidgetItem(str(v) if v is not None else 'Chưa ghi');item.setFlags(Qt.ItemFlag.ItemIsEnabled);self.history_grid.setItem(i,j,item)
        self.history_grid.resizeColumnsToContents()
        blockers=data['issues'];self.issues.setText('Chưa đủ điều kiện chọn giao:\n• '+'\n• '.join(blockers) if blockers else 'Đủ điều kiện theo dữ liệu đã lưu tại thời điểm kiểm. Chưa phải sự kiện bàn giao.')
        self.status.setText('Thời điểm kiểm: '+str(data['checked_at'])+'. Lưu được thực tế thiếu căn cứ; không tự xác nhận chất lượng hoặc bàn giao.')
        self.loading=False;self.dirty=False;self.update_buttons()
    def restore_fields(self):
        n=self.document['content'] if self.document else None
        for w,key in [(self.location,'ViTri'),(self.expiry_basis,'CanCuHan'),(self.responsible,'NguoiThucHien'),(self.note,'GhiChu')]:w.setText(str(n.get(key) or '') if n else '')
        self.expires.setText(TimeInput(n['HanDung'] if n else None).text());self.at.setText(TimeInput(n['MocThucTe'] if n else None).text())
        self.position.setCurrentIndex(self.position.findData(n['TinhTrangViTri'] if n else 'CHUA_RO'));self.wrapping.setCurrentIndex(self.wrapping.findData(n['BaoGoi'] if n else 'CHUA_RO'));self.reason.clear()
    def clear_draft(self):
        self.loading=True;self.restore_fields();self.loading=False;self.dirty=False
    def refresh(self):
        if self.choose_leave():self.load()
    def save(self):
        if not self.document or self.busy or self.unknown or self.forbidden or self.reload_required:return
        try:expires=self.expires.value();at=self.at.value()
        except BusinessError as exc:self.leaving=False;QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        if self.document['content'] and not self.reason.text().strip():
            self.leaving=False;QMessageBox.warning(self,'Thiếu lý do','Bổ sung / sửa bản lưu giữ đã có cần lý do.');return
        self.job(partial(self.service.record,self.session,str(uuid4()),self.package_id,self.document['header']['PhienBan'],location=self.location.text(),position=self.position.currentData(),wrapping=self.wrapping.currentData(),expires=expires,expiry_basis=self.expiry_basis.text(),responsible=self.responsible.text(),at=at,note=self.note.text(),reason=self.reason.text()),self.saved)
    def saved(self,result):
        self.saved_result=result;self.dirty=False;self.unknown=None
        if self.leaving:self.accept();return
        self.reload_required=True;self.status.setText(result['message']);self.load()


class KeepingDialog(WorkDialog):
    def __init__(self,window):
        super().__init__(window,window,'Lưu giữ — gói trong phạm vi N được cấp')
        self.service=window.services.keeping;self.packages=QComboBox();self.body.addWidget(self.packages)
        row=QHBoxLayout();self.open_button=QPushButton('Xem / ghi lưu giữ');self.refresh_button=QPushButton('Làm mới danh sách')
        self.open_button.clicked.connect(self.open);self.refresh_button.clicked.connect(self.load);row.addWidget(self.open_button);row.addWidget(self.refresh_button);self.body.addLayout(row)
        self.reads=[self.packages,self.open_button,self.refresh_button];self.update_buttons()
    def load(self):self.job(partial(self.service.list_packages,self.session),self.loaded)
    def loaded(self,rows):
        self.packages.clear()
        for r in rows:self.packages.addItem(r['MaGoi']+' — phiếu '+str(r['PhieuId']),r['GoiId'])
        self.status.setText('Ghi lưu giữ không thay kết luận T. Mọi lý do chưa đủ điều kiện được đối chiếu lại khi mở / làm mới gói.')
    def open(self):
        identifier=self.packages.currentData()
        if identifier:
            dialog=KeepingContentDialog(self.window,self,identifier);dialog.load();dialog.exec();self.load()
