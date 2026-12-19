"""Quyết định, công đoạn và chuẩn bị vòng xử lý lại."""
from functools import partial
from uuid import uuid4
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox,QPushButton,QFormLayout,QLineEdit,QTableWidget,QTableWidgetItem,QMessageBox,QHBoxLayout,QLabel
from et3290.presentation import presets
from et3290.presentation.handover import ExplicitDialog,readonly
from et3290.presentation.dialogs import TimeInput
from et3290.application.processing import STAGES,STAGE_NAMES
from et3290.domain.receipt import quantity
from et3290.domain.errors import BusinessError

class DecisionEdit(ExplicitDialog):
    def __init__(self,window,parent,document):
        super().__init__(window,parent,'Quyết định xử lý lại — một gói, không tăng nguồn')
        self.service=window.services.reprocessing;self.document=document;form=QFormLayout();self.body.addLayout(form)
        self.branch=QComboBox();self.branch.addItem('Chọn nhánh',None);self.branch.addItem('Chưa mở — giữ mã, xử lý lại','GIU_MA');self.branch.addItem('Đã mở — đóng lại một mã kế tiếp','DONG_LAI')
        self.opened=QComboBox();self.opened.addItem('Chọn hiện trạng',None);self.opened.addItem('Chưa mở','KHONG');self.opened.addItem('Đã mở','CO')
        self.condition=QLineEdit();self.basis=QLineEdit();self.person=QLineEdit();self.at=TimeInput()
        presets.attach_presets(self.condition, presets.REPROCESSING_CONDITIONS)
        presets.attach_presets(self.basis, presets.REPROCESSING_BASES)
        presets.attach_presets(self.person, presets.STAFF_KSNK_INTAKE_WASH)
        fields=[('Nhánh quyết định',self.branch),('Hiện trạng đã mở?',self.opened),('Hiện trạng thực tế',self.condition),('Căn cứ quyết định',self.basis),('Người thực hiện thực tế',self.person),('Mốc thực tế UTC+07:00',self.at)]
        for label,w in fields:form.addRow(label,w)
        self.save_button=QPushButton('Ghi quyết định');self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button);self.writes=[w for _,w in fields]+[self.save_button]
        for w in (self.condition,self.basis,self.person,self.at):w.textChanged.connect(self.changed)
        self.branch.currentIndexChanged.connect(self.changed);self.opened.currentIndexChanged.connect(self.changed);self.status.setText('Gói đã giao cần nhận lại và đối chiếu đúng bản. Chưa giao nhưng không đạt/hỏng không cần nhận lại giả. Ghi quyết định chưa tự tạo mã kế tiếp hoặc mẻ mới.');self.update_buttons()
    def save(self):
        try:at=self.at.value()
        except BusinessError as exc:QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        p=self.document['header'];self.job(partial(self.service.decide,self.session,str(uuid4()),p['GoiId'],p['PhienBan'],branch=self.branch.currentData(),opened=self.opened.currentData(),condition=self.condition.text(),basis=self.basis.text(),person=self.person.text(),at=at),self.saved)

class StageEdit(ExplicitDialog):
    def __init__(self,window,parent,document,decision):
        super().__init__(window,parent,'Ghi công đoạn riêng theo quyết định xử lý lại')
        self.service=window.services.reprocessing;self.document=document;self.decision=decision;form=QFormLayout();self.body.addLayout(form)
        self.kind=QComboBox()
        for k in STAGES:self.kind.addItem(STAGE_NAMES[k],k)
        self.person=QLineEdit();self.start=TimeInput();self.end=TimeInput();self.result=QLineEdit();self.basis=QLineEdit();self.missing=QLineEdit();self.reason=QLineEdit()
        presets.attach_presets(self.person, presets.STAFF_KSNK_INTAKE_WASH)
        suggestions = presets.attach_presets(self.result, lambda: presets.STAGE_RESULTS.get(self.kind.currentData(), ()))
        self.kind.currentIndexChanged.connect(suggestions.refresh)
        presets.attach_presets(self.basis, presets.STAGE_BASES)
        presets.attach_presets(self.missing, presets.STAGE_MISSING_ISSUES)
        presets.attach_presets(self.reason, presets.AMEND_REASONS)
        fields=[('Công đoạn',self.kind),('Người thực hiện',self.person),('Bắt đầu UTC+07:00 nếu biết',self.start),('Kết thúc UTC+07:00 nếu biết',self.end),('Kết quả thực tế',self.result),('Căn cứ nếu có',self.basis),('Điểm thiếu/bất thường',self.missing),('Lý do bổ sung bản đã có',self.reason)]
        for label,w in fields:form.addRow(label,w)
        self.save_button=QPushButton('Ghi thực tế');self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button);self.writes=[w for _,w in fields]+[self.save_button]
        for w in (self.person,self.start,self.end,self.result,self.basis,self.missing,self.reason):w.textChanged.connect(self.changed)
        self.kind.currentIndexChanged.connect(self.changed);self.status.setText('Thiếu căn cứ vẫn ghi thực tế; đối chiếu đủ điều kiện là lệnh riêng. Không sửa công đoạn nguồn của các gói khác.');self.update_buttons()
    def save(self):
        try:start=self.start.value();end=self.end.value()
        except BusinessError as exc:QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        d=self.decision;self.job(partial(self.service.record_stage,self.session,str(uuid4()),self.document['header']['GoiId'],d['QuyetDinhId'],d['PhienBan'],self.kind.currentData(),person=self.person.text(),start=start,end=end,result=self.result.text(),basis=self.basis.text(),missing=self.missing.text(),reason=self.reason.text()),self.saved)

class StageReview(ExplicitDialog):
    def __init__(self,window,parent,document,decision):
        super().__init__(window,parent,'Đối chiếu đúng các bản công đoạn xử lý lại')
        self.service=window.services.reprocessing;self.document=document;self.decision=decision;self.basis=QLineEdit();form=QFormLayout();form.addRow('Căn cứ đối chiếu',self.basis);self.body.addLayout(form)
        presets.attach_presets(self.basis, presets.STAGE_BASES)
        self.status.setText('; '.join(decision['issues']) or 'Đối chiếu dữ liệu nguồn và đúng ba bản công đoạn; chưa mở mẻ mới hoặc cấp kết luận chất lượng.')
        self.save_button=QPushButton('Đối chiếu công đoạn');self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button);self.writes=[self.basis,self.save_button];self.basis.textChanged.connect(self.changed);self.update_buttons()
    def save(self):
        if QMessageBox.question(self,'Đối chiếu','Ghi xác nhận đối chiếu các bản đang xem?')!=QMessageBox.StandardButton.Yes:return
        d=self.decision;self.job(partial(self.service.review_stages,self.session,str(uuid4()),self.document['header']['GoiId'],d['QuyetDinhId'],d['PhienBan'],self.basis.text()),self.saved)

class RepackCompare(ExplicitDialog):
    def __init__(self,window,parent,document,decision):
        super().__init__(window,parent,'Đối chiếu mở đóng lại — giữ chênh lệch, chưa tạo mã')
        self.service=window.services.reprocessing;self.document=document;self.decision=decision;self.basis=QLineEdit();self.reason=QLineEdit();self.at=TimeInput();form=QFormLayout()
        presets.attach_presets(self.basis, presets.PACKAGING_BASES)
        presets.attach_presets(self.reason, presets.AMEND_REASONS)
        for label,w in [('Căn cứ nếu có',self.basis),('Lý do ghi/bổ sung',self.reason),('Mốc thực tế UTC+07:00',self.at)]:form.addRow(label,w)
        self.body.addLayout(form);self.grid=QTableWidget(0,3);self.grid.setHorizontalHeaderLabels(['Lượng phân bổ / thành phần','Gói gốc','Thực tế (trống = chưa kiểm)']);self.body.addWidget(self.grid);self.rows=[]
        old=decision['comparisons'][-1] if decision['comparisons'] else None;units={r['PhanBoId']:r['SoLuongThucTe'] for r in old['units']} if old else {};counts={(r['PhanBoId'],r['LoaiDungCuId']):r['SoLuongThucTe'] for r in old['counts']} if old else {}
        for a in document['allocations']:
            self.rows.append(('units',a['PhanBoId'],None,a['TenLoaiLucDong']+' / '+{'BO':'bộ','CHIEC':'chiếc'}[a['DonVi']],a['SoLuong'],units.get(a['PhanBoId'])))
            for c in a['components']:self.rows.append(('counts',a['PhanBoId'],c['LoaiDungCuId'],'Thành phần '+c['TenLoaiLucDong']+' / chiếc',c['SoLuong'],counts.get((a['PhanBoId'],c['LoaiDungCuId']))))
        self.grid.setRowCount(len(self.rows))
        for row,(_,_,_,name,amount,value) in enumerate(self.rows):
            readonly(self.grid,row,0,name);readonly(self.grid,row,1,amount);self.grid.setItem(row,2,QTableWidgetItem('' if value is None else str(value)))
        self.grid.resizeColumnsToContents();self.grid.itemChanged.connect(self.changed);self.save_button=QPushButton('Lưu bản đối chiếu');self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button)
        self.writes=[self.basis,self.reason,self.at,self.grid,self.save_button]
        for w in (self.basis,self.reason,self.at):w.textChanged.connect(self.changed)
        self.status.setText('Thiếu/sai lệch được giữ trong lịch sử và chặn chuyển mã. Không sửa lượng nguồn hoặc ép khớp. D1 chưa xuất bản gói kế tiếp.');self.update_buttons()
    def save(self):
        units=[];counts=[]
        try:
            at=self.at.value()
            for row,(kind,allocation,type_id,_,_,_) in enumerate(self.rows):
                raw=self.grid.item(row,2).text().strip();value=int(raw) if raw else None
                if value is not None:quantity(value,'Lượng thực tế')
                (units if kind=='units' else counts).append(dict(allocation_id=allocation,amount=value,**(dict(type_id=type_id) if kind=='counts' else {})))
        except (ValueError,BusinessError) as exc:QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        d=self.decision;self.job(partial(self.service.compare,self.session,str(uuid4()),self.document['header']['GoiId'],d['QuyetDinhId'],d['PhienBan'],units=units,counts=counts,basis=self.basis.text(),reason=self.reason.text(),at=at),self.saved)

class PrepareEdit(ExplicitDialog):
    def __init__(self,window,parent,document,decision):
        super().__init__(window,parent,'Hoàn tất chuẩn bị — giữ mã hoặc chuyển một–một')
        self.service=window.services.reprocessing;self.document=document;self.decision=decision;self.basis=QLineEdit();self.at=TimeInput();self.person=QLineEdit();self.wrapping=QLineEdit();form=QFormLayout();self.body.addLayout(form)
        presets.attach_presets(self.basis, presets.PREPARATION_BASES)
        presets.attach_presets(self.person, presets.STAFF_KSNK_PACK)
        presets.attach_presets(self.wrapping, presets.WRAPPING_TYPES)
        for label,w in [('Căn cứ chuẩn bị',self.basis),('Mốc thực tế UTC+07:00',self.at),('Người đóng lại (nhánh đóng lại)',self.person),('Mô tả bao gói mới (nhánh đóng lại)',self.wrapping)]:form.addRow(label,w)
        self.save_button=QPushButton('Hoàn tất chuẩn bị / chuyển mã');self.save_button.clicked.connect(self.save);self.body.addWidget(self.save_button);self.writes=[self.basis,self.at,self.person,self.wrapping,self.save_button]
        for w in (self.basis,self.at,self.person,self.wrapping):w.textChanged.connect(self.changed)
        self.status.setText('Giữ nguồn/lượng và lịch sử. Nhánh đóng lại kết thúc mã cũ, tạo đúng một mã kế tiếp; chưa có mẻ mới, kết luận hoặc hạn mới.');self.update_buttons()
    def save(self):
        try:at=self.at.value()
        except BusinessError as exc:QMessageBox.warning(self,'Cần kiểm tra',str(exc));return
        if QMessageBox.question(self,'Hoàn tất chuẩn bị','Ghi đúng nhánh và các căn cứ đang xem? Nhánh đóng lại sẽ kết thúc mã cũ và tạo mã kế tiếp.')!=QMessageBox.StandardButton.Yes:return
        d=self.decision;self.job(partial(self.service.prepare,self.session,str(uuid4()),self.document['header']['GoiId'],d['QuyetDinhId'],d['PhienBan'],basis=self.basis.text(),at=at,person=self.person.text(),wrapping=self.wrapping.text()),self.saved)

class ReprocessingDialog(ExplicitDialog):
    def __init__(self,window):
        super().__init__(window,window,'Quyết định và hồ sơ xử lý lại — theo quyền')
        self.service=window.services.reprocessing;self.document=None;self.packages=QComboBox();self.decisions=QComboBox();self.body.addWidget(self.packages);self.body.addWidget(self.decisions)
        self.body.addWidget(QLabel('Công đoạn riêng và lịch sử bổ sung'));self.stages=QTableWidget(0,5);self.stages.setHorizontalHeaderLabels(['Công đoạn/bản','Người thực hiện','Bắt đầu/kết thúc','Kết quả/căn cứ','Điểm thiếu/lý do']);self.body.addWidget(self.stages)
        self.body.addWidget(QLabel('Các bản đối chiếu mở đóng lại'));self.comparisons=QTableWidget(0,3);self.comparisons.setHorizontalHeaderLabels(['Bản','Kết quả đối chiếu','Căn cứ/lý do']);self.body.addWidget(self.comparisons)
        bar=QHBoxLayout();self.body.addLayout(bar);self.create_button=QPushButton('Lập quyết định');self.stage_button=QPushButton('Ghi công đoạn');self.review_button=QPushButton('Đối chiếu công đoạn');self.compare_button=QPushButton('Đối chiếu mở đóng lại');self.prepare_button=QPushButton('Chuẩn bị / chuyển mã');self.refresh=QPushButton('Làm mới')
        for w in (self.create_button,self.stage_button,self.review_button,self.compare_button,self.prepare_button,self.refresh):bar.addWidget(w)
        self.create_button.clicked.connect(lambda:self.edit('create'));self.stage_button.clicked.connect(lambda:self.edit('stage'));self.review_button.clicked.connect(lambda:self.edit('review'));self.compare_button.clicked.connect(lambda:self.edit('compare'));self.prepare_button.clicked.connect(lambda:self.edit('prepare'));self.refresh.clicked.connect(self.refresh_current);self.packages.currentIndexChanged.connect(self.refresh_current);self.decisions.currentIndexChanged.connect(self.show_decision)
        self.reads=[self.packages,self.decisions,self.refresh];self.update_buttons()
    def update_buttons(self):
        super().update_buttons()
        if not hasattr(self,'create_button'):return
        ready=not(self.busy or self.unknown or self.forbidden or self.reload_required) and self.document is not None;d=self.decisions.currentData()
        self.create_button.setEnabled(ready and self.document['header'].get('TrangThaiGO','GO-01')=='GO-01' and not self.document.get('pending_preparation') and not any(x['TrangThaiQD']=='QD-01' for x in self.document['decisions'])) if ready else self.create_button.setEnabled(False)
        active=ready and d and d['TrangThaiQD']=='QD-01'
        self.prepare_button.setEnabled(bool(active and (d['Nhanh']=='GIU_MA' or self.document['can_repack'])))
        self.stage_button.setEnabled(bool(active and self.document['can_stage']));self.review_button.setEnabled(bool(active and self.document['can_stage']));self.compare_button.setEnabled(bool(active and self.document['can_repack'] and d['Nhanh']=='DONG_LAI'))
    def load(self):
        def loaded(rows):
            self.packages.blockSignals(True);self.packages.clear()
            for p in rows:self.packages.addItem(p['MaPhieu']+' / '+p['MaGoi'],p['GoiId'])
            self.packages.blockSignals(False)
            if rows:self.refresh_current()
            else:self.status.setText('Chưa có gói trong quyền xử lý lại.')
        self.job(partial(self.service.list,self.session),loaded)
    def refresh_current(self,*_):
        if self.busy or self.unknown or self.packages.currentData() is None:return
        self.document=None;self.job(partial(self.service.get,self.session,self.packages.currentData()),self.render)
    def render(self,d):
        self.document=d;self.reload_required=False;self.decisions.blockSignals(True);self.decisions.clear()
        for q in d['decisions']:self.decisions.addItem(f"Quyết định {q['QuyetDinhId']} / {'Giữ mã' if q['Nhanh']=='GIU_MA' else 'Đóng lại'}",q)
        self.decisions.setCurrentIndex(self.decisions.count()-1);self.decisions.blockSignals(False);self.show_decision();self.update_buttons()
    def show_decision(self,*_):
        d=self.decisions.currentData();rows=d['stages'] if d else [];self.stages.setRowCount(len(rows))
        for row,r in enumerate(rows):
            for col,v in enumerate([STAGE_NAMES[r['LoaiCongDoan']]+' / '+str(r['SoBan']),r['NguoiThucHien'],f"{r['BatDauThucTe']} / {r['KetThucThucTe']}",r['KetQua']+' / '+r['CanCu'],r['DiemThieu']+' / '+r['LyDo']]):readonly(self.stages,row,col,v)
        comparisons=d['comparisons'] if d else [];self.comparisons.setRowCount(len(comparisons))
        for row,r in enumerate(comparisons):
            for col,v in enumerate([r['SoBan'],'; '.join(r['issues']) or 'Khớp lượng/thành phần',r['CanCu']+' / '+r['LyDo']]):readonly(self.comparisons,row,col,v)
        self.stages.resizeColumnsToContents();self.comparisons.resizeColumnsToContents();self.status.setText(('Đã đối chiếu công đoạn; chưa mở mẻ mới.' if d and d['stages_reviewed'] else '; '.join(d['issues']) if d else 'Chưa có quyết định; chưa đủ căn cứ chuẩn bị vòng xử lý mới.'));self.update_buttons()
        if self.document and self.document.get('preparations'):
            family=' → '.join(x['MaGoi'] for x in self.document.get('chain',[]));rows=self.document['preparations'];self.status.setText('Chuỗi mã: '+family+'; gói đích đã chuẩn bị: '+', '.join('GO-'+str(x['GoiId']) for x in rows)+'. Mẻ, chất lượng và lưu giữ mới theo dõi riêng. '+'; '.join('Nguồn '+str(t['source_id'])+': giao đầu '+str(t['first_delivery'])+', các lượt giao '+str(t['delivered'])+', nhận lại theo lượng gói '+str(t['returned'])+' '+{'BO':'bộ','CHIEC':'chiếc'}[t['unit']] for t in self.document.get('trace',{}).get('totals',[])))
    def edit(self,kind):
        if not self.document:return
        q=self.decisions.currentData()
        if kind!='create' and not q:return
        cls={'create':DecisionEdit,'stage':StageEdit,'review':StageReview,'compare':RepackCompare,'prepare':PrepareEdit}[kind]
        dialog=cls(self.window,self,self.document,*([] if kind=='create' else [q]));dialog.exec()
        if dialog.saved_result:self.reload_required=True;self.refresh_current()
