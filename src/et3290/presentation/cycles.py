"""Cửa sổ máy/mẻ; dịch vụ qua worker, không SQL hoặc ngưỡng chuyên môn."""
from functools import partial
from uuid import uuid4
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QLineEdit,QComboBox,
    QPushButton,QTableWidget,QTableWidgetItem,QMessageBox,QScrollArea,QWidget)
from et3290.presentation import presets
from et3290.presentation.dialogs import TimeInput
from et3290.presentation.window_layout import fit_window
from et3290.domain.errors import BusinessError,CommitUnknown,AuthenticationError,PermissionDenied

KINDS={'CO_HOC':'Cơ học','HOA_HOC':'Hóa học','SINH_HOC':'Sinh học'}
BIO={'SH-01':'Chưa xác định áp dụng','SH-02':'Không áp dụng có căn cứ','SH-03':'Áp dụng, chưa kết quả','SH-04':'Áp dụng, đã có kết quả'}


class WorkDialog(QDialog):
    """Vòng đời worker/ghi chưa rõ dùng chung cho ba form của nhóm C."""
    def __init__(self,window,parent,title):
        super().__init__(parent);self.window=window;self.session=window.session;self.service=window.services.cycles
        self.busy=False;self.dirty=False;self.loading=False;self.unknown=None;self.forbidden=False;self.reload_required=False;self.leaving=False;self.saved_result=None
        self.writes=[];self.reads=[];self.setWindowTitle(title)
        fit_window(self, 1050, 620, allow_maximize=True)
        root=QVBoxLayout(self);self.status=QLabel();self.status.setWordWrap(True);self.status.setTextFormat(Qt.TextFormat.PlainText);root.addWidget(self.status)
        scroll=QScrollArea();scroll.setWidgetResizable(True);content=QWidget();self.body=QVBoxLayout(content);scroll.setWidget(content);root.addWidget(scroll)
        footer=QHBoxLayout();self.resolve_button=QPushButton('Đối chiếu lần ghi chưa rõ');self.resolve_button.clicked.connect(self.resolve);footer.addWidget(self.resolve_button)
        self.close_button=QPushButton('Đóng');self.close_button.clicked.connect(self.reject);footer.addWidget(self.close_button);root.addLayout(footer);self.update_buttons()

    def changed(self,*_):
        if not self.loading:self.dirty=True
    def update_buttons(self):
        for w in self.writes:w.setEnabled(not (self.busy or self.unknown or self.forbidden or self.reload_required))
        for w in self.reads:w.setEnabled(not self.busy and self.unknown is None)
        self.resolve_button.setVisible(self.unknown is not None);self.resolve_button.setEnabled(not self.busy);self.close_button.setEnabled(not self.busy)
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
                if self.reload_required:message='Đã lưu thành công nhưng chưa tải lại được. Bấm Làm mới.\n'+message
                self.status.setText(message);QMessageBox.warning(self,'Kết quả thao tác',message)
            self.update_buttons()
        if not self.window.run_job(execute,finished):self.busy=False;self.leaving=False;self.update_buttons()
    def saved(self,result):
        self.saved_result=result;self.dirty=False;self.unknown=None;self.status.setText(result['message']);self.accept()
    def resolve(self):
        def resolved(result):
            if result is None:self.status.setText('Chưa thấy kết quả; tiếp tục đối chiếu, không kết luận rollback hoặc gửi lại.')
            else:self.saved(result)
        if self.unknown:self.job(partial(self.service.resolve,self.session,self.unknown),resolved)
    def clear_draft(self):self.dirty=False
    def choose_leave(self,closing=False):
        if self.busy:return False
        if self.unknown:QMessageBox.information(self,'Chưa rõ kết quả','Đối chiếu trước khi rời: '+self.unknown);return False
        if not self.dirty:return True
        box=QMessageBox(self);box.setWindowTitle('Dữ liệu chưa lưu');box.setText('Lưu bản đang nhập, bỏ thay đổi hay ở lại?')
        save=box.addButton('Lưu',QMessageBox.ButtonRole.AcceptRole) if not self.forbidden else None
        discard=box.addButton('Bỏ thay đổi',QMessageBox.ButtonRole.DestructiveRole);stay=box.addButton('Ở lại',QMessageBox.ButtonRole.RejectRole);box.setDefaultButton(stay);box.exec()
        if box.clickedButton()==discard:self.clear_draft();self.leaving=False;return True
        if save is not None and box.clickedButton()==save:self.leaving=closing;self.save()
        return False
    def reject(self):
        if self.choose_leave(closing=True):super().reject()
    def closeEvent(self,event):
        if self.choose_leave(closing=True):event.accept()
        else:event.ignore()


class MachineDialog(WorkDialog):
    def __init__(self,window,parent,machine=None):
        super().__init__(window,parent,'Thông tin và trạng thái máy — cần căn cứ và người chịu trách nhiệm')
        self.machine=machine;form=QFormLayout();self.body.addLayout(form)
        self.code=QLineEdit(machine['MaMay'] if machine else '');self.code.setReadOnly(machine is not None)
        self.name=QLineEdit(machine['TenMay'] if machine else '');self.info=QLineEdit((machine['ThongTin'] or '') if machine else '')
        self.state=QComboBox();self.state.addItem('Ngừng / chưa cho dùng','MY-02');self.state.addItem('Được phép dùng có căn cứ','MY-01')
        if machine:self.state.setCurrentIndex(self.state.findData(machine['TrangThaiMY']))
        self.basis=QLineEdit();self.person=QLineEdit();self.at=TimeInput()
        presets.attach_presets(self.info, presets.MACHINE_INFOS)
        presets.attach_presets(self.basis, presets.MACHINE_BASES)
        presets.attach_presets(self.person, presets.STAFF_MACHINE_OWNER)
        self.fields=[self.code,self.name,self.info,self.basis,self.person,self.at]
        for label,w in [('Mã máy',self.code),('Tên máy',self.name),('Thông tin',self.info),('Tình trạng',self.state),('Căn cứ thay đổi',self.basis),('Người chịu trách nhiệm thực tế',self.person),('Mốc thực tế UTC+07:00',self.at)]:form.addRow(label,w)
        self.save_button=QPushButton('Ghi máy / trạng thái');self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button)
        for w in self.fields:w.textChanged.connect(self.changed)
        self.state.currentIndexChanged.connect(self.changed);self.writes=[*self.fields,self.state,self.save_button];self.update_buttons()
        self.status.setText('Người cập nhật lấy từ tài khoản đăng nhập; người chịu trách nhiệm là căn cứ thực tế riêng. Cho dùng lại không sửa kết quả mẻ cũ.')
    def save(self):
        try:at=self.at.value()
        except BusinessError as exc:self.leaving=False;QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        m=self.machine
        self.job(partial(self.service.save_machine,self.session,str(uuid4()),m['MayId'] if m else None,m['PhienBan'] if m else None,
          code=self.code.text(),name=self.name.text(),info=self.info.text(),state=self.state.currentData(),basis=self.basis.text(),responsible=self.person.text(),at=at),self.saved)


class CycleCreateDialog(WorkDialog):
    def __init__(self,window,parent,data):
        super().__init__(window,parent,'Lập mẻ hơi nước — chọn trọn tập gói được phép')
        self.data=data;self.machines=QComboBox()
        for m in data['machines']:self.machines.addItem(f"{m['MaMay']} — {m['TenMay']} — "+('Được phép dùng' if m['TrangThaiMY']=='MY-01' else 'Ngừng'),m)
        self.body.addWidget(self.machines)
        self.grid=QTableWidget(len(data['packages']),4);self.grid.setHorizontalHeaderLabels(['Chọn gói','Phiếu','Khoa','Căn cứ / lý do chưa đủ'])
        for i,p in enumerate(data['packages']):
            check=QTableWidgetItem(p['MaGoi']);check.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable);check.setCheckState(Qt.CheckState.Unchecked);self.grid.setItem(i,0,check)
            for j,value in enumerate([p['MaPhieu'],str(p['KhoaId']),'; '.join(p['issues']) or 'Đủ căn cứ'],1):
                item=QTableWidgetItem(value);item.setFlags(Qt.ItemFlag.ItemIsEnabled);self.grid.setItem(i,j,item)
        self.grid.resizeColumnsToContents();self.body.addWidget(self.grid)
        self.save_button=QPushButton('Lập mẻ từ các gói đã chọn');self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button)
        self.writes=[self.machines,self.grid,self.save_button];self.grid.itemChanged.connect(self.changed);self.machines.currentIndexChanged.connect(self.changed);self.update_buttons()
        self.status.setText('Một mẻ có thể gồm nhiều khoa khi có đủ quyền tất cả. Lập hồ sơ chưa chứng minh máy đã vận hành; không tự điền thông số hoặc kết luận chất lượng.')
    def save(self):
        m=self.machines.currentData()
        if not m:self.leaving=False;QMessageBox.warning(self,'Chưa có máy','Cần máy có căn cứ được phép dùng.');return
        selected=[p for i,p in enumerate(self.data['packages']) if self.grid.item(i,0).checkState()==Qt.CheckState.Checked]
        packages=[dict(package_id=p['GoiId'],version=p['PhienBan'],receipt_version=p['PhienBanPhieu']) for p in selected]
        self.job(partial(self.service.create,self.session,str(uuid4()),m['MayId'],m['PhienBan'],packages),self.saved)


class CycleContentDialog(WorkDialog):
    def __init__(self,window,parent,cycle_id):
        super().__init__(window,parent,'Vận hành và giám sát mẻ — ghi thực tế, chưa xác nhận chất lượng')
        self.cycle_id=cycle_id;self.document=None;self.row_keys=[]
        self.summary=QLabel();self.summary.setWordWrap(True);self.summary.setTextFormat(Qt.TextFormat.PlainText);self.body.addWidget(self.summary)
        form=QFormLayout();self.body.addLayout(form)
        self.operator=QLineEdit();self.start=TimeInput();self.end=TimeInput();self.temperature=QLineEdit();self.temperature_unit=QLineEdit();self.duration=QLineEdit();self.duration_unit=QLineEdit()
        self.chart=QComboBox()
        for code,label in [('CHUA_RO','Chưa rõ biểu đồ'),('CO','Có biểu đồ có căn cứ'),('KHONG','Không có biểu đồ có căn cứ')]:self.chart.addItem(label,code)
        self.basis=QLineEdit();self.abnormal=QLineEdit();self.reason=QLineEdit()
        self.fields=[self.operator,self.start,self.end,self.temperature,self.temperature_unit,self.duration,self.duration_unit,self.basis,self.abnormal,self.reason]
        presets.attach_presets(self.operator, presets.STAFF_KSNK_STERILE_STORE)
        presets.attach_presets(self.temperature_unit, presets.TEMP_UNITS)
        presets.attach_presets(self.duration_unit, presets.DURATION_UNITS)
        presets.attach_presets(self.basis, presets.CYCLE_BASES)
        presets.attach_presets(self.reason, presets.AMEND_REASONS)
        for label,w in [('Người vận hành thực tế',self.operator),('Bắt đầu UTC+07:00',self.start),('Kết thúc UTC+07:00',self.end),('Nhiệt độ ghi nhận (chưa biết để trống)',self.temperature),('Đơn vị nhiệt độ',self.temperature_unit),('Thời gian máy ghi nhận',self.duration),('Đơn vị thời gian máy',self.duration_unit),('Tình trạng biểu đồ',self.chart),('Căn cứ vận hành / biểu đồ',self.basis),('Bất thường / điểm thiếu',self.abnormal),('Lý do bổ sung/sửa bản đã lưu',self.reason)]:form.addRow(label,w)
        row=QHBoxLayout();self.scope=QComboBox();self.kind=QComboBox()
        for code,label in KINDS.items():self.kind.addItem(label,code)
        row.addWidget(self.scope);row.addWidget(self.kind);self.add_button=QPushButton('Thêm dòng giám sát');self.add_button.clicked.connect(self.add_result);row.addWidget(self.add_button)
        self.remove_button=QPushButton('Bỏ dòng giám sát đang nhập');self.remove_button.clicked.connect(self.remove_result);row.addWidget(self.remove_button);self.body.addLayout(row)
        self.grid=QTableWidget(0,5);self.grid.setMinimumHeight(180);self.grid.setHorizontalHeaderLabels(['Phạm vi','Loại','Áp dụng sinh học','Kết quả thực tế','Căn cứ'])
        self.body.addWidget(self.grid);self.grid.itemChanged.connect(self.changed)
        self.preset_button = presets.attach_row_presets(self.body, self.grid, self.result_presets)
        buttons=QHBoxLayout();self.save_button=QPushButton('Lưu thực tế');self.save_button.clicked.connect(self.save);self.submit_button=QPushButton('Gửi hồ sơ chờ đánh giá');self.submit_button.clicked.connect(self.submit)
        self.refresh_button=QPushButton('Làm mới');self.refresh_button.clicked.connect(self.refresh)
        for w in [self.save_button,self.submit_button,self.refresh_button]:buttons.addWidget(w)
        self.body.addLayout(buttons);self.issues=QLabel();self.issues.setWordWrap(True);self.issues.setTextFormat(Qt.TextFormat.PlainText);self.body.addWidget(self.issues)
        self.history=QLabel();self.history.setWordWrap(True);self.body.addWidget(self.history)
        for w in self.fields:w.textChanged.connect(self.changed)
        self.chart.currentIndexChanged.connect(self.changed)
        self.writes=[*self.fields,self.chart,self.scope,self.kind,self.add_button,self.remove_button,self.grid,self.preset_button,self.save_button,self.submit_button];self.reads=[self.refresh_button];self.update_buttons()
        for w in self.writes:w.setEnabled(False)

    def result_presets(self, row):
        kind, _ = self.row_keys[row]
        bio = self.grid.cellWidget(row, 2)
        result, basis = presets.MONITORING_ROW_PRESETS.get(
            (kind, bio.currentData() if kind == "SINH_HOC" else None), ("", "")
        )
        return tuple(
            (f"{label}: {value}", column, value)
            for label, column, value in (("Kết quả", 3, result), ("Căn cứ", 4, basis))
            if value
        )
    def load(self):self.job(partial(self.service.get,self.session,self.cycle_id),self.loaded)
    def loaded(self,d):
        self.loading=True;self.document=d;self.reload_required=False;n=d['content'];self.clear_draft();self.loading=True
        h=d['header'];self.summary.setText(f"{h['MaChuTrinh']} — máy {d['machine']['MaMay']} — "+('Chờ đánh giá' if h['NoiDungDaGuiId'] else 'Đang ghi hồ sơ')+'\n'+', '.join(f"{p['MaGoi']} / {p['MaPhieu']}" for p in d['packages']))
        self.scope.clear();self.scope.addItem('Chung mẻ',None)
        for p in d['packages']:self.scope.addItem(p['MaGoi']+' / lần '+str(p['SoLan']),p['LanXuLyId'])
        if n:
            for widget,column in [(self.operator,'NguoiVanHanh'),(self.temperature,'NhietDo'),(self.temperature_unit,'DonViNhietDo'),(self.duration,'ThoiGian'),(self.duration_unit,'DonViThoiGian'),(self.basis,'CanCu'),(self.abnormal,'BatThuong')]:widget.setText(str(n[column]) if n[column] is not None else '')
            self.start.setText(TimeInput(n['BatDauThucTe']).text());self.end.setText(TimeInput(n['KetThucThucTe']).text());self.chart.setCurrentIndex(self.chart.findData(n['BieuDo']))
            for r in n['results']:self.append_result(r['Loai'],r['LanXuLyId'],r['TrangThaiSH'],r['KetQua'] or '',r['CanCu'] or '')
        else:
            for kind in KINDS:self.append_result(kind,None,'SH-01' if kind=='SINH_HOC' else None,'','')
        self.issues.setText('Cần đối chiếu:\n'+'\n'.join(d['issues']) if d['issues'] else 'Đã có dữ liệu/căn cứ đã ghi; chưa là kết luận chất lượng.')
        self.history.setText('Lịch sử nội dung: '+', '.join('Bản '+str(r['SoBan'])+' / '+str(r['MocGhi']) for r in d['history']))
        concluded=sum(p['TrangThaiLX']=='LX-03' for p in d['packages'])
        state=('Đã có kết luận chất lượng. ' if concluded==len(d['packages']) and concluded else 'Đã có kết luận một phần; không sửa trực tiếp. ' if concluded else 'Chờ đánh giá. ' if h['NoiDungDaGuiId'] else 'Đang ghi. ')
        self.loading=False;self.dirty=False;self.status.setText(h['MaChuTrinh']+' — '+state+'Lưu và Gửi đánh giá là hai ý định riêng. Sinh học có kết quả chưa đồng nghĩa đạt; thiếu thông tin được giữ rõ.')
        if self.leaving:self.leaving=False;self.accept()
    def append_result(self,kind,run,bio,result,basis):
        i=self.grid.rowCount();self.grid.insertRow(i);self.row_keys.append((kind,run))
        label='Chung mẻ' if run is None else self.scope.itemText(self.scope.findData(run))
        for j,value in [(0,label),(1,KINDS[kind]),(3,result),(4,basis)]:
            item=QTableWidgetItem(value)
            if j<2:item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.grid.setItem(i,j,item)
        if kind=='SINH_HOC':
            combo=QComboBox()
            for code,label in BIO.items():combo.addItem(label,code)
            combo.setCurrentIndex(combo.findData(bio));combo.currentIndexChanged.connect(self.changed);self.grid.setCellWidget(i,2,combo)
        else:
            item=QTableWidgetItem('Không áp dụng trường này');item.setFlags(Qt.ItemFlag.ItemIsEnabled);self.grid.setItem(i,2,item)
        self.grid.resizeColumnsToContents()
    def add_result(self):
        key=(self.kind.currentData(),self.scope.currentData())
        if key in self.row_keys:QMessageBox.information(self,'Đã có dòng','Sửa dòng cùng loại/phạm vi đã có.');return
        self.append_result(*key,'SH-01' if key[0]=='SINH_HOC' else None,'','');self.dirty=True
    def remove_result(self):
        row=self.grid.currentRow()
        if 0<=row<len(self.row_keys):self.grid.removeRow(row);self.row_keys.pop(row);self.dirty=True
    def clear_draft(self):
        self.loading=True
        for w in self.fields:w.clear()
        self.grid.setRowCount(0);self.row_keys=[];self.chart.setCurrentIndex(0);self.loading=False;self.dirty=False
    def save(self):
        if not self.document:self.leaving=False;return
        try:start,end=self.start.value(),self.end.value()
        except BusinessError as exc:self.leaving=False;QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        results=[dict(kind=k,run_id=r,bio=self.grid.cellWidget(i,2).currentData() if k=='SINH_HOC' else None,result=self.grid.item(i,3).text(),basis=self.grid.item(i,4).text()) for i,(k,r) in enumerate(self.row_keys)]
        self.job(partial(self.service.save,self.session,str(uuid4()),self.cycle_id,self.document['header']['PhienBan'],operator=self.operator.text(),start=start,end=end,
          temperature=self.temperature.text(),temperature_unit=self.temperature_unit.text(),duration=self.duration.text(),duration_unit=self.duration_unit.text(),chart=self.chart.currentData(),basis=self.basis.text(),abnormal=self.abnormal.text(),reason=self.reason.text(),results=results),self.saved)
    def saved(self,result):
        self.saved_result=result;self.unknown=None;self.dirty=False;self.reload_required=True;self.status.setText(result['message']);self.load()
    def submit(self):
        if not self.document:return
        if self.dirty:QMessageBox.information(self,'Cần lưu riêng','Lưu hoặc bỏ bản nhập trước khi gửi; Gửi không tự lưu bản nhập.');return
        n=self.document['content']
        self.job(partial(self.service.submit,self.session,str(uuid4()),self.cycle_id,self.document['header']['PhienBan'],n['NoiDungChuTrinhId'] if n else None),self.saved)
    def refresh(self):
        if self.choose_leave():self.load()


class CyclesDialog(WorkDialog):
    def __init__(self,window):
        super().__init__(window,window,'Máy và mẻ xử lý — chưa xác nhận chất lượng');self.data=None
        self.machines=QComboBox();self.cycles=QComboBox();self.body.addWidget(self.machines)
        row=QHBoxLayout();self.new_machine=QPushButton('Thêm máy');self.edit_machine=QPushButton('Ghi trạng thái máy');self.machine_log=QPushButton('Lịch sử máy')
        self.new_machine.clicked.connect(lambda:self.machine(False));self.edit_machine.clicked.connect(lambda:self.machine(True));self.machine_log.clicked.connect(self.show_machine_history)
        for w in [self.new_machine,self.edit_machine,self.machine_log]:row.addWidget(w)
        self.body.addLayout(row);self.body.addWidget(self.cycles)
        row=QHBoxLayout();self.new_cycle=QPushButton('Lập mẻ');self.open_cycle=QPushButton('Xem / ghi hồ sơ mẻ');self.refresh_button=QPushButton('Làm mới')
        self.new_cycle.clicked.connect(self.create_cycle);self.open_cycle.clicked.connect(self.content);self.refresh_button.clicked.connect(self.load)
        for w in [self.new_cycle,self.open_cycle,self.refresh_button]:row.addWidget(w)
        self.body.addLayout(row);self.log=QLabel();self.log.setWordWrap(True);self.log.setTextFormat(Qt.TextFormat.PlainText);self.body.addWidget(self.log)
        self.reads=[self.machines,self.cycles,self.machine_log,self.open_cycle,self.refresh_button];self.writes=[self.new_machine,self.edit_machine,self.new_cycle];self.update_buttons()
    def load(self):self.job(partial(self.service.metadata,self.session),self.loaded)
    def loaded(self,data):
        self.data=data;self.reload_required=False;self.machines.clear();self.cycles.clear()
        for m in data['machines']:self.machines.addItem(m['MaMay']+' — '+m['TenMay']+' — '+('Được phép dùng' if m['TrangThaiMY']=='MY-01' else 'Ngừng'),m)
        for c in data['cycles']:self.cycles.addItem(c['MaChuTrinh'],c['ChuTrinhId'])
        self.status.setText('Máy dùng chung; mẻ chỉ hiển thị khi có quyền trên toàn bộ khoa tham gia. Kết quả vận hành chưa là xác nhận đạt.')
    def update_buttons(self):
        super().update_buttons()
        if hasattr(self,'data') and self.data and not self.busy and not self.reload_required:
            self.new_machine.setEnabled(self.data['can_manage'] and not self.forbidden);self.edit_machine.setEnabled(self.data['can_manage'] and not self.forbidden)
    def child(self,dialog):
        dialog.exec()
        if dialog.saved_result:self.reload_required=True
        self.load()
    def machine(self,editing):
        if self.data and (not editing or self.machines.currentData()):self.child(MachineDialog(self.window,self,self.machines.currentData() if editing else None))
    def create_cycle(self):
        if self.data:self.child(CycleCreateDialog(self.window,self,self.data))
    def content(self):
        identifier=self.cycles.currentData()
        if identifier:
            d=CycleContentDialog(self.window,self,identifier);d.load();self.child(d)
    def show_machine_history(self):
        m=self.machines.currentData()
        if m:self.job(partial(self.service.machine_history,self.session,m['MayId']),lambda rows:self.log.setText('\n'.join(f"Bản {r['SoBan']}: {r['TrangThaiMY']} / thực tế {r['MocThucTe'] or 'chưa biết'} / trách nhiệm {r['NguoiChiuTrachNhiem']} / người ghi #{r['NguoiGhiId']} / {r['CanCu']}" for r in rows)))
