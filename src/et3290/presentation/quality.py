"""T đánh giá đúng hồ sơ đã gửi; không sửa giám sát hoặc tự suy đạt."""
from functools import partial
from uuid import uuid4
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox,QPushButton,QHBoxLayout,QLabel,QTableWidget,QTableWidgetItem,QMessageBox
from et3290.presentation import presets
from et3290.presentation.cycles import WorkDialog,KINDS,BIO


class QualityContentDialog(WorkDialog):
    def __init__(self,window,parent,cycle_id):
        super().__init__(window,parent,'Đánh giá chất lượng — T xác nhận đúng nội dung và phạm vi')
        self.service=window.services.quality;self.cycle_id=cycle_id;self.document=None
        self.summary=QLabel();self.summary.setWordWrap(True);self.summary.setTextFormat(Qt.TextFormat.PlainText);self.body.addWidget(self.summary)
        self.results=QTableWidget(0,5);self.results.setHorizontalHeaderLabels(['Phạm vi','Loại','Sinh học','Kết quả','Căn cứ']);self.body.addWidget(self.results)
        self.grid=QTableWidget(0,5);self.grid.setHorizontalHeaderLabels(['Chọn gói','Khoa','Kết luận','Căn cứ kết luận','Điểm cần đối chiếu']);self.body.addWidget(self.grid)
        self.preset_button = presets.attach_row_presets(self.body, self.grid, self.basis_presets)
        row=QHBoxLayout();self.save_button=QPushButton('Xác nhận kết luận đã chọn');self.refresh_button=QPushButton('Làm mới')
        self.save_button.clicked.connect(self.save);self.refresh_button.clicked.connect(self.refresh)
        row.addWidget(self.save_button);row.addWidget(self.refresh_button);self.body.addLayout(row)
        self.writes=[self.grid,self.preset_button,self.save_button];self.reads=[self.refresh_button];self.grid.itemChanged.connect(self.changed);self.update_buttons()

    def basis_presets(self, row):
        conclusion = self.grid.cellWidget(row, 2).currentData()
        basis = presets.QUALITY_BASES.get(conclusion)
        return ((basis, 3, basis),) if basis else ()

    def load(self):self.job(partial(self.service.get,self.session,self.cycle_id),self.loaded)
    def loaded(self,data):
        self.loading=True;self.document=data;self.reload_required=False;self.grid.setRowCount(0);self.results.setRowCount(0)
        n=data['content'];h=data['header']
        if n:
            self.summary.setText(f"{h['MaChuTrinh']} — bản nội dung {n['SoBan']}\nNgười vận hành: {n['NguoiVanHanh'] or 'Chưa biết'}; bắt đầu: {n['BatDauThucTe'] or 'Chưa biết'}; kết thúc: {n['KetThucThucTe'] or 'Chưa biết'}\nNhiệt độ: {n['NhietDo']} {n['DonViNhietDo'] or ''}; thời gian máy: {n['ThoiGian']} {n['DonViThoiGian'] or ''}\nBiểu đồ: {n['BieuDo']}; căn cứ: {n['CanCu'] or ''}; bất thường: {n['BatThuong'] or ''}")
            for r in n['results']:
                i=self.results.rowCount();self.results.insertRow(i)
                scope='Chung mẻ' if r['LanXuLyId'] is None else next((p['MaGoi'] for p in data['packages'] if p['LanXuLyId']==r['LanXuLyId']),'Gói trong phạm vi')
                for j,v in enumerate([scope,KINDS[r['Loai']],BIO.get(r['TrangThaiSH'],''),r['KetQua'] or '',r['CanCu'] or '']):
                    item=QTableWidgetItem(str(v));item.setFlags(Qt.ItemFlag.ItemIsEnabled);self.results.setItem(i,j,item)
        else:self.summary.setText(h['MaChuTrinh']+' — chưa có bản nội dung để đánh giá.')
        for i,p in enumerate(data['packages']):
            self.grid.insertRow(i);assessed=p.get('assessment')
            check=QTableWidgetItem(p['MaGoi']);check.setFlags(Qt.ItemFlag.ItemIsEnabled | (Qt.ItemFlag.ItemIsUserCheckable if not assessed else Qt.ItemFlag.NoItemFlags));check.setCheckState(Qt.CheckState.Unchecked);self.grid.setItem(i,0,check)
            item=QTableWidgetItem(str(p['KhoaId']));item.setFlags(Qt.ItemFlag.ItemIsEnabled);self.grid.setItem(i,1,item)
            combo=QComboBox();combo.addItem('Chưa chọn',None);combo.addItem('Đạt','CL-02');combo.addItem('Không đạt','CL-03');combo.setEnabled(not assessed);combo.currentIndexChanged.connect(self.changed);self.grid.setCellWidget(i,2,combo)
            if assessed:combo.setCurrentIndex(combo.findData(assessed.get('KetLuan')))
            basis=QTableWidgetItem('' if not assessed else str(assessed.get('CanCu','')))
            if assessed:basis.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.grid.setItem(i,3,basis)
            notes='Đã có kết luận; không sửa trực tiếp' if assessed else '; '.join(p.get('issues',[]))
            if assessed and n and assessed.get('NoiDungChuTrinhId') not in (None,n['NoiDungChuTrinhId']):notes+='; căn cứ hiệu lực ở nội dung '+str(assessed['NoiDungChuTrinhId'])+' đã đánh giá lại, khác bản mẻ gốc đang hiển thị'
            item=QTableWidgetItem(notes);item.setFlags(Qt.ItemFlag.ItemIsEnabled);self.grid.setItem(i,4,item)
        self.results.resizeColumnsToContents();self.grid.resizeColumnsToContents()
        self.status.setText('\n'.join(data.get('issues',[])) or 'Chọn rõ gói, kết luận và căn cứ. Đạt chưa đồng nghĩa đủ điều kiện bàn giao.')
        self.loading=False;self.dirty=False

    def save(self):
        if not self.document:return
        selected=[(i,p) for i,p in enumerate(self.document['packages']) if self.grid.item(i,0).checkState()==Qt.CheckState.Checked and not p.get('assessment')]
        if not selected:QMessageBox.information(self,'Chưa chọn gói','Chọn ít nhất một gói trong phạm vi cần đánh giá.');return
        decisions=[dict(run_id=p['LanXuLyId'],conclusion=self.grid.cellWidget(i,2).currentData(),basis=self.grid.item(i,3).text()) for i,p in selected]
        if any(not d['conclusion'] or not d['basis'].strip() for d in decisions):
            QMessageBox.warning(self,'Thiếu kết luận/căn cứ','Chọn kết luận và nhập căn cứ cho từng gói đang chọn.');return
        if QMessageBox.question(self,'Xác nhận chất lượng','Xác nhận kết luận trên đúng bản nội dung đang xem cho các gói đã chọn? Kết luận sẽ được lưu và không sửa trực tiếp.')!=QMessageBox.StandardButton.Yes:return
        n=self.document['content'];versions={p['LanXuLyId']:p['PhienBan'] for _,p in selected}
        self.job(partial(self.service.confirm,self.session,str(uuid4()),self.cycle_id,n['NoiDungChuTrinhId'] if n else None,versions,decisions),self.saved)

    def saved(self,result):
        self.saved_result=result;self.dirty=False;self.unknown=None;self.reload_required=True;self.status.setText(result['message']);self.load()
    def refresh(self):
        if self.choose_leave():self.load()
    def clear_draft(self):
        self.loading=True
        for i in range(self.grid.rowCount()):
            self.grid.item(i,0).setCheckState(Qt.CheckState.Unchecked);self.grid.cellWidget(i,2).setCurrentIndex(0)
            if self.grid.item(i,3).flags() & Qt.ItemFlag.ItemIsEditable:self.grid.item(i,3).setText('')
        self.loading=False;self.dirty=False
    def choose_leave(self,closing=False):
        if self.busy or self.unknown:return super().choose_leave(closing)
        if not self.dirty:return True
        box=QMessageBox(self);box.setWindowTitle('Kết luận chưa xác nhận');box.setText('Kết luận chỉ được ghi bằng nút Xác nhận riêng. Bỏ lựa chọn đang nhập hay ở lại?')
        discard=box.addButton('Bỏ thay đổi',QMessageBox.ButtonRole.DestructiveRole);stay=box.addButton('Ở lại',QMessageBox.ButtonRole.RejectRole);box.setDefaultButton(stay);box.exec()
        if box.clickedButton()==discard:self.clear_draft();return True
        return False


class QualityDialog(WorkDialog):
    def __init__(self,window):
        super().__init__(window,window,'Hồ sơ chờ đánh giá — chỉ trong phạm vi T được cấp')
        self.service=window.services.quality;self.cycles=QComboBox();self.body.addWidget(self.cycles)
        row=QHBoxLayout();self.open_button=QPushButton('Xem / xác nhận chất lượng');self.refresh_button=QPushButton('Làm mới')
        self.open_button.clicked.connect(self.open);self.refresh_button.clicked.connect(self.load);row.addWidget(self.open_button);row.addWidget(self.refresh_button);self.body.addLayout(row)
        self.reads=[self.cycles,self.open_button,self.refresh_button];self.update_buttons()
    def load(self):self.job(partial(self.service.list_waiting,self.session),self.loaded)
    def loaded(self,rows):
        self.cycles.clear()
        for r in rows:self.cycles.addItem(r['MaChuTrinh'],r['ChuTrinhId'])
        self.status.setText('Danh sách chỉ hiển thị hồ sơ thuộc phạm vi được phân công. Kết luận không tự tạo lưu giữ hoặc bàn giao.')
    def open(self):
        identifier=self.cycles.currentData()
        if identifier:
            dialog=QualityContentDialog(self.window,self,identifier);dialog.load();dialog.exec();self.load()
