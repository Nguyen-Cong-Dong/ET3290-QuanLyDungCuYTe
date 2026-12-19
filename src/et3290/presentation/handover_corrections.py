from functools import partial
from types import SimpleNamespace
from uuid import uuid4
from PySide6.QtWidgets import QPushButton,QHBoxLayout,QFormLayout,QLineEdit,QTableWidget,QLabel,QMessageBox,QInputDialog
from et3290.presentation import presets
from et3290.presentation.cycles import WorkDialog
from et3290.presentation.handover import HandoverSignatureDialog,HandoverContentDialog,readonly,STATES
from et3290.presentation.handover import resize_handover_edit_columns
from et3290.presentation.dialogs import TimeInput
from et3290.application.handover_corrections import rows_payload
from et3290.domain.errors import BusinessError


class CorrectionActualDialog(HandoverContentDialog):
    """Ghi sự kiện mới khi giấy đang sửa; không sửa sự kiện đã nhận hoặc chốt giấy."""
    def __init__(self,window,parent,document):
        super().__init__(window,parent,document['header']['DotId']);self.source=document
        service=window.services.handover_corrections;p=document['proposal']
        def read_actual(session,dot):
            d=service.get(session,dot);pending=d['proposal']
            return dict(header={**d['header'],'BanChinhThucId':None},content=d['actual'],can_write=d['can_edit'] and bool(pending and pending['DeNghiId']==p['DeNghiId']),history=[],actual_totals={},official_totals={})
        self.service=SimpleNamespace(record_results=lambda session,cmd,dot,expected,rows,reason='':service.record_actual(session,cmd,dot,expected,p['DeNghiId'],rows,reason),resolve=service.resolve,get=read_actual)
        self.signature_button.hide();self.finalize_button.hide()
        display=dict(header={**document['header'],'BanChinhThucId':None},content=document['actual'],can_write=document['can_edit'],history=[],actual_totals={},official_totals={})
        self.loaded(display)
        self.setWindowTitle('Ghi bổ sung thực tế — không xác nhận giấy sửa')
    def loaded(self,data):
        super().loaded(data)
        self.summary.setText('Bổ sung sự kiện thực tế riêng trong lúc đính chính; bản giấy chính thức cũ giữ nguyên.\nGói đã thực nhận không được sửa ở cửa sổ này. Nếu đề nghị đã kết thúc/thay thế, đóng rồi mở lại hồ sơ.')
    def saved(self,result):self.saved_result=result;self.dirty=False;self.unknown=None;self.accept()


class HandoverCorrectionDialog(WorkDialog):
    def __init__(self,window,parent,dot):
        super().__init__(window,parent,'Đính chính bàn giao — giữ sự kiện và chứng từ cũ')
        self.service=window.services.handover_corrections;self.dot=dot;self.document=None
        self.summary=QLabel();self.summary.setWordWrap(True);self.body.addWidget(self.summary)
        self.grid=QTableWidget(0,7);self.grid.setHorizontalHeaderLabels(['Gói / kết quả giữ nguyên','Người giao chính thức','Người nhận chính thức','Đề nghị người giao','Đề nghị người nhận','Đề nghị mốc thực tế','Lý do từ chối / ghi chú dòng']);self.body.addWidget(self.grid)
        form=QFormLayout();self.reason=QLineEdit();self.note=QLineEdit();form.addRow('Lý do đề nghị / bổ sung',self.reason);form.addRow('Ghi chú bản đề nghị',self.note);self.body.addLayout(form)
        self.reason.textChanged.connect(self.changed);self.note.textChanged.connect(self.changed)
        presets.attach_presets(self.reason, presets.AMEND_REASONS)
        presets.attach_presets(self.note, presets.NORMAL_NOTES)
        row=QHBoxLayout();self.save_button=QPushButton('Lưu đề nghị');self.sign_button=QPushButton('Ký đúng bản đề nghị');self.confirm_button=QPushButton('Xác nhận đính chính');self.end_button=QPushButton('Kết thúc đề nghị chờ');self.actual_button=QPushButton('Ghi bổ sung thực tế riêng');self.refresh_button=QPushButton('Làm mới')
        for b,f in [(self.save_button,self.save),(self.sign_button,self.sign),(self.confirm_button,self.confirm),(self.end_button,self.end),(self.actual_button,self.actual),(self.refresh_button,self.refresh)]:b.clicked.connect(f);row.addWidget(b)
        self.body.addLayout(row);self.history=QLabel();self.history.setWordWrap(True);self.body.addWidget(self.history)
        self.writes=[self.grid,self.reason,self.note,self.save_button,self.sign_button,self.confirm_button,self.end_button,self.actual_button];self.reads=[self.refresh_button];self.update_buttons()
    def update_buttons(self):
        super().update_buttons();d=getattr(self,'document',None)
        if not d:return
        locked=self.busy or self.unknown or self.reload_required or self.forbidden
        for b in (self.grid,self.reason,self.note,self.save_button):b.setEnabled(not locked and d['can_edit'])
        for b in (self.sign_button,self.end_button,self.actual_button):b.setEnabled(not locked and d['can_edit'] and bool(d['proposal']))
        self.confirm_button.setEnabled(not locked and d['can_confirm'] and bool(d['proposal']))
    def load(self):self.job(partial(self.service.get,self.session,self.dot),self.loaded)
    def loaded(self,d):
        self.loading=True;self.document=d;self.reload_required=False;p=d['proposal']
        changed_actual=bool(p and p['version']['NoiDungThucTeGocId']!=d['header']['NoiDungHienHanhId'])
        candidate=p['content'] if p and not changed_actual else d['actual'];self.edit_content=candidate
        official={r['GoiId']:r for r in d['official']['results']};self.grid.setRowCount(len(candidate['results']))
        for i,r in enumerate(candidate['results']):
            old=official[r['GoiId']];readonly(self.grid,i,0,r['MaGoi']+' / '+STATES[r['TrangThaiBG']]);readonly(self.grid,i,1,old['NguoiGiao']);readonly(self.grid,i,2,old['NguoiNhan'])
            for col,key in ((3,'NguoiGiao'),(4,'NguoiNhan')):
                field=QLineEdit(r[key]);field.textChanged.connect(self.changed);self.grid.setCellWidget(i,col,field)
                staff = presets.STAFF_KSNK_STERILE_STORE if key == "NguoiGiao" else presets.STAFF_CLINICAL
                presets.attach_presets(field, staff)
            at=TimeInput(r['MocThucTe']);at.textChanged.connect(self.changed);self.grid.setCellWidget(i,5,at)
            reason=QLineEdit(r['LyDo']);reason.textChanged.connect(self.changed);self.grid.setCellWidget(i,6,reason)
            presets.attach_presets(reason, presets.HANDOVER_REJECT_REASONS)
        self.reason.clear();self.note.setText(candidate['GhiChu'])
        resize_handover_edit_columns(self.grid, first_column=3)
        self.summary.setText(f'{d["header"]["MaDot"]} — giấy chính thức nội dung {d["official"]["NoiDungBanGiaoId"]}; thực tế nội dung {d["actual"]["NoiDungBanGiaoId"]}\n'+(f'Đề nghị {p["DeNghiId"]}, bản {p["SoBan"]}; ký đúng nội dung {candidate["NoiDungBanGiaoId"]}; đã ghi {len(candidate["signatures"])} căn cứ ký.' if p else 'Chưa có đề nghị chờ.'))
        self.history.setText('Lịch sử đề nghị: '+', '.join(f'{x["DeNghiId"]}: {x["TrangThaiDC"]}, bản {x["SoBan"]}' for x in d['history'])+'\nBản chứng từ chính thức: '+', '.join(str(x['SoBan']) for x in d['official_history']))
        self.status.setText('Sửa người/mốc/ghi chú không thay nhận diện, lượng hoặc lượt giao. Nhận lại là sự kiện riêng.');self.loading=False;self.dirty=False
        if changed_actual:self.status.setText('Có thực tế mới: biểu mẫu đã nạp thực tế hiện hành. Đối chiếu lại các sửa đổi, lưu bản đề nghị bổ sung rồi ký lại; bản đề nghị cũ vẫn giữ lịch sử.')
        if self.leaving:self.leaving=False;self.accept()
    def save(self):
        if not self.document:return
        p=self.document['proposal'];rows=rows_payload(self.edit_content)
        try:
            for i,r in enumerate(rows):r.update(giver=self.grid.cellWidget(i,3).text(),receiver=self.grid.cellWidget(i,4).text(),at=self.grid.cellWidget(i,5).value(),reason=self.grid.cellWidget(i,6).text())
        except BusinessError as e:self.leaving=False;QMessageBox.warning(self,'Cần đối chiếu',str(e));return
        self.job(partial(self.service.propose,self.session,str(uuid4()),self.dot,self.document['header']['PhienBan'],rows,self.reason.text(),self.note.text(),p['DeNghiId'] if p else None,p['PhienBan'] if p else None),self.saved)
    def saved(self,result):self.saved_result=result;self.dirty=False;self.unknown=None;self.reload_required=True;self.status.setText(result['message']);self.load()
    def clean(self):
        if self.dirty:QMessageBox.information(self,'Cần lưu riêng','Lưu hoặc bỏ bản đề nghị trước khi ký/xác nhận/ghi thực tế riêng.');return False
        return bool(self.document and self.document['proposal'] and not(self.busy or self.unknown or self.reload_required or self.forbidden))
    def sign(self):
        if not self.clean():return
        d=self.document;p=d['proposal'];service=self.service
        child=HandoverSignatureDialog(self.window,self,dict(header=d['header'],content=p['content']))
        child.service=SimpleNamespace(record_signature=lambda session,cmd,dot,expected,content,side,person,ref,**kw:service.sign(session,cmd,dot,expected,p['DeNghiId'],p['PhienBan'],content,side,person,ref,**kw),resolve=service.resolve)
        child.exec()
        if child.saved_result:self.reload_required=True
        self.load()
    def confirm(self):
        if not self.clean():return
        if QMessageBox.question(self,'Xác nhận đính chính','Đã đối chiếu đủ căn cứ và hai phía ký đúng bản đề nghị?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        d=self.document;p=d['proposal'];self.job(partial(self.service.confirm,self.session,str(uuid4()),self.dot,d['header']['PhienBan'],p['DeNghiId'],p['PhienBan']),self.saved)
    def end(self):
        if not self.clean():return
        reason,ok=QInputDialog.getText(self,'Kết thúc đề nghị','Lý do không áp dụng/rút đề nghị chờ:')
        if ok:
            d=self.document;p=d['proposal'];self.job(partial(self.service.end_pending,self.session,str(uuid4()),self.dot,d['header']['PhienBan'],p['DeNghiId'],p['PhienBan'],reason),self.saved)
    def actual(self):
        if self.clean():
            child=CorrectionActualDialog(self.window,self,self.document);child.exec()
            if child.saved_result:self.reload_required=True
            self.load()
    def refresh(self):
        if self.choose_leave():self.load()
    def clear_draft(self):
        if self.document:self.loaded(self.document)
