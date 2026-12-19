"""Giao diện đóng gói: xác nhận thành phần nhập thực tế, không chứa SQL."""
from functools import partial
from uuid import uuid4
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QComboBox,QLineEdit,
    QPushButton,QTableWidget,QTableWidgetItem,QMessageBox,QCheckBox,QAbstractItemView)
from et3290.presentation import presets
from et3290.presentation.dialogs import TimeInput
from et3290.presentation.window_layout import fit_window, scroll_body
from et3290.domain.errors import BusinessError,CommitUnknown,PermissionDenied,AuthenticationError


class PackagingDialog(QDialog):
    def __init__(self,window,receipt_id):
        super().__init__(window)
        self.window=window;self.session=window.session;self.service=window.services.packaging;self.receipt_id=receipt_id
        self.document=None;self.allocations=[];self.busy=False;self.dirty=False;self.loading=False
        self.unknown=None;self.reload_required=False;self.forbidden=False;self.leaving=False
        self.setWindowTitle('Phân bổ nguồn và đóng gói — dữ liệu mô phỏng theo quyền')
        fit_window(self, 1080, 620, allow_maximize=True)
        root=QVBoxLayout(self);self.status=QLabel('Đang tải...');self.status.setWordWrap(True);root.addWidget(self.status)
        body = scroll_body(root)
        row=QHBoxLayout();self.parts=QComboBox();row.addWidget(self.parts)
        self.add_button=QPushButton('Thêm phần vào gói');self.add_button.clicked.connect(self.add);row.addWidget(self.add_button)
        self.remove_button=QPushButton('Bỏ dòng đang chọn');self.remove_button.clicked.connect(self.remove);row.addWidget(self.remove_button);body.addLayout(row)
        self.pending=QTableWidget(0,4);self.pending.setHorizontalHeaderLabels(['Phần nguồn','Lượng','Đơn vị','Thành phần thực tế'])
        self.pending.setMinimumHeight(130)
        self.pending.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);body.addWidget(self.pending)
        form=QFormLayout();self.person=QLineEdit();self.at=TimeInput();self.wrapping=QLineEdit();self.basis=QLineEdit()
        presets.attach_presets(self.person, presets.STAFF_KSNK_PACK)
        presets.attach_presets(self.wrapping, presets.WRAPPING_TYPES)
        presets.attach_presets(self.basis, presets.PACKAGING_BASES)
        self.at.setPlaceholderText('dd/MM/yyyy HH:mm:ss — cần mốc thực tế để tạo gói')
        self.fields=[self.person,self.at,self.wrapping,self.basis]
        for title,w in [('Người đóng gói thực tế',self.person),('Mốc đóng gói (UTC+07:00)',self.at),('Bao gói thực tế',self.wrapping),('Căn cứ đối chiếu',self.basis)]:form.addRow(title,w)
        body.addLayout(form);self.confirm=QCheckBox('Đã đối chiếu lượng và thành phần thực tế đúng các dòng đang lập');body.addWidget(self.confirm)
        body.addWidget(QLabel('Gói đã lưu — chưa lập mẻ, chưa xác nhận chất lượng hoặc bàn giao'))
        self.packages=QComboBox();self.packages.currentIndexChanged.connect(self.show_package);body.addWidget(self.packages)
        self.trace=QLabel();self.trace.setWordWrap(True);self.trace.setTextFormat(Qt.TextFormat.PlainText);body.addWidget(self.trace)
        row=QHBoxLayout();self.save_button=QPushButton('Tạo gói');self.save_button.clicked.connect(self.save)
        self.resolve_button=QPushButton('Đối chiếu lần tạo chưa rõ');self.resolve_button.clicked.connect(self.resolve)
        self.refresh_button=QPushButton('Làm mới');self.refresh_button.clicked.connect(self.refresh)
        self.close_button=QPushButton('Đóng');self.close_button.clicked.connect(self.reject)
        for w in [self.save_button,self.resolve_button,self.refresh_button,self.close_button]:row.addWidget(w)
        root.addLayout(row)
        for w in self.fields:w.textChanged.connect(self.changed)
        self.confirm.toggled.connect(self.changed);self.update_buttons()

    def changed(self,*_):
        if not self.loading:self.dirty=True

    def update_buttons(self):
        locked=self.busy or self.unknown is not None or self.reload_required or self.forbidden
        for w in [self.parts,self.add_button,self.remove_button,*self.fields,self.confirm,self.save_button]:w.setEnabled(not locked and self.document is not None)
        self.resolve_button.setVisible(self.unknown is not None);self.resolve_button.setEnabled(not self.busy)
        self.refresh_button.setEnabled(not self.busy and self.unknown is None);self.close_button.setEnabled(not self.busy)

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
                message=str(error) if isinstance(error,(BusinessError,CommitUnknown)) else 'Lỗi kỹ thuật; giữ bản nhập, không tự gửi lại khi chưa rõ kết quả.'
                if self.reload_required:message='Đã tạo gói thành công nhưng chưa tải lại được. Bấm Làm mới.\n'+message
                self.status.setText(message);QMessageBox.warning(self,'Kết quả đóng gói',message)
            self.update_buttons()
        if not self.window.run_job(execute,finished):self.busy=False;self.leaving=False;self.update_buttons()

    def load(self):self.job(partial(self.service.get,self.session,self.receipt_id),self.loaded)

    def loaded(self,data):
        self.document=data;self.reload_required=False;self.parts.clear();self.packages.clear()
        for p in data['parts']:
            unit='bộ' if p['DonVi']=='BO' else 'chiếc'
            self.parts.addItem(f"Dòng {p['DongId']} / Phần {p['SoPhan']}: còn {p['remaining']} {unit} — "+('; '.join(p['blockers']) or 'Đủ căn cứ'),p)
        for p in data['packages']:self.packages.addItem(p['MaGoi'],p)
        self.show_package();self.status.setText('Chọn phần, nhập thành phần thực tế và đối chiếu trước khi tạo gói. Không cộng chung bộ với chiếc.')
        self.dirty=False
        if self.leaving:self.leaving=False;super().reject()

    def add(self):
        p=self.parts.currentData()
        if not p:return
        if p['blockers']:
            QMessageBox.warning(self,'Chưa đủ căn cứ','\n'.join(p['blockers']));return
        if any(a['part_id']==p['PhanXuLyNguonId'] for a in self.allocations):
            QMessageBox.information(self,'Đã có phần','Bỏ dòng cũ trước khi nhập lại phần này.');return
        dialog=QDialog(self);dialog.setWindowTitle('Lượng và thành phần thực tế');layout=QVBoxLayout(dialog)
        fit_window(dialog, 620, 440, allow_maximize=True)
        amount=QLineEdit();amount.setPlaceholderText('Số bộ/chiếc lấy từ phần nguồn');layout.addWidget(amount)
        grid=QTableWidget(len(p['components']),3);grid.setHorizontalHeaderLabels(['Thành phần','Theo căn cứ / 1 đơn vị','Thực tế trong lượng chọn'])
        for i,c in enumerate(p['components']):
            for j,value in enumerate([c['name'],str(c['amount']),'']):
                item=QTableWidgetItem(value)
                if j<2:item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                grid.setItem(i,j,item)
        grid.resizeColumnsToContents();layout.addWidget(grid)
        ok=QPushButton('Thêm dòng đã nhập');layout.addWidget(ok)
        def accept():
            try:
                count=int(amount.text());components={c['type_id']:int(grid.item(i,2).text()) for i,c in enumerate(p['components'])}
                if count<=0 or count>p['remaining']:raise ValueError()
            except ValueError:QMessageBox.warning(dialog,'Cần kiểm tra','Nhập lượng dương trong phần còn lại và đủ lượng từng thành phần.');return
            self.allocations.append(dict(part_id=p['PhanXuLyNguonId'],version=p['PhienBan'],amount=count,components=components))
            self.dirty=True;self.confirm.setChecked(False);self.render_pending();dialog.accept()
        ok.clicked.connect(accept);dialog.exec()

    def render_pending(self):
        self.pending.setRowCount(len(self.allocations))
        for i,a in enumerate(self.allocations):
            p=next(p for p in self.document['parts'] if p['PhanXuLyNguonId']==a['part_id'])
            values=[f"Dòng {p['DongId']} / Phần {p['SoPhan']}",str(a['amount']),'bộ' if p['DonVi']=='BO' else 'chiếc','; '.join(f"{c['name']}: {a['components'][c['type_id']]} chiếc" for c in p['components'])]
            for j,v in enumerate(values):self.pending.setItem(i,j,QTableWidgetItem(v))
        self.pending.resizeColumnsToContents()

    def remove(self):
        row=self.pending.currentRow()
        if 0<=row<len(self.allocations):self.allocations.pop(row);self.confirm.setChecked(False);self.dirty=True;self.render_pending()

    def show_package(self):
        p=self.packages.currentData()
        if not p:self.trace.clear();return
        rows=[f"{p['MaGoi']} — {self.document['header']['MaPhieu']} — Đã đóng gói, chưa xác nhận chất lượng",
              f"{p['NguoiDongGoi']} / {p['MocDongGoi']} / {p['BaoGoi']} / {p['CanCu']}"]
        for a in p['allocations']:
            r=a['review'];rows.append(f"Nguồn {a['NguonId']}, dòng {a['DongId']}, phần {a['PhanXuLyNguonId']}, nội dung nhận {a['NoiDungNhanId']}: {a['SoLuong']} {'bộ' if a['DonVi']=='BO' else 'chiếc'}; định mức {a['DinhMucId'] or 'không áp dụng cho chiếc lẻ'}; công đoạn làm sạch/khử khuẩn/làm khô {r['LamSachId']}/{r['KhuKhuanId']}/{r['LamKhoId']}")
            rows.extend(f"  {c['TenLoaiLucDong']}: {c['SoLuong']} chiếc" for c in a['components'])
        rows.extend(p['blockers']);self.trace.setText('\n'.join(rows))

    def clear_draft(self):
        self.loading=True
        for w in self.fields:w.clear()
        self.confirm.setChecked(False);self.allocations=[];self.pending.setRowCount(0);self.loading=False;self.dirty=False

    def save(self):
        if not self.document:self.leaving=False;return
        try:at=self.at.value()
        except BusinessError as exc:self.leaving=False;QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        self.job(partial(self.service.create,self.session,str(uuid4()),self.receipt_id,self.document['header']['PhienBan'],self.allocations,
          person=self.person.text(),at=at,wrapping=self.wrapping.text(),basis=self.basis.text(),confirmed=self.confirm.isChecked()),self.saved)

    def saved(self,result):
        self.clear_draft();self.unknown=None;self.reload_required=True;self.status.setText(result['message']);self.load()

    def resolve(self):
        def resolved(result):
            if result is None:self.status.setText('Chưa thấy kết quả; tiếp tục đối chiếu, không kết luận rollback hoặc gửi lại.')
            else:self.saved(result)
        if self.unknown:self.job(partial(self.service.resolve,self.session,self.unknown),resolved)

    def choose_leave(self,closing=False):
        if self.busy:return False
        if self.unknown:QMessageBox.information(self,'Chưa rõ kết quả','Đối chiếu lần tạo chưa rõ trước khi rời: '+self.unknown);return False
        if not self.dirty:return True
        box=QMessageBox(self);box.setWindowTitle('Gói chưa lưu');box.setText('Lưu gói đang lập, bỏ thay đổi hay ở lại?')
        save=box.addButton('Lưu',QMessageBox.ButtonRole.AcceptRole) if not self.forbidden else None
        discard=box.addButton('Bỏ thay đổi',QMessageBox.ButtonRole.DestructiveRole);stay=box.addButton('Ở lại',QMessageBox.ButtonRole.RejectRole);box.setDefaultButton(stay);box.exec()
        if box.clickedButton()==discard:self.clear_draft();self.leaving=False;return True
        if save is not None and box.clickedButton()==save:self.leaving=closing;self.save()
        return False

    def refresh(self):
        if self.choose_leave():self.load()
    def reject(self):
        if self.choose_leave(closing=True):super().reject()
    def closeEvent(self,event):
        if self.choose_leave(closing=True):event.accept()
        else:event.ignore()
