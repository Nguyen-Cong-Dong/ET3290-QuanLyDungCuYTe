"""Đề nghị và đánh giá lại là hai ý định, chạy qua worker hiện hành."""
from copy import deepcopy
from functools import partial
from uuid import uuid4
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox,QPushButton,QHBoxLayout,QMessageBox
from et3290.presentation.cycles import WorkDialog,CycleContentDialog
from et3290.presentation.quality import QualityContentDialog
from et3290.presentation import presets
from et3290.domain.errors import BusinessError


class MonitoringEditDialog(CycleContentDialog):
    def __init__(self,window,parent,cycle,document,proposal=None,base=None):
        super().__init__(window,parent,cycle)
        self.service=window.services.monitoring;self.source=document;self.proposal=proposal
        self.base_id=proposal['version']['NoiDungGocId'] if proposal else base['NoiDungChuTrinhId']
        self.setWindowTitle('N đề nghị sửa giám sát — giữ bản mẻ và kết luận cũ')
        self.save_button.setText('Lưu đề nghị sửa giám sát');self.submit_button.hide()
        n=proposal['content'] if proposal else base
        d=dict(header=document['header'],content=n,machine=document['machine'],
               packages=[r for r in document['packages'] if r['can_edit']],history=[n],issues=[])
        self.loaded(deepcopy(d))
        self.summary.setText(document['header']['MaChuTrinh']+f' — gốc {self.base_id}; bản nhập ứng viên {n["SoBan"]}\nLưu đề nghị chưa đổi kết luận; sửa dữ liệu chung cần quyền trên toàn phạm vi ảnh hưởng.')
        self.status.setText('Lưu tạo bản đề nghị riêng. Chỉ T được đánh giá lại hoặc kết thúc không áp dụng.')
        self.update_buttons()

    def load(self):
        # Sau lưu phải lấy lại phiên bản máy chủ, không tái sử dụng bản nhập cũ.
        self.job(partial(self.service.get,self.session,self.cycle_id),self.reloaded)

    def reloaded(self,d):
        self.source=d;self.reload_required=False
        self.status.setText('Đã tải hồ sơ mới. Đóng cửa sổ và chọn đề nghị/bản căn cứ để tiếp tục.');self.dirty=False
        self.writes=[]
        for w in [*self.fields,self.chart,self.scope,self.kind,self.add_button,self.remove_button,self.grid,self.preset_button,self.save_button]:w.setEnabled(False)
        if self.leaving:self.leaving=False;self.accept()

    def saved(self,result):
        self.saved_result=result;self.dirty=False;self.unknown=None;self.reload_required=True
        self.status.setText(result['message']);self.load()

    def save(self):
        try:
            d=dict(operator=self.operator.text(),start=self.start.value(),end=self.end.value(),temperature=self.temperature.text(),
              temperature_unit=self.temperature_unit.text(),duration=self.duration.text(),duration_unit=self.duration_unit.text(),
              chart=self.chart.currentData(),basis=self.basis.text(),abnormal=self.abnormal.text())
        except BusinessError as exc:
            self.leaving=False;QMessageBox.warning(self,'Cần đối chiếu',str(exc));return
        results=[dict(kind=k,run_id=r,bio=self.grid.cellWidget(i,2).currentData() if k=='SINH_HOC' else None,
                      result=self.grid.item(i,3).text(),basis=self.grid.item(i,4).text()) for i,(k,r) in enumerate(self.row_keys)]
        p=self.proposal
        self.job(partial(self.service.propose,self.session,str(uuid4()),self.cycle_id,self.source['header']['PhienBan'],
          self.base_id,d,results,self.reason.text(),p['DeNghiId'] if p else None,p['PhienBan'] if p else None),self.saved)


class MonitoringDecisionDialog(QualityContentDialog):
    def __init__(self,window,parent,cycle,document,proposal):
        super().__init__(window,parent,cycle)
        self.service=window.services.monitoring;self.source=document;self.proposal=proposal
        self.setWindowTitle('T đánh giá lại / không áp dụng — đúng bản đề nghị và phạm vi')
        self.save_button.setText('Xác nhận đánh giá lại');self.refresh_button.hide()
        self.dismiss_button=QPushButton('Kết thúc không áp dụng phần đã chọn');self.dismiss_button.clicked.connect(self.dismiss)
        self.body.addWidget(self.dismiss_button);self.writes.append(self.dismiss_button)
        self.present(document,proposal)

    def basis_presets(self, row):
        basis = presets.QUALITY_BASES["DISMISS"]
        return (*super().basis_presets(row), (basis, 3, basis))

    def present(self,d,p):
        rows=[]
        for r in d['packages']:
            s=next((s for s in p['scope'] if s['LanXuLyId']==r['LanXuLyId']),None)
            if not s or not r['can_decide']:continue
            row=deepcopy(r);old=row['assessment'];row['assessment']=(old or dict(KetLuan=None,CanCu=s.get('CanCuQuyetDinh') or '')) if s['Loai'] else None
            row['issues']=[f'Căn cứ hiệu lực: đánh giá {old["DanhGiaId"]}, nội dung {old["NoiDungChuTrinhId"]}' if old else 'Chưa có kết luận cũ',
              'Đã giao: chỉ đối chiếu hồ sơ, không tự thu hồi/nhận lại.' if r['delivered'] else 'Gói chưa giao.']
            rows.append(row)
        super().loaded(dict(header=d['header'],content=p['content'],packages=rows,issues=[]))
        for i,r in enumerate(rows):
            s=next(s for s in p['scope'] if s['LanXuLyId']==r['LanXuLyId'])
            self.grid.item(i,4).setText('; '.join(r['issues'])+' | '+(s['Loai']+': '+(s.get('CanCuQuyetDinh') or '') if s['Loai'] else 'Chưa quyết định đề nghị này'))
            self.grid.item(i,4).setToolTip(self.grid.item(i,4).text())
        self.summary.setText(f'{d["header"]["MaChuTrinh"]} — đề nghị {p["DeNghiId"]}, bản {p["SoBan"]}; gốc {p["version"]["NoiDungGocId"]}\n'+self.summary.text())
        self.status.setText('Chọn rõ kết luận/căn cứ. Không áp dụng giữ kết luận cũ; mỗi quyết định chỉ kết thúc hạn chế của đề nghị này trên phần đã chọn.')

    def save(self):self.decide(False)
    def dismiss(self):self.decide(True)
    def decide(self,dismiss):
        selected=[(i,r) for i,r in enumerate(self.document['packages']) if not r.get('assessment') and self.grid.item(i,0).checkState()==Qt.CheckState.Checked]
        if not selected:QMessageBox.information(self,'Chưa chọn','Chọn ít nhất một lần xử lý chưa quyết định.');return
        decisions=[dict(run_id=r['LanXuLyId'],conclusion=self.grid.cellWidget(i,2).currentData(),basis=self.grid.item(i,3).text()) for i,r in selected]
        if any(not d['basis'].strip() or (not dismiss and not d['conclusion']) for d in decisions):QMessageBox.warning(self,'Thiếu căn cứ','Nhập căn cứ từng phần và chọn kết luận khi đánh giá lại.');return
        if QMessageBox.question(self,'Quyết định T','Ghi quyết định trên đúng bản đề nghị đang xem? Không sửa/xóa kết luận cũ.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        p=self.proposal
        self.job(partial(self.service.decide,self.session,str(uuid4()),self.cycle_id,p['DeNghiId'],p['PhienBan'],p['version']['NoiDungUngVienId'],
          {r['LanXuLyId']:r['PhienBan'] for _,r in selected},decisions,dismiss=dismiss),self.saved)

    def load(self):self.job(partial(self.service.get,self.session,self.cycle_id),self.reloaded)
    def reloaded(self,d):
        p=next(p for p in d['proposals'] if p['DeNghiId']==self.proposal['DeNghiId'])
        self.source=d;self.proposal=p;self.present(d,p);self.reload_required=False


class MonitoringDialog(WorkDialog):
    def __init__(self,window):
        super().__init__(window,window,'Sửa giám sát và đánh giá lại — quyền được cấp')
        self.service=window.services.monitoring;self.cycles=QComboBox();self.proposals=QComboBox();self.bases=QComboBox();self.data=None
        for w in (self.cycles,self.proposals,self.bases):self.body.addWidget(w)
        row=QHBoxLayout();self.fetch_button=QPushButton('Tải mẻ');self.new_button=QPushButton('N lập / bổ sung đề nghị');self.decide_button=QPushButton('T xem / quyết định');self.refresh_button=QPushButton('Làm mới danh sách')
        self.fetch_button.clicked.connect(self.fetch);self.new_button.clicked.connect(self.edit);self.decide_button.clicked.connect(self.decide);self.refresh_button.clicked.connect(self.load)
        for b in (self.fetch_button,self.new_button,self.decide_button,self.refresh_button):row.addWidget(b)
        self.body.addLayout(row);self.reads=[self.cycles,self.proposals,self.bases,self.fetch_button,self.refresh_button];self.writes=[self.new_button,self.decide_button];self.update_buttons()
    def load(self):self.job(partial(self.service.list_cycles,self.session),self.listed)
    def listed(self,rows):
        self.data=None;self.cycles.clear();self.proposals.clear();self.bases.clear()
        for r in rows:self.cycles.addItem(r['MaChuTrinh'],r['ChuTrinhId'])
        self.status.setText('Chọn mẻ và Tải mẻ để xem bản gốc, căn cứ hiệu lực và các đề nghị.')
    def fetch(self):
        if self.cycles.currentData():self.job(partial(self.service.get,self.session,self.cycles.currentData()),self.loaded)
    def loaded(self,d):
        self.data=d;self.reload_required=False;self.proposals.clear();self.bases.clear();self.proposals.addItem('Lập đề nghị mới',None)
        for p in d['proposals']:self.proposals.addItem(f'Đề nghị {p["DeNghiId"]} / bản {p["SoBan"]}',p)
        bases={n['NoiDungChuTrinhId']:n for n in [d['content']]+[r['effective'] for r in d['packages']] if n}
        for n in bases.values():self.bases.addItem(f'Bản căn cứ {n["SoBan"]} / nội dung {n["NoiDungChuTrinhId"]}',n)
        self.status.setText('Bản mẻ gốc: '+str(d['header']['NoiDungHienHanhId'])+'\n'+'\n'.join(f'{r["MaGoi"]}: căn cứ hiệu lực '+str(r['assessment']['NoiDungChuTrinhId'] if r['assessment'] else 'chưa đánh giá') for r in d['packages']))
    def edit(self):
        if not self.data or not any(r['can_edit'] for r in self.data['packages']):return
        p=self.proposals.currentData();base=self.bases.currentData()
        if base:
            dialog=MonitoringEditDialog(self.window,self,self.data['header']['ChuTrinhId'],self.data,p,base);dialog.exec();self.fetch()
    def decide(self):
        p=self.proposals.currentData()
        if self.data and p and any(r['can_decide'] for r in self.data['packages']):
            dialog=MonitoringDecisionDialog(self.window,self,self.data['header']['ChuTrinhId'],self.data,p);dialog.exec();self.fetch()
