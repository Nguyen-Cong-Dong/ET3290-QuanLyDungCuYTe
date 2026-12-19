"""Bàn giao thực tế và căn cứ giấy là các lệnh riêng, không tự chốt khi rời form."""
from functools import partial
from uuid import uuid4
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox,QPushButton,QHBoxLayout,QFormLayout,QLabel,QLineEdit,QTableWidget,QTableWidgetItem,QMessageBox,QCheckBox
from et3290.presentation import presets
from et3290.presentation.cycles import WorkDialog
from et3290.presentation.dialogs import TimeInput
from et3290.domain.errors import BusinessError

STATES={'BG-01':'Chưa thực nhận','BG-02':'Đã nhận thực tế, theo dõi giấy riêng','BG-04':'Khoa từ chối'}
SIDES={'GIAO_KSNK':'Bên giao — KSNK','NHAN_KHOA':'Bên nhận — khoa'}


def totals(value):
    return '; '.join(f"{value.get(k,0)} {label}" for k,label in [('BO','bộ'),('CHIEC','chiếc')])


def readonly(grid,row,column,value):
    item=QTableWidgetItem(str(value or ''));item.setFlags(Qt.ItemFlag.ItemIsEnabled);grid.setItem(row,column,item)


def resize_handover_edit_columns(grid, first_column):
    grid.resizeColumnsToContents()
    # Người giao, người nhận, mốc và lý do đều có nút ở cuối ô nhập.
    for column, minimum in enumerate((210, 210, 185, 205), start=first_column):
        grid.setColumnWidth(column, max(minimum, grid.columnWidth(column)))


class ExplicitDialog(WorkDialog):
    def choose_leave(self,closing=False):
        if self.busy or self.unknown:return super().choose_leave(closing)
        if not self.dirty:return True
        box=QMessageBox(self);box.setWindowTitle('Nội dung chưa ghi');box.setText('Thao tác này cần nút ghi riêng. Bỏ nội dung đang nhập hay ở lại?')
        discard=box.addButton('Bỏ thay đổi',QMessageBox.ButtonRole.DestructiveRole);stay=box.addButton('Ở lại',QMessageBox.ButtonRole.RejectRole);box.setDefaultButton(stay);box.exec()
        if box.clickedButton()==discard:self.clear_draft();return True
        return False


class HandoverSignatureDialog(ExplicitDialog):
    def __init__(self,window,parent,document):
        super().__init__(window,parent,'Ghi căn cứ ký giấy — đúng bản nội dung bàn giao')
        self.service=window.services.handover;self.document=document
        form=QFormLayout();self.body.addLayout(form)
        self.side=QComboBox()
        for code,label in SIDES.items():self.side.addItem(label,code)
        self.signer=QLineEdit();self.reference=QLineEdit();self.at=TimeInput();self.reason=QLineEdit()
        names = presets.attach_presets(
            self.signer, lambda: presets.STAFF_KSNK_STERILE_STORE if self.side.currentData() == "GIAO_KSNK"
            else presets.STAFF_CLINICAL
        )
        self.side.currentIndexChanged.connect(names.refresh)
        presets.attach_presets(self.reference, presets.PAPER_REFS_HANDOVER)
        presets.attach_presets(self.reason, presets.AMEND_REASONS)
        self.actual=QCheckBox('Đã đối chiếu giấy: người này đã ký đúng bản nội dung đang xét')
        for label,w in [('Bên ký',self.side),('Người ký thực tế',self.signer),('Tham chiếu giấy',self.reference),('Mốc ký nếu biết (UTC+07:00)',self.at),('Lý do bổ sung / sửa căn cứ đã ghi',self.reason)]:form.addRow(label,w)
        form.addRow(self.actual);self.save_button=QPushButton('Ghi căn cứ giấy đã đối chiếu');self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button)
        for w in [self.signer,self.reference,self.at,self.reason]:w.textChanged.connect(self.changed)
        self.side.currentIndexChanged.connect(self.changed);self.actual.toggled.connect(self.changed)
        self.writes=[self.side,self.signer,self.reference,self.at,self.reason,self.actual,self.save_button];self.update_buttons()
    def save(self):
        if not self.actual.isChecked() or not self.signer.text().strip() or not self.reference.text().strip():
            QMessageBox.warning(self,'Thiếu căn cứ','Nhập người ký, tham chiếu giấy và xác nhận đã đối chiếu đúng nội dung.');return
        try:at=self.at.value()
        except BusinessError as exc:QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        h=self.document['header'];n=self.document['content']
        self.job(partial(self.service.record_signature,self.session,str(uuid4()),h['DotId'],h['PhienBan'],n['NoiDungBanGiaoId'],self.side.currentData(),self.signer.text(),self.reference.text(),actually_signed=True,at=at,reason=self.reason.text()),self.saved)
    def clear_draft(self):
        self.signer.clear();self.reference.clear();self.at.clear();self.reason.clear();self.actual.setChecked(False);self.dirty=False


class HandoverContentDialog(ExplicitDialog):
    def __init__(self,window,parent,handover_id):
        super().__init__(window,parent,'Bàn giao từng gói — thực nhận và giấy ký được theo dõi riêng')
        self.service=window.services.handover;self.handover_id=handover_id;self.document=None
        self.summary=QLabel();self.summary.setWordWrap(True);self.summary.setTextFormat(Qt.TextFormat.PlainText);self.body.addWidget(self.summary)
        self.grid=QTableWidget(0,6);self.grid.setHorizontalHeaderLabels(['Gói','Kết quả thực tế','Người giao','Người nhận','Mốc thực tế UTC+07:00','Lý do từ chối']);self.body.addWidget(self.grid)
        form=QFormLayout();self.reason=QLineEdit();form.addRow('Lý do bổ sung / sửa nội dung đã ghi',self.reason);self.body.addLayout(form);self.reason.textChanged.connect(self.changed)
        presets.attach_presets(self.reason, presets.AMEND_REASONS)
        row=QHBoxLayout();self.save_button=QPushButton('Ghi kết quả thực tế từng gói');self.signature_button=QPushButton('Ghi căn cứ ký giấy');self.finalize_button=QPushButton('Xác nhận chứng từ chính thức');self.refresh_button=QPushButton('Làm mới')
        for w in [self.save_button,self.signature_button,self.finalize_button,self.refresh_button]:row.addWidget(w)
        self.body.addLayout(row);self.save_button.clicked.connect(self.save);self.signature_button.clicked.connect(self.signature);self.finalize_button.clicked.connect(self.finalize);self.refresh_button.clicked.connect(self.refresh)
        self.signatures=QTableWidget(0,4);self.signatures.setHorizontalHeaderLabels(['Bên ký','Người ký','Tham chiếu giấy','Mốc ký']);self.body.addWidget(self.signatures)
        self.history_grid=QTableWidget(0,2);self.history_grid.setHorizontalHeaderLabels(['Bản nội dung','Lý do bổ sung']);self.body.addWidget(self.history_grid)
        self.writes=[self.grid,self.reason,self.save_button,self.signature_button,self.finalize_button];self.reads=[self.refresh_button];self.update_buttons()
    def update_buttons(self):
        super().update_buttons()
        d=getattr(self,'document',None)
        if d and (not d.get('can_write') or d['header'].get('BanChinhThucId')):
            for w in self.writes:w.setEnabled(False)
    def load(self):self.job(partial(self.service.get,self.session,self.handover_id),self.loaded)
    def loaded(self,data):
        self.loading=True;self.document=data;self.reload_required=False;h=data['header'];n=data['content']
        self.summary.setText(f"{h['MaDot']} — phiếu {h['PhieuId']} — bản {n['SoBan']}\nThực nhận: {totals(data['actual_totals'])} | Chính thức đủ ký: {totals(data['official_totals'])}\n"+('Đã xác nhận chứng từ chính thức.' if h.get('BanChinhThucId') else 'Chưa xác nhận chứng từ chính thức; gói đã thực nhận không được giao trùng.'))
        self.grid.setRowCount(0)
        for i,r in enumerate(n['results']):
            self.grid.insertRow(i);readonly(self.grid,i,0,r['MaGoi']);received=r['TrangThaiBG']=='BG-02'
            state=QComboBox()
            for code,label in STATES.items():state.addItem(label,code)
            state.setCurrentIndex(state.findData(r['TrangThaiBG']));state.setEnabled(not received);state.currentIndexChanged.connect(self.changed);self.grid.setCellWidget(i,1,state)
            for col,key in [(2,'NguoiGiao'),(3,'NguoiNhan'),(5,'LyDo')]:
                field=QLineEdit(r.get(key) or '');field.setReadOnly(received);field.textChanged.connect(self.changed);self.grid.setCellWidget(i,col,field)
                presets.attach_presets(field, {
                    "NguoiGiao": presets.STAFF_KSNK_STERILE_STORE,
                    "NguoiNhan": presets.STAFF_CLINICAL,
                    "LyDo": presets.HANDOVER_REJECT_REASONS,
                }[key])
            at=TimeInput(r.get('MocThucTe'));at.setReadOnly(received);at.textChanged.connect(self.changed);self.grid.setCellWidget(i,4,at)
        self.reason.clear();self.signatures.setRowCount(0)
        for i,r in enumerate(n.get('signatures',[])):
            self.signatures.insertRow(i)
            for j,v in enumerate([SIDES.get(r['BenKy'],r['BenKy']),r['NguoiKy'],r['ThamChieuGiay'],r['MocKyThucTe']]):readonly(self.signatures,i,j,v)
        self.history_grid.setRowCount(0)
        for i,r in enumerate(data.get('history',[])):
            self.history_grid.insertRow(i);readonly(self.history_grid,i,0,r['SoBan']);readonly(self.history_grid,i,1,r.get('LyDoSua',''))
        resize_handover_edit_columns(self.grid, first_column=2)
        self.signatures.resizeColumnsToContents();self.history_grid.resizeColumnsToContents()
        self.status.setText('Ghi thực nhận bằng nút riêng sau khi đối chiếu. Rời màn hình không tự ghi thực giao hoặc xác nhận giấy.')
        self.loading=False;self.dirty=False;self.update_buttons()
    def clear_draft(self):
        if self.document:self.loaded(self.document)
        self.dirty=False
    def save(self):
        if not self.document or self.busy or self.unknown or self.reload_required or not self.document.get('can_write') or self.document['header'].get('BanChinhThucId'):return
        try:
            results=[dict(package_id=r['GoiId'],state=self.grid.cellWidget(i,1).currentData(),giver=self.grid.cellWidget(i,2).text(),receiver=self.grid.cellWidget(i,3).text(),at=self.grid.cellWidget(i,4).value(),reason=self.grid.cellWidget(i,5).text()) for i,r in enumerate(self.document['content']['results'])]
        except BusinessError as exc:QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        if any(r['state']=='BG-02' and (not r['giver'].strip() or not r['receiver'].strip() or not r['at']) for r in results):
            QMessageBox.warning(self,'Thiếu thực tế','Gói thực nhận cần người giao, người nhận và ngày giờ thực tế.');return
        if any(r['state']=='BG-04' and not r['reason'].strip() for r in results):
            QMessageBox.warning(self,'Thiếu lý do','Gói bị từ chối phải có lý do.');return
        if QMessageBox.question(self,'Ghi thực tế','Ghi kết quả từng gói đúng như đã giao/nhận thực tế? Gói đã nhận không được sửa thành chưa giao để giao lại.')!=QMessageBox.StandardButton.Yes:return
        h=self.document['header'];self.job(partial(self.service.record_results,self.session,str(uuid4()),self.handover_id,h['PhienBan'],results,reason=self.reason.text()),self.saved)
    def saved(self,result):
        self.saved_result=result;self.dirty=False;self.unknown=None;self.reload_required=True;self.status.setText(result['message']);self.load()
    def clean_action(self):
        if self.dirty:QMessageBox.information(self,'Cần ghi riêng','Ghi kết quả thực tế hoặc bỏ bản nhập trước khi thực hiện thao tác giấy.');return False
        return bool(self.document and self.document.get('can_write') and not self.document['header'].get('BanChinhThucId') and not self.busy and not self.unknown and not self.reload_required)
    def signature(self):
        if not self.clean_action():return
        dialog=HandoverSignatureDialog(self.window,self,self.document)
        if dialog.exec()==dialog.DialogCode.Accepted:self.load()
    def finalize(self):
        if not self.clean_action():return
        if QMessageBox.question(self,'Xác nhận chứng từ','Đã đối chiếu đủ giấy ký hai phía đúng bản nội dung và muốn xác nhận số chính thức?')!=QMessageBox.StandardButton.Yes:return
        h=self.document['header'];n=self.document['content'];self.job(partial(self.service.finalize,self.session,str(uuid4()),self.handover_id,h['PhienBan'],n['NoiDungBanGiaoId']),self.saved)
    def refresh(self):
        if self.choose_leave():self.load()


class HandoverCreateDialog(ExplicitDialog):
    def __init__(self,window,parent,receipt_id,rows):
        super().__init__(window,parent,'Lập đợt bàn giao — chọn gói cùng phiếu')
        self.service=window.services.handover;self.receipt_id=receipt_id;self.rows=rows
        self.grid=QTableWidget(len(rows),2);self.grid.setHorizontalHeaderLabels(['Chọn gói','Điều kiện hiện tại']);self.body.addWidget(self.grid)
        for i,r in enumerate(rows):
            check=QTableWidgetItem(r['MaGoi']);check.setFlags(Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsUserCheckable);check.setCheckState(Qt.CheckState.Unchecked);self.grid.setItem(i,0,check);readonly(self.grid,i,1,'; '.join(r['issues']) or 'Đủ điều kiện tại thời điểm kiểm')
        self.note=QLineEdit();form=QFormLayout();form.addRow('Ghi chú đợt',self.note);self.body.addLayout(form)
        presets.attach_presets(self.note, presets.NORMAL_NOTES)
        self.save_button=QPushButton('Lập đợt từ gói đã chọn');self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button)
        self.grid.itemChanged.connect(self.changed);self.note.textChanged.connect(self.changed);self.writes=[self.grid,self.note,self.save_button];self.update_buttons();self.grid.resizeColumnsToContents()
    def save(self):
        selected=[dict(package_id=r['GoiId'],version=r['PhienBan']) for i,r in enumerate(self.rows) if self.grid.item(i,0).checkState()==Qt.CheckState.Checked]
        if not selected:QMessageBox.warning(self,'Chưa chọn gói','Chọn ít nhất một gói cùng phiếu.');return
        self.job(partial(self.service.create,self.session,str(uuid4()),self.receipt_id,selected,note=self.note.text()),self.saved)
    def clear_draft(self):
        self.loading=True
        for i in range(self.grid.rowCount()):self.grid.item(i,0).setCheckState(Qt.CheckState.Unchecked)
        self.note.clear();self.loading=False;self.dirty=False


class HandoverDialog(WorkDialog):
    def __init__(self,window):
        super().__init__(window,window,'Bàn giao nhiều đợt — dữ liệu theo phạm vi được cấp')
        self.service=window.services.handover;self.receipts=QComboBox();self.batches=QComboBox();self.body.addWidget(self.receipts);self.body.addWidget(self.batches)
        row=QHBoxLayout();self.create_button=QPushButton('Lập đợt mới');self.open_button=QPushButton('Xem đợt / thực nhận / giấy');self.refresh_button=QPushButton('Làm mới')
        self.correction_button=QPushButton('Đính chính đợt đã chính thức');self.correction_button.clicked.connect(self.correction)
        for w in [self.create_button,self.open_button,self.correction_button,self.refresh_button]:row.addWidget(w)
        self.body.addLayout(row);self.create_button.clicked.connect(self.create);self.open_button.clicked.connect(self.open);self.refresh_button.clicked.connect(self.load);self.receipts.currentIndexChanged.connect(self.load_batches)
        self.reads=[self.receipts,self.batches,self.create_button,self.open_button,self.correction_button,self.refresh_button];self.update_buttons()
    def load(self):self.job(partial(self.service.list_receipts,self.session),self.loaded)
    def loaded(self,rows):
        self.receipts.blockSignals(True);self.receipts.clear()
        for r in rows:self.receipts.addItem(r['MaPhieu'],r['PhieuId'])
        self.receipts.blockSignals(False);self.batches.clear();self.status.setText('Chọn phiếu rồi mở đợt. Lập đợt chưa phải giao thực tế; đủ giấy được xác nhận riêng.')
        self.load_batches()
    def load_batches(self):
        identifier=self.receipts.currentData()
        if identifier:self.job(partial(self.service.list,self.session,identifier),self.loaded_batches)
    def loaded_batches(self,rows):
        self.batches.clear()
        for r in rows:self.batches.addItem(r['MaDot'],r['DotId'])
    def create(self):
        identifier=self.receipts.currentData()
        if not identifier:return
        def opened(rows):
            dialog=HandoverCreateDialog(self.window,self,identifier,rows)
            if dialog.exec()==dialog.DialogCode.Accepted:self.load_batches()
        self.job(partial(self.service.candidates,self.session,identifier),opened)
    def open(self):
        identifier=self.batches.currentData()
        if identifier:
            dialog=HandoverContentDialog(self.window,self,identifier);dialog.load();dialog.exec();self.load_batches()

    def correction(self):
        identifier=self.batches.currentData()
        if identifier:
            from et3290.presentation.handover_corrections import HandoverCorrectionDialog
            dialog=HandoverCorrectionDialog(self.window,self,identifier);dialog.load();dialog.exec();self.load()
