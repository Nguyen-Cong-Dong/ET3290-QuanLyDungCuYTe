"""GUI gọi dịch vụ; không đếm lượng hay tự quyết nghiệp vụ ở nút bấm."""
from functools import partial
from uuid import uuid4
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox,QPushButton,QFormLayout,QLabel,QLineEdit,QCheckBox,QTableWidget,QTableWidgetItem,QAbstractItemView,QMessageBox,QHBoxLayout
from et3290.presentation import presets
from et3290.presentation.handover import ExplicitDialog,readonly
from et3290.presentation.dialogs import TimeInput
from et3290.domain.receipt import quantity
from et3290.domain.errors import BusinessError

class IncidentEdit(ExplicitDialog):
    def __init__(self,window,parent,document,part,incident=None):
        super().__init__(window,parent,'Phản ánh của khoa' if part=='K' else 'Phần đối chiếu riêng của KSNK')
        self.service=window.services.incidents_returns;self.document=document;self.part=part;self.incident=incident
        form=QFormLayout();self.body.addLayout(form);self.event=QComboBox();self.event.addItem('Chưa xác định gói/lượt — chưa đếm nhận lại',None)
        for e in document['events']:self.event.addItem(f"{e['MaGoi']} / lượt {e['LuotGiaoId']}",e['LuotGiaoId'])
        if incident:self.event.setCurrentIndex(self.event.findData(incident['LuotGiaoId']));self.event.setEnabled(False)
        self.content=QLineEdit();self.basis=QLineEdit();self.reason=QLineEdit();self.at=TimeInput()
        presets.attach_presets(self.content, presets.INCIDENT_TEMPLATES.get(part, ()))
        presets.attach_presets(self.basis, presets.PAPER_REFS_HANDOVER)
        presets.attach_presets(self.reason, presets.AMEND_REASONS)
        for label,w in [('Gói/lượt đã xác định',self.event),('Nội dung phần '+part,self.content),('Căn cứ nếu có',self.basis),('Mốc thực tế nếu biết UTC+07:00',self.at),('Lý do bổ sung phần đã có',self.reason)]:form.addRow(label,w)
        self.save_button=QPushButton('Ghi phần '+part);self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button)
        self.writes=[self.content,self.basis,self.reason,self.at,self.save_button]+([] if incident else [self.event])
        for w in [self.content,self.basis,self.reason,self.at]:w.textChanged.connect(self.changed)
        self.status.setText('Giữ nội dung trước trong lịch sử; phần K và N độc lập. Không tự tạo nhận lại, thu hồi hoặc kết luận bồi thường.');self.update_buttons()
    def save(self):
        try:at=self.at.value()
        except BusinessError as exc:QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        i=self.incident
        self.job(partial(self.service.incident_write,self.session,str(uuid4()),self.document['header']['PhieuId'],self.content.text(),part=self.part,basis=self.basis.text(),at=at,reason=self.reason.text(),incident_id=i['SuCoId'] if i else None,expected=i['PhienBan'] if i else None,event_id=self.event.currentData()),self.saved)

class ReturnEdit(ExplicitDialog):
    def __init__(self,window,parent,document,event):
        super().__init__(window,parent,'Nhận lại thực tế — đúng nguyên gói và lượt giao')
        self.service=window.services.incidents_returns;self.document=document;self.event=event;r=event['returned'];d=r['content'] if r else {}
        form=QFormLayout();self.body.addLayout(form)
        self.giver=QLineEdit(d.get('NguoiGiao',''));self.receiver=QLineEdit(d.get('NguoiNhan',''));self.at=TimeInput(d.get('MocThucTe'))
        self.location=QLineEdit(d.get('ViTri',''));self.components=QLineEdit(d.get('ThanhPhan',''));self.difference=QLineEdit(d.get('ChenhLech',''));self.basis=QLineEdit(d.get('CanCu',''));self.reason=QLineEdit()
        presets.attach_presets(self.giver, presets.STAFF_CLINICAL)
        presets.attach_presets(self.receiver, presets.STAFF_KSNK_INTAKE_WASH)
        presets.attach_presets(self.location, presets.RETURN_LOCATIONS)
        presets.attach_presets(self.components, presets.RETURN_COMPONENT_NOTES)
        presets.attach_presets(self.basis, presets.PAPER_REFS_HANDOVER + presets.PACKAGING_BASES)
        presets.attach_presets(self.reason, presets.AMEND_REASONS)
        self.wrapping=QComboBox();self.opened=QComboBox()
        for label,value in [('Chưa rõ','CHUA_RO'),('Nguyên vẹn','NGUYEN_VEN'),('Hỏng','HONG')]:self.wrapping.addItem(label,value)
        for label,value in [('Chưa rõ','CHUA_RO'),('Đã mở','CO'),('Chưa mở','KHONG')]:self.opened.addItem(label,value)
        self.wrapping.setCurrentIndex(self.wrapping.findData(d.get('BaoGoi','CHUA_RO')));self.opened.setCurrentIndex(self.opened.findData(d.get('DaMo','CHUA_RO')))
        fields=[('Người khoa giao lại',self.giver),('Người KSNK nhận lại',self.receiver),('Mốc nhận lại UTC+07:00',self.at),('Vị trí KSNK thực tế',self.location),('Bao gói thực tế',self.wrapping),('Đã mở?',self.opened),('Thành phần thực tế (ghi rõ bộ/chiếc)',self.components),('Chênh lệch còn cần đối chiếu (loại, lượng, đơn vị)',self.difference),('Căn cứ nếu có',self.basis),('Lý do ghi/bổ sung',self.reason)]
        for label,w in fields:form.addRow(label,w)
        self.quantity_grid=QTableWidget(0,3);self.quantity_grid.setHorizontalHeaderLabels(['Phân bổ / thành phần','Gói gốc','Thực tế (trống = chưa kiểm)']);self.body.addWidget(self.quantity_grid);self.quantity_rows=[]
        units={x['PhanBoId']:x['SoLuongThucTe'] for x in r.get('units',[])} if r else {};counts={(x['PhanBoId'],x['LoaiDungCuId']):x['SoLuongThucTe'] for x in r.get('counts',[])} if r else {}
        for a in event['allocations']:
            self.quantity_rows.append(('units',a['PhanBoId'],None,units.get(a['PhanBoId']),a['TenLoaiLucDong']+' / '+a['DonVi'],a['SoLuong']))
            for c in a['components']:self.quantity_rows.append(('counts',a['PhanBoId'],c['LoaiDungCuId'],counts.get((a['PhanBoId'],c['LoaiDungCuId'])),c['TenLoaiLucDong']+' / chiếc',c['SoLuong']))
        self.quantity_grid.setRowCount(len(self.quantity_rows))
        for row,(_,_,_,value,label,original) in enumerate(self.quantity_rows):
            readonly(self.quantity_grid,row,0,label);readonly(self.quantity_grid,row,1,original);self.quantity_grid.setItem(row,2,QTableWidgetItem('' if value is None else str(value)))
        self.quantity_grid.resizeColumnsToContents();self.quantity_grid.itemChanged.connect(self.changed)
        self.save_button=QPushButton('Ghi thực tế — chưa xác nhận đối chiếu');self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button)
        self.writes=[w for _,w in fields]+[self.quantity_grid,self.save_button]
        for w in (self.giver,self.receiver,self.at,self.location,self.components,self.difference,self.basis,self.reason):w.textChanged.connect(self.changed)
        self.wrapping.currentIndexChanged.connect(self.changed);self.opened.currentIndexChanged.connect(self.changed)
        self.status.setText(f"{event['MaGoi']} / lượt {event['LuotGiaoId']}; mốc giao hiệu lực {event['MocThucTe']}. Giấy giao theo dõi riêng. Thiếu căn cứ vẫn ghi hiện trạng; không tăng nguồn, không tạo hạn mới.");self.update_buttons()
    def save(self):
        try:at=self.at.value()
        except BusinessError as exc:QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        e=self.event;r=e['returned'];data=dict(giver=self.giver.text(),receiver=self.receiver.text(),at=at,location=self.location.text(),wrapping=self.wrapping.currentData(),opened=self.opened.currentData(),components=self.components.text(),difference=self.difference.text(),basis=self.basis.text(),reason=self.reason.text())
        data.update(units=[],counts=[])
        try:
            for row,(kind,allocation,type_id,_,_,_) in enumerate(self.quantity_rows):
                raw=self.quantity_grid.item(row,2).text().strip();value=int(raw) if raw else None
                if value is not None:quantity(value,'Số lượng thực tế')
                data[kind].append(dict(allocation_id=allocation,amount=value,**(dict(type_id=type_id) if kind=='counts' else {})))
        except (ValueError,BusinessError):QMessageBox.warning(self,'Cần kiểm tra','Lượng thực tế phải là số nguyên không âm; để trống nếu chưa kiểm.');return
        self.job(partial(self.service.record_actual,self.session,str(uuid4()),self.document['header']['PhieuId'],e['LuotGiaoId'],e['GoiId'],e['package_version'],data,return_id=r['NhanLaiId'] if r else None,return_version=r['PhienBan'] if r else None),self.saved)

class ReturnConfirm(ExplicitDialog):
    def __init__(self,window,parent,document,event):
        super().__init__(window,parent,'Xác nhận đối chiếu nhận lại — đúng bản thông tin')
        self.service=window.services.incidents_returns;self.document=document;self.event=event;r=event['returned'];d=r['content']
        self.status.setText(f"{event['MaGoi']} — bản nhận lại {r['SoBan']}: {d['ThanhPhan']}; chênh lệch: {d['ChenhLech'] or 'không ghi'}; lượng: {'; '.join(r.get('quantity_issues',[])) or 'đã đối chiếu khớp'}. Xác nhận không tự cho phép xử lý/giao mới.")
        self.basis=QLineEdit();self.check=QCheckBox('Đã đối chiếu đúng bản, hiện trạng và các căn cứ; không xác nhận thay nội dung thiếu')
        presets.attach_presets(self.basis, presets.RETURN_CONFIRMATION_BASES)
        form=QFormLayout();form.addRow('Căn cứ xác nhận',self.basis);self.body.addLayout(form);self.body.addWidget(self.check)
        self.save_button=QPushButton('Xác nhận đối chiếu');self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button)
        self.writes=[self.basis,self.check,self.save_button];self.basis.textChanged.connect(self.changed);self.check.toggled.connect(self.changed);self.update_buttons()
    def save(self):
        if not self.check.isChecked():QMessageBox.warning(self,'Cần kiểm tra','Chưa xác nhận đã đối chiếu đúng bản.');return
        if QMessageBox.question(self,'Xác nhận','Ghi xác nhận đối chiếu bản đang xem?')!=QMessageBox.StandardButton.Yes:return
        r=self.event['returned'];self.job(partial(self.service.confirm,self.session,str(uuid4()),self.document['header']['PhieuId'],r['NhanLaiId'],r['PhienBan'],r['SoBan'],self.basis.text(),reconciled=True),self.saved)

class IncidentReturnDialog(ExplicitDialog):
    def __init__(self,window):
        super().__init__(window,window,'Sự cố và nhận lại — dữ liệu theo quyền')
        self.service=window.services.incidents_returns;self.document=None;self.receipts=QComboBox();self.body.addWidget(self.receipts)
        self.body.addWidget(QLabel('Các gói đã thực nhận tại khoa — giấy giao theo dõi riêng'))
        self.events=QTableWidget(0,4);self.events.setHorizontalHeaderLabels(['Gói / lượt','Mốc giao hiệu lực','Nhận lại','Đối chiếu']);self.events.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows);self.events.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection);self.body.addWidget(self.events)
        self.body.addWidget(QLabel('Lịch sử thông tin nhận lại của gói/lượt đang chọn'))
        self.return_history=QTableWidget(0,5);self.return_history.setHorizontalHeaderLabels(['Bản nhận lại','Mốc thực tế','Thành phần','Chênh lệch','Căn cứ / lý do']);self.body.addWidget(self.return_history);self.events.itemSelectionChanged.connect(self.show_return_history)
        self.body.addWidget(QLabel('Hồ sơ sự cố và lịch sử hai phần K / N'))
        self.incidents=QComboBox();self.body.addWidget(self.incidents);self.history=QTableWidget(0,5);self.history.setHorizontalHeaderLabels(['Phần / bản','Người ghi','Nội dung','Căn cứ / lý do','Mốc thực tế']);self.body.addWidget(self.history)
        bar=QHBoxLayout();self.body.addLayout(bar);self.report=QPushButton('Ghi phần K');self.reconcile=QPushButton('Ghi phần N');self.actual=QPushButton('Ghi/bổ sung nhận lại');self.confirm_button=QPushButton('Xác nhận đối chiếu');self.refresh=QPushButton('Làm mới')
        for w in [self.report,self.reconcile,self.actual,self.confirm_button,self.refresh]:bar.addWidget(w)
        self.report.clicked.connect(lambda:self.edit_incident('K'));self.reconcile.clicked.connect(lambda:self.edit_incident('N'));self.actual.clicked.connect(self.edit_return);self.confirm_button.clicked.connect(self.confirm_return);self.refresh.clicked.connect(self.refresh_current)
        self.receipts.currentIndexChanged.connect(self.refresh_current);self.incidents.currentIndexChanged.connect(self.show_history);self.reads=[self.receipts,self.events,self.incidents,self.refresh];self.update_buttons()
    def update_buttons(self):
        super().update_buttons()
        if not hasattr(self,'report'):return
        allowed=not(self.busy or self.unknown or self.forbidden or self.reload_required);d=self.document or {}
        for w,k in [(self.report,'can_report'),(self.reconcile,'can_reconcile'),(self.actual,'can_return'),(self.confirm_button,'can_return')]:w.setEnabled(allowed and d.get(k,False))
    def load(self):
        def loaded(rows):
            self.receipts.blockSignals(True);self.receipts.clear()
            for h in rows:self.receipts.addItem(h['MaPhieu'],h['PhieuId'])
            self.receipts.blockSignals(False)
            if rows:self.refresh_current()
            else:self.status.setText('Chưa có phiếu trong quyền sự cố/nhận lại.');self.update_buttons()
        self.job(partial(self.service.list_receipts,self.session),loaded)
    def refresh_current(self,*_):
        if self.busy or self.unknown or self.receipts.currentData() is None:return
        self.document=None;self.update_buttons()
        self.job(partial(self.service.get,self.session,self.receipts.currentData()),self.render)
    def render(self,d):
        self.document=d;self.reload_required=False;self.events.setRowCount(len(d['events']))
        for row,e in enumerate(d['events']):
            r=e['returned'];values=[f"{e['MaGoi']} / {e['LuotGiaoId']}",e['MocThucTe'],f"Bản {r['SoBan']}" if r else 'Còn ở khoa — chưa nhận lại','Đã đối chiếu, chưa xử lý lại' if r and r['confirmation'] else 'Chờ đối chiếu: '+'; '.join(r.get('quantity_issues',[])) if r else '']
            for col,v in enumerate(values):
                readonly(self.events,row,col,v);item=self.events.item(row,col);item.setFlags(item.flags()|Qt.ItemFlag.ItemIsSelectable)
        self.events.resizeColumnsToContents();self.incidents.blockSignals(True);self.incidents.clear();self.incidents.addItem('Tạo hồ sơ sự cố mới',None)
        for i in d['incidents']:self.incidents.addItem(f"Sự cố {i['SuCoId']} / lượt {i['LuotGiaoId'] or 'chưa rõ'}",i)
        self.incidents.blockSignals(False);self.show_history();self.show_return_history();self.status.setText('Dữ liệu đã tải. Phản ánh không tự tạo nhận lại; nhận lại không hoàn tất giấy hoặc tăng nguồn.');self.update_buttons()
    def show_history(self,*_):
        i=self.incidents.currentData();rows=i['history'] if i else [];self.history.setRowCount(len(rows))
        for row,r in enumerate(rows):
            for col,v in enumerate([f"{r['Phan']} / {r['SoBan']}",r['NguoiGhiId'],r['NoiDung'],r['CanCu']+' / '+r['LyDo'],r['MocThucTe']]):readonly(self.history,row,col,v)
        self.history.resizeColumnsToContents()
    def show_return_history(self):
        e=self.selected_event();rows=e.get('return_history',[]) if e else [];self.return_history.setRowCount(len(rows))
        for row,r in enumerate(rows):
            for col,v in enumerate([r['SoBan'],r['MocThucTe'],r['ThanhPhan']+'; '+r.get('quantity_summary',''),r['ChenhLech'],r['CanCu']+' / '+r['LyDo']]):readonly(self.return_history,row,col,v)
        self.return_history.resizeColumnsToContents()
    def selected_event(self):
        row=self.events.currentRow()
        return self.document['events'][row] if self.document and 0<=row<len(self.document['events']) else None
    def run_editor(self,dialog):
        dialog.exec()
        if dialog.saved_result:self.reload_required=True;self.refresh_current()
    def edit_incident(self,part):
        if self.document:self.run_editor(IncidentEdit(self.window,self,self.document,part,self.incidents.currentData()))
    def edit_return(self):
        e=self.selected_event()
        if e:self.run_editor(ReturnEdit(self.window,self,self.document,e))
        else:QMessageBox.information(self,'Chọn lượt','Chọn đúng gói/lượt thực nhận; chưa rõ thì ghi sự cố để đối chiếu.')
    def confirm_return(self):
        e=self.selected_event()
        if e and e['returned']:self.run_editor(ReturnConfirm(self.window,self,self.document,e))
        else:QMessageBox.information(self,'Chưa nhận lại','Cần ghi nhận lại thực tế trước xác nhận đối chiếu.')
