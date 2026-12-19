"""Cửa sổ công đoạn theo phiếu; mọi truy cập dữ liệu đi qua worker của cửa sổ chính."""
from functools import partial
from uuid import uuid4
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QComboBox,
    QLineEdit,QPushButton,QTableWidget,QTableWidgetItem,QMessageBox,QAbstractItemView,QInputDialog)
from et3290.presentation import presets
from et3290.presentation.dialogs import TimeInput
from et3290.presentation.window_layout import fit_window, scroll_body
from et3290.domain.errors import CommitUnknown,BusinessError,PermissionDenied,AuthenticationError

LABELS={'LAM_SACH':'Làm sạch','KHU_KHUAN':'Khử khuẩn','LAM_KHO':'Làm khô'}


class ProcessingDialog(QDialog):
    def __init__(self,window,receipt_id):
        super().__init__(window)
        self.window=window;self.receipt_id=receipt_id;self.session=window.session
        self.service=window.services.processing;self.document=None;self.part=None
        self.busy=False;self.dirty=False;self.unknown=None;self.reload_required=False;self.leaving=False;self.loading=False
        self.forbidden=False;self.closure_reason=''
        self.setWindowTitle('Công đoạn theo phần nguồn — dữ liệu theo quyền được cấp')
        fit_window(self, 1080, 620, allow_maximize=True)
        root=QVBoxLayout(self);self.status=QLabel('Đang tải...');self.status.setWordWrap(True);root.addWidget(self.status)
        body = scroll_body(root)
        row=QHBoxLayout();self.sources=QComboBox();self.amount=QLineEdit();self.amount.setPlaceholderText('Lượng phần mới (bộ/chiếc theo nguồn)')
        self.sources.setMinimumWidth(380)
        self.create_button=QPushButton('Tạo phần');self.create_button.clicked.connect(self.create_part)
        row.addWidget(self.sources);row.addWidget(self.amount);row.addWidget(self.create_button);body.addLayout(row)
        self.parts=QComboBox();self.parts.currentIndexChanged.connect(self.select_part);body.addWidget(self.parts)
        self.events=QTableWidget(0,6);self.events.setHorizontalHeaderLabels(['Công đoạn','Bản','Người thực hiện','Bắt đầu','Kết thúc','Kết quả / Điểm thiếu'])
        self.events.setMinimumHeight(140)
        self.events.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);body.addWidget(self.events)
        self.blockers=QLabel();self.blockers.setWordWrap(True);body.addWidget(self.blockers)
        form=QFormLayout();self.kind=QComboBox()
        for code,label in LABELS.items():self.kind.addItem(label,code)
        self.person=QLineEdit();self.start=TimeInput();self.end=TimeInput();self.result=QLineEdit();self.basis=QLineEdit();self.missing=QLineEdit();self.reason=QLineEdit()
        presets.attach_presets(self.person, presets.STAFF_KSNK_INTAKE_WASH)
        suggestions = presets.attach_presets(self.result, lambda: presets.STAGE_RESULTS.get(self.kind.currentData(), ()))
        self.kind.currentIndexChanged.connect(suggestions.refresh)
        presets.attach_presets(self.basis, presets.STAGE_BASES)
        presets.attach_presets(self.missing, presets.STAGE_MISSING_ISSUES)
        presets.attach_presets(self.reason, presets.AMEND_REASONS)
        self.fields=[self.kind,self.person,self.start,self.end,self.result,self.basis,self.missing,self.reason]
        for label,field in [('Công đoạn',self.kind),('Người thực hiện thực tế',self.person),('Bắt đầu nếu biết (UTC+07:00)',self.start),('Kết thúc nếu biết (UTC+07:00)',self.end),('Kết quả thực tế',self.result),('Căn cứ công đoạn / đối chiếu',self.basis),('Điểm thiếu / bất thường',self.missing),('Lý do nếu bổ sung/sửa bản đã có',self.reason)]:form.addRow(label,field)
        body.addLayout(form)
        row=QHBoxLayout();self.save_button=QPushButton('Lưu thực tế');self.save_button.clicked.connect(self.save)
        self.review_button=QPushButton('Đối chiếu cho bước tiếp');self.review_button.clicked.connect(self.review)
        self.finish_part_button=QPushButton('Kết thúc phần tạo nhầm');self.finish_part_button.clicked.connect(self.close_part)
        self.resolve_button=QPushButton('Đối chiếu lần ghi chưa rõ');self.resolve_button.clicked.connect(self.resolve)
        self.refresh_button=QPushButton('Làm mới');self.refresh_button.clicked.connect(self.refresh)
        self.close_button=QPushButton('Đóng');self.close_button.clicked.connect(self.reject)
        for b in [self.save_button,self.review_button,self.finish_part_button,self.resolve_button,self.refresh_button,self.close_button]:row.addWidget(b)
        root.addLayout(row)
        for field in self.fields:
            (field.currentIndexChanged if isinstance(field,QComboBox) else field.textChanged).connect(self.changed)
        self.sources.currentIndexChanged.connect(self.changed);self.amount.textChanged.connect(self.changed)
        self.update_buttons()

    def changed(self,*_):
        if not self.loading:self.dirty=True

    def update_buttons(self):
        locked=self.busy or self.unknown is not None or self.reload_required or self.forbidden
        for w in [self.sources,self.amount,self.parts,*self.fields,self.create_button,self.save_button,self.review_button,self.finish_part_button]:w.setEnabled(not locked)
        closed=bool(self.part and self.part.get('MocKetThuc'))
        for w in self.fields:w.setEnabled(not locked and not closed)
        self.save_button.setEnabled(not locked and self.part is not None and not closed)
        self.review_button.setEnabled(not locked and self.part is not None and not closed)
        self.finish_part_button.setEnabled(not locked and self.part is not None and not closed)
        self.resolve_button.setVisible(self.unknown is not None);self.resolve_button.setEnabled(not self.busy)
        self.refresh_button.setEnabled(not self.busy and self.unknown is None)
        self.close_button.setEnabled(not self.busy)

    def job(self,fn,callback):
        if self.busy:return
        self.busy=True;self.update_buttons()
        def execute():
            try:return True,fn()
            except Exception as exc:return False,exc
        def finished(outcome):
            self.busy=False
            if outcome[0]:callback(outcome[1])
            else:
                error=outcome[1];self.leaving=False
                if isinstance(error,CommitUnknown):self.unknown=error.command_id
                if isinstance(error,(PermissionDenied,AuthenticationError)):self.forbidden=True
                message=str(error) if isinstance(error,(BusinessError,CommitUnknown)) else 'Lỗi kỹ thuật; dữ liệu đang nhập được giữ. Không tự gửi lại khi chưa rõ kết quả.'
                if self.reload_required:message='Đã lưu thành công nhưng chưa tải lại được. Bấm Làm mới.\n'+message
                self.status.setText(message);QMessageBox.warning(self,'Kết quả thao tác',message)
            self.update_buttons()
        if not self.window.run_job(execute,finished):self.busy=False;self.update_buttons()

    def load(self):self.job(partial(self.service.get,self.session,self.receipt_id),self.loaded)

    def loaded(self,d):
        selected=self.part['PhanXuLyNguonId'] if self.part else None
        self.document=d;self.reload_required=False;self.loading=True
        self.sources.clear()
        for s in d['sources']:self.sources.addItem(f"Dòng {s['DongId']} — nhận hợp lệ {s['SoHopLe']} {'bộ' if s['DonVi']=='BO' else 'chiếc'}",s['NguonId'])
        self.parts.clear()
        for p in d['parts']:self.parts.addItem(f"Nguồn {p['NguonId']} / Phần {p['SoPhan']} — {p['SoLuong']} {'bộ' if p['DonVi']=='BO' else 'chiếc'}"+(' — Đã kết thúc' if p.get('MocKetThuc') else ''),p['PhanXuLyNguonId'])
        index=self.parts.findData(selected)
        if index>=0:self.parts.setCurrentIndex(index)
        self.loading=False;self.dirty=False;self.select_part();self.status.setText('Đã tải dữ liệu. Ghi thực tế khác xác nhận đủ căn cứ; không xác nhận chất lượng hoặc tạo gói ở cửa sổ này.')
        if self.leaving:self.leaving=False;super().reject()

    def select_part(self):
        if self.loading:return
        identifier=self.parts.currentData()
        if self.dirty and self.part and identifier!=self.part['PhanXuLyNguonId']:
            self.parts.blockSignals(True);self.parts.setCurrentIndex(self.parts.findData(self.part['PhanXuLyNguonId']));self.parts.blockSignals(False)
            if not self.choose_leave():return
            self.loading=True
            for w in self.fields:
                if not isinstance(w,QComboBox):w.clear()
            self.loading=False
            self.parts.blockSignals(True);self.parts.setCurrentIndex(self.parts.findData(identifier));self.parts.blockSignals(False)
        self.part=next((p for p in (self.document or {}).get('parts',[]) if p['PhanXuLyNguonId']==identifier),None)
        rows=self.part['events'] if self.part else [];self.events.setRowCount(len(rows))
        for i,r in enumerate(rows):
            values=[LABELS[r['LoaiCongDoan']],r['SoBan'],r['NguoiThucHien'] or '',r['BatDauThucTe'] or 'Chưa biết',r['KetThucThucTe'] or 'Chưa biết',r['KetQua']+' / '+(r['DiemThieu'] or '')]
            for j,v in enumerate(values):self.events.setItem(i,j,QTableWidgetItem(str(v)))
        self.events.resizeColumnsToContents()
        self.blockers.setText(('\n'.join(self.part['blockers']) or ('Đối chiếu hiện hành đã ghi.' if self.part.get('review_current') else 'Chưa có đối chiếu đúng tập công đoạn hiện hành.')) if self.part else 'Chưa có phần xử lý.')
        if self.part and self.part.get('MocKetThuc'):
            self.blockers.setText('Phần đã kết thúc lúc '+str(self.part['MocKetThuc'])+'; lý do: '+str(self.part.get('LyDoKetThuc') or '')+'\n'+self.blockers.text())
        self.update_buttons()

    def expected(self):return self.document['header']['PhienBan']

    def saved(self,result):
        self.closure_reason=''
        self.dirty=False;self.unknown=None;self.reload_required=True;self.status.setText(result['message'])
        self.loading=True
        for w in self.fields:
            if not isinstance(w,QComboBox):w.clear()
        self.amount.clear();self.loading=False
        self.load()

    def create_part(self):
        if not self.document:self.leaving=False;return
        if any(w.text() for w in [self.result,self.person,self.missing,self.reason,self.start,self.end]):
            QMessageBox.information(self,'Cần lưu riêng','Lưu hoặc bỏ bản nhập công đoạn trước khi tạo phần mới.');self.leaving=False;return
        try:amount=int(self.amount.text())
        except ValueError:QMessageBox.warning(self,'Cần kiểm tra','Nhập lượng nguyên dương.');self.leaving=False;return
        self.job(partial(self.service.create_part,self.session,str(uuid4()),self.receipt_id,self.expected(),self.sources.currentData(),amount),self.saved)

    def save(self):
        if not self.part:self.leaving=False;return
        if self.amount.text():
            QMessageBox.information(self,'Cần lưu riêng','Tạo phần hoặc xóa lượng phần mới trước khi lưu công đoạn.');self.leaving=False;return
        try:data=dict(person=self.person.text(),start=self.start.value(),end=self.end.value(),result=self.result.text(),basis=self.basis.text(),missing=self.missing.text(),reason=self.reason.text())
        except BusinessError as exc:QMessageBox.warning(self,'Cần kiểm tra',str(exc));self.leaving=False;return
        self.job(partial(self.service.record,self.session,str(uuid4()),self.receipt_id,self.expected(),self.part['PhanXuLyNguonId'],self.part['PhienBan'],self.kind.currentData(),**data),self.saved)

    def review(self):
        if not self.part:self.leaving=False;return
        if self.dirty and any(w.text() for w in [self.result,self.person,self.missing,self.reason,self.start,self.end,self.amount]):
            QMessageBox.information(self,'Cần lưu riêng','Lưu thực tế riêng trước khi đối chiếu; đối chiếu không tự lưu bản nhập.');return
        self.job(partial(self.service.review,self.session,str(uuid4()),self.receipt_id,self.expected(),self.part['PhanXuLyNguonId'],self.part['PhienBan'],self.basis.text()),self.saved)

    def close_part(self):
        if not self.document or not self.part or self.part.get('MocKetThuc') or self.busy or self.unknown or self.reload_required or self.forbidden:return
        if any(w.text().strip() for w in [self.person,self.start,self.end,self.result,self.basis,self.missing,self.reason,self.amount]):
            QMessageBox.information(self,'Cần xử lý bản nhập','Lưu hoặc bỏ bản nhập công đoạn/phần mới trước khi kết thúc phần. Thao tác này không tự lưu bản nhập.');return
        reason,accepted=QInputDialog.getMultiLineText(self,'Kết thúc phần tạo nhầm','Lý do kết thúc phần chưa có gói/phụ thuộc:',self.closure_reason)
        if not accepted:return
        self.closure_reason=reason
        if not reason.strip():QMessageBox.warning(self,'Thiếu lý do','Nhập lý do kết thúc phần; lịch sử cũ được giữ nguyên.');return
        if QMessageBox.question(self,'Xác nhận kết thúc phần','Kết thúc phần đang chọn nếu chưa có gói/phụ thuộc? Không xóa nguồn nhận hoặc lịch sử công đoạn.')!=QMessageBox.StandardButton.Yes:return
        self.job(partial(self.service.close_part,self.session,str(uuid4()),self.receipt_id,self.expected(),self.part['PhanXuLyNguonId'],self.part['PhienBan'],reason.strip()),self.saved)

    def resolve(self):
        def resolved(result):
            if result is None:self.status.setText('Chưa thấy kết quả; chưa thể kết luận thất bại. Tiếp tục đối chiếu, không tự gửi lại.')
            else:self.saved(result)
        if self.unknown:self.job(partial(self.service.resolve,self.session,self.unknown),resolved)

    def choose_leave(self,closing=False):
        if self.busy:return False
        if self.unknown:
            QMessageBox.information(self,'Chưa rõ kết quả','Giữ cửa sổ và đối chiếu mã thao tác trước khi rời: '+self.unknown);return False
        if not self.dirty:return True
        box=QMessageBox(self);box.setWindowTitle('Dữ liệu chưa lưu');box.setText('Bạn muốn xử lý bản nhập công đoạn thế nào?')
        save=box.addButton('Lưu',QMessageBox.ButtonRole.AcceptRole) if not self.forbidden else None
        discard=box.addButton('Bỏ thay đổi',QMessageBox.ButtonRole.DestructiveRole);stay=box.addButton('Ở lại',QMessageBox.ButtonRole.RejectRole);box.setDefaultButton(stay);box.exec()
        if box.clickedButton()==discard:
            self.loading=True
            for w in self.fields:
                if not isinstance(w,QComboBox):w.clear()
            self.amount.clear();self.loading=False;self.dirty=False;self.leaving=False
            return True
        if save is not None and box.clickedButton()==save:
            self.leaving=closing
            if self.amount.text() and not self.result.text():self.create_part()
            else:self.save()
        return False

    def refresh(self):
        if self.choose_leave():self.load()

    def reject(self):
        if self.choose_leave(closing=True):super().reject()

    def closeEvent(self,event):
        if self.choose_leave(closing=True):event.accept()
        else:event.ignore()
