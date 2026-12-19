"""Hai cửa sổ nhóm A; worker chạy dịch vụ, widget chỉ cập nhật trên GUI thread."""
from functools import partial
from copy import deepcopy
from uuid import uuid4
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QLineEdit,QComboBox,
    QPushButton,QTableWidget,QTableWidgetItem,QAbstractItemView,QMessageBox,QInputDialog)
from et3290.presentation import presets
from et3290.presentation.processing import ProcessingDialog
from et3290.presentation.dialogs import InspectionDialog,SignatureDialog
from et3290.presentation.window_layout import fit_window, scroll_body
from et3290.application.receiving import Receiving
from et3290.domain.errors import BusinessError


class CorrectionWindow(QDialog):
    job=ProcessingDialog.job

    def __init__(self,window,receipt,*,preferred_size=(1080,620)):
        super().__init__(window)
        self.window=window;self.receipt_id=receipt;self.session=window.session;self.document=None
        self.busy=False;self.dirty=False;self.unknown=None;self.reload_required=False;self.forbidden=False;self.leaving=False;self.loading=False
        fit_window(self, *preferred_size, allow_maximize=True)
        self.outer=QVBoxLayout(self);self.status=QLabel('Đang tải...');self.status.setWordWrap(True);self.outer.addWidget(self.status)
        self.root=scroll_body(self.outer)
        self.buttons=[];self.inputs=[]

    def add_footer(self):
        row=QHBoxLayout();self.resolve_button=QPushButton('Đối chiếu lần ghi chưa rõ');self.resolve_button.clicked.connect(self.resolve)
        self.refresh_button=QPushButton('Làm mới');self.refresh_button.clicked.connect(self.refresh)
        self.close_button=QPushButton('Đóng');self.close_button.clicked.connect(self.reject)
        for b in (self.resolve_button,self.refresh_button,self.close_button):row.addWidget(b)
        self.outer.addLayout(row);self.update_buttons()

    def update_buttons(self):
        locked=self.busy or self.unknown is not None or self.reload_required or self.forbidden
        for w in self.inputs+self.buttons:w.setEnabled(not locked and self.document is not None)
        if hasattr(self,'resolve_button'):
            self.resolve_button.setVisible(self.unknown is not None);self.resolve_button.setEnabled(not self.busy)
            self.refresh_button.setEnabled(not self.busy and self.unknown is None);self.close_button.setEnabled(not self.busy)

    def changed(self,*_):
        if not self.loading:self.dirty=True

    def load(self):self.job(partial(self.service.get,self.session,self.receipt_id),self.loaded)

    def saved(self,result):
        self.dirty=False;self.unknown=None;self.reload_required=True;self.status.setText(result.get('message','Đã ghi thành công.'))
        self.job(partial(self.service.get,self.session,self.receipt_id),self.loaded)

    def resolve(self):
        if self.unknown:self.job(partial(self.service.resolve,self.session,self.unknown),self.resolved)

    def resolved(self,result):
        if result:self.saved(result)
        else:self.status.setText('Chưa thấy kết quả; tiếp tục giữ mã lệnh và khóa ghi, không tự gửi lại.')

    def choose_leave(self,closing=False):
        if self.busy:return False
        if not self.dirty:return True
        box=QMessageBox(self);box.setWindowTitle('Dữ liệu chưa lưu');box.setText('Bỏ bản nhập để tiếp tục hay ở lại? Thao tác xác nhận/tái gắn không được tự thực hiện khi rời màn hình.')
        save=box.addButton('Lưu đề nghị',QMessageBox.ButtonRole.AcceptRole) if isinstance(self,ReceiptCorrectionsDialog) and self.document and self.document['can_edit'] and not self.unknown and not self.reload_required and not self.forbidden else None
        discard=box.addButton('Bỏ thay đổi',QMessageBox.ButtonRole.DestructiveRole);stay=box.addButton('Ở lại',QMessageBox.ButtonRole.RejectRole);box.setDefaultButton(stay);box.exec()
        if box.clickedButton()==discard:self.dirty=False;self.leaving=False;return True
        if save is not None and box.clickedButton()==save:self.leaving=closing;self.save()
        return False

    def refresh(self):
        if self.choose_leave():self.load()

    def reject(self):
        if self.choose_leave(True):super().reject()

    def closeEvent(self,event):
        if self.choose_leave(True):event.accept()
        else:event.ignore()

    @staticmethod
    def fill(table,rows):
        table.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,value in enumerate(row):table.setItem(i,j,QTableWidgetItem(str(value if value is not None else 'Chưa ghi')))
        table.resizeColumnsToContents()

    def grid(self,headers):
        table=QTableWidget(0,len(headers));table.setHorizontalHeaderLabels(headers);table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.root.addWidget(table);return table


class ReceiptCorrectionsDialog(CorrectionWindow):
    def __init__(self,window,receipt):
        super().__init__(window,receipt);self.service=window.services.receipt_corrections;self.lines=[]
        self.setWindowTitle('Đính chính tiếp nhận — bản chính thức và bản đề nghị riêng')
        self.summary=QLabel();self.summary.setWordWrap(True);self.root.addWidget(self.summary)
        self.table=self.grid(['Dòng / dụng cụ','Chính thức hợp lệ','Đề nghị thực kiểm','Đề nghị hợp lệ','Đề nghị trả','Lý do / tình trạng'])
        self.impact=QLabel();self.impact.setWordWrap(True);self.root.addWidget(self.impact)
        self.history=self.grid(['Đề nghị','Trạng thái','Bản hiện hành','Người lập'])
        form=QFormLayout();self.reason=QLineEdit();self.note=QLineEdit();self.preliminary=QComboBox()
        presets.attach_presets(self.reason, presets.AMEND_REASONS)
        presets.attach_presets(self.note, presets.NORMAL_NOTES)
        for code,label in [('DA_LAM','Đã đối chiếu làm sơ bộ'),('CHUA_LAM','Chưa làm'),('KHONG_RO','Không rõ'),('CHUA_DOI_CHIEU','Chưa đối chiếu')]:self.preliminary.addItem(label,code)
        form.addRow('Lý do đề nghị / bổ sung',self.reason);form.addRow('Đối chiếu sơ bộ',self.preliminary);form.addRow('Ghi chú bản đề nghị',self.note);self.root.addLayout(form)
        row=QHBoxLayout();self.edit_button=QPushButton('Sửa dòng đề nghị');self.edit_button.clicked.connect(self.edit_line)
        self.save_button=QPushButton('Lưu đề nghị');self.save_button.clicked.connect(self.save)
        self.sign_button=QPushButton('Ghi căn cứ ký bản đề nghị');self.sign_button.clicked.connect(self.sign)
        self.confirm_button=QPushButton('Xác nhận đính chính');self.confirm_button.clicked.connect(self.confirm)
        self.end_button=QPushButton('Kết thúc đề nghị chờ');self.end_button.clicked.connect(self.end_pending)
        self.buttons=[self.edit_button,self.save_button,self.sign_button,self.confirm_button,self.end_button]
        for b in self.buttons:row.addWidget(b)
        self.root.addLayout(row);self.inputs=[self.reason,self.note,self.preliminary,self.table]
        self.reason.textChanged.connect(self.changed);self.note.textChanged.connect(self.changed);self.preliminary.currentIndexChanged.connect(self.changed)
        self.add_footer()

    def update_buttons(self):
        super().update_buttons()
        if not hasattr(self,'edit_button'):return
        ready=bool(self.document and not (self.busy or self.unknown or self.reload_required or self.forbidden))
        edit=ready and self.document['can_edit'];p=self.document['proposal'] if self.document else None
        for b in (self.edit_button,self.save_button):b.setEnabled(bool(edit))
        self.sign_button.setEnabled(bool(edit and p));self.end_button.setEnabled(bool(edit and p))
        self.confirm_button.setEnabled(bool(ready and self.document['can_confirm'] and p))
        for w in self.inputs:w.setEnabled(bool(edit))

    def loaded(self,d):
        leaving=self.leaving;self.leaving=False;self.document=d;self.loading=True;self.reload_required=False
        content=d['proposal']['content'] if d['proposal'] else d['official'];self.lines=Receiving.inspection_lines(content)
        self.note.setText(content['GhiChu'] or '');self.reason.clear();self.preliminary.setCurrentIndex(self.preliminary.findData(content['SoBoDoiChieu']))
        p=d['proposal'];self.summary.setText(f"{d['header']['MaPhieu']} — chính thức bản {d['official']['SoBan']} | "+(f"Đề nghị {p['DeNghiId']}, bản {p['SoBanDeNghiHienHanh']}" if p else 'Chưa có đề nghị chờ'))
        self.render_lines();affected=[a['DongId'] for a in p['affected']] if p else []
        packages=', '.join(r['MaGoi']+(' [bị ảnh hưởng]' if r['affected'] else ' [độc lập]') for r in d['packages'])
        self.impact.setText('Dòng ảnh hưởng: '+str(affected)+'\n'+packages+'\n'+'\n'.join(d['conflicts'])+'\nCăn cứ ký bản đề nghị: '+', '.join(s['BenKy']+': '+s['TenNguoiKy'] for s in d['signatures']))
        self.fill(self.history,[(r['DeNghiId'],r['TrangThaiDC'],r['SoBanDeNghiHienHanh'],r['NguoiLapId']) for r in d['history']])
        self.loading=False;self.dirty=False;self.status.setText('Đã tải dữ liệu. Bản đề nghị không thay số chính thức khi chưa xác nhận.');self.update_buttons()
        if leaving:super().reject()

    def render_lines(self):
        originals={r['DongId']:r for r in self.document['official']['lines']};declared={r['DongId']:r for r in self.document['declaration']['lines']}
        self.fill(self.table,[(f"Dòng {i+1}: "+declared[l.line_id]['TenLoaiLucKhai'],originals[l.line_id]['SoHopLe'],l.counted,l.accepted,l.returned,l.reason or l.condition) for i,l in enumerate(self.lines)])

    def edit_line(self):
        index=self.table.currentRow()
        if index<0:return
        line=self.lines[index];declared=next(r for r in self.document['declaration']['lines'] if r['DongId']==line.line_id)
        dialog=InspectionDialog(declared,line,self.document['definitions'],self)
        if dialog.exec()==QDialog.DialogCode.Accepted:self.lines[index]=dialog.result_data;self.changed();self.render_lines()

    def save(self):
        if not self.document:return
        p=self.document['proposal']
        self.job(partial(self.service.propose,self.session,str(uuid4()),self.receipt_id,self.document['header']['PhienBan'],deepcopy(self.lines),self.reason.text(),
          proposal_id=p['DeNghiId'] if p else None,proposal_version=p['PhienBan'] if p else None,preliminary=self.preliminary.currentData(),note=self.note.text()),self.saved)

    def require_saved(self):
        if self.dirty:QMessageBox.information(self,'Cần lưu riêng','Lưu hoặc bỏ bản đề nghị đang nhập trước. Thao tác này không tự lưu.');return False
        return bool(self.document and self.document['proposal'])

    def sign(self):
        if not self.require_saved():return
        p=self.document['proposal'];dialog=SignatureDialog(p['content']['SoBan'],self,self.document['signatures'])
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        data=dialog.result_data;data['at']=data.pop('signed_at');data['previous']=data.pop('previous_signature_id')
        self.job(partial(self.service.record_signature,self.session,str(uuid4()),self.receipt_id,self.document['header']['PhienBan'],p['DeNghiId'],p['PhienBan'],p['content']['NoiDungNhanId'],**data),self.saved)

    def confirm(self):
        if not self.require_saved():return
        if QMessageBox.question(self,'Xác nhận đính chính','Đã đối chiếu bản mới, phụ thuộc và giấy ký hai bên đúng nội dung?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        p=self.document['proposal'];self.job(partial(self.service.confirm,self.session,str(uuid4()),self.receipt_id,self.document['header']['PhienBan'],p['DeNghiId'],p['PhienBan'],p['content']['NoiDungNhanId']),self.saved)

    def end_pending(self):
        if not self.require_saved():return
        reason,ok=QInputDialog.getMultiLineText(self,'Kết thúc đề nghị chờ','Lý do không áp dụng/rút đề nghị:')
        if not ok:return
        p=self.document['proposal'];self.job(partial(self.service.end_pending,self.session,str(uuid4()),self.receipt_id,self.document['header']['PhienBan'],p['DeNghiId'],p['PhienBan'],reason),self.saved)


class SourceReconciliationDialog(CorrectionWindow):
    def __init__(self,window,receipt):
        super().__init__(window,receipt,preferred_size=(1000,600));self.service=window.services.source_reconciliation
        self.setWindowTitle('Đối chiếu căn cứ phần nguồn — giữ snapshot gốc')
        self.parts=QComboBox();self.parts.currentIndexChanged.connect(self.select_part);self.root.addWidget(self.parts)
        self.summary=QLabel();self.summary.setWordWrap(True);self.root.addWidget(self.summary)
        self.history=self.grid(['Đối chiếu','Bản nhận gốc','Nội dung đích','Bản chính thức đích','Căn cứ','Người/mốc ghi'])
        self.basis=QLineEdit();self.basis.setPlaceholderText('Căn cứ đối chiếu nguồn, lượng, thành phần và công đoạn liên quan');self.basis.textChanged.connect(self.changed);self.root.addWidget(self.basis)
        presets.attach_presets(self.basis, presets.SOURCE_RECONCILIATION_BASES)
        self.bind_button=QPushButton('Đối chiếu và tái gắn căn cứ');self.bind_button.clicked.connect(self.rebind);self.root.addWidget(self.bind_button)
        self.buttons=[self.bind_button];self.inputs=[self.parts,self.basis];self.add_footer()

    def loaded(self,d):
        selected=self.parts.currentData();self.loading=True;self.document=d;self.reload_required=False;self.parts.clear()
        for p in d['parts']:self.parts.addItem(f"Phần {p['SoPhan']} — nguồn {p['NguonId']} — {p['SoLuong']} {p['DonVi']}"+(' [Đã kết thúc]' if p['MocKetThuc'] else ''),p['PhanXuLyNguonId'])
        self.parts.setCurrentIndex(max(0,self.parts.findData(selected)));self.basis.clear();self.loading=False;self.dirty=False;self.select_part();self.status.setText('Tái gắn chỉ xác nhận căn cứ nguồn. Công đoạn/đánh giá vẫn kiểm độc lập.');self.update_buttons()

    def select_part(self):
        if not self.document:return
        p=next((p for p in self.document['parts'] if p['PhanXuLyNguonId']==self.parts.currentData()),None)
        if not p:return
        target=self.document['official'];self.summary.setText(f"Nội dung nhận gốc của phần: {p['NoiDungNhanId']} | Bản chính thức đích: "+str(target['BanNhanId'] if target else 'Chưa có')+' | Phần đã kết thúc: '+str(bool(p['MocKetThuc'])))
        self.fill(self.history,[(b['DoiChieuCanCuId'],b['NoiDungGocId'],b['NoiDungDichId'],b['BanNhanDichId'],b['CanCu'],str(b['NguoiDoiChieuId'])+' / '+str(b['MocGhi'])) for b in p['bindings']])

    def rebind(self):
        if not self.document or not self.document['official']:return
        p=next((p for p in self.document['parts'] if p['PhanXuLyNguonId']==self.parts.currentData()),None)
        if not p:return
        if QMessageBox.question(self,'Đối chiếu căn cứ nguồn','Đã đối chiếu nguồn, lượng và các phụ thuộc của phần đang chọn?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        self.job(partial(self.service.rebind,self.session,str(uuid4()),self.receipt_id,self.document['header']['PhienBan'],p['PhanXuLyNguonId'],p['PhienBan'],self.document['official']['BanNhanId'],self.basis.text()),self.saved)
