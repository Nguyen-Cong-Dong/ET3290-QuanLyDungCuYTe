"""Quyết định, chuẩn bị và chuyển mã một–một cho vòng xử lý mới."""
import json
from datetime import datetime
from et3290.application.access import principal,require_permission,has_permission
from et3290.application.receiving import version_matches
from et3290.application.handover import Handover
from et3290.application.incidents_returns import IncidentReturns,command_uuid
from et3290.application.processing import STAGES,STAGE_NAMES
from et3290.domain.receipt import text,quantity,instant,content_fingerprint
from et3290.domain.errors import BusinessError,CommitUnknown,CommitIndeterminate

PERMISSION='XU_LY_LAI'

class Reprocessing:
    def __init__(self,storage,sessions):self.storage,self.sessions=storage,sessions;self.handover=Handover(storage,sessions)
    @staticmethod
    def access(repo,a,g,p):
        if not p:raise BusinessError('Không tìm thấy gói được phép.')
        h=repo.receipt(p['PhieuId']);require_permission(a,g,PERMISSION,h['KhoaId']);return h
    def list(self,session):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);deps=sorted({r['KhoaId'] for r in g if r['LoaiPhamVi']=='KHOA' and has_permission(a,g,PERMISSION,r['KhoaId'])})
            if not deps:return []
            marks=','.join('?' for _ in deps)
            return repo.all(f'SELECT p.*,h.MaPhieu,h.KhoaId FROM dbo.Goi p JOIN dbo.PhieuNhan h ON h.PhieuId=p.PhieuId WHERE h.KhoaId IN ({marks}) ORDER BY p.GoiId DESC',*deps)
    @staticmethod
    def stage_issues(repo,d):
        latest={r['LoaiCongDoan']:r for r in repo.reprocessing_stages(d['QuyetDinhId'])};issues=[];previous=d['MocThucTe']
        for kind in STAGES:
            r=latest.get(kind)
            if not r:issues.append('Chưa ghi '+STAGE_NAMES[kind]);continue
            start,end=r['BatDauThucTe'],r['KetThucThucTe']
            if not r['NguoiThucHien'] or not r['CanCu'] or r['DiemThieu'] or not start or not end:issues.append('Thiếu người/căn cứ/mốc hoặc có điểm thiếu: '+STAGE_NAMES[kind])
            if start and end:
                if start<previous or end<start or end>repo.server_now():issues.append('Mốc cần đối chiếu: '+STAGE_NAMES[kind])
                previous=end
        return issues,latest
    @staticmethod
    def comparison_issues(repo,p,row):
        details=dict(units=[dict(allocation_id=x['PhanBoId'],amount=x['SoLuongThucTe']) for x in row['units']],counts=[dict(allocation_id=x['PhanBoId'],type_id=x['LoaiDungCuId'],amount=x['SoLuongThucTe']) for x in row['counts']])
        return IncidentReturns.quantities(repo,p,details)+([] if row['CanCu'] else ['Chưa có căn cứ đối chiếu lượng.'])
    def get(self,session,package):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);p=repo.package(package);h=self.access(repo,a,g,p)
            decisions=repo.all('SELECT * FROM dbo.QuyetDinhXuLyLai WHERE GoiId=? ORDER BY QuyetDinhId',package)
            for d in decisions:
                d['stages']=repo.reprocessing_stages(d['QuyetDinhId']);d['reviews']=repo.reprocessing_reviews(d['QuyetDinhId']);d['issues'],latest=self.stage_issues(repo,d);d['comparisons']=repo.comparisons(d['QuyetDinhId'])
                for row in d['comparisons']:row['issues']=self.comparison_issues(repo,package,row)
                review=d['reviews'][-1] if d['reviews'] else None
                d['stages_reviewed']=bool(not d['issues'] and review and all(latest[k]['CongDoanId']==review[col] for k,col in [('LAM_SACH','LamSachId'),('KHU_KHUAN','KhuKhuanId'),('LAM_KHO','LamKhoId')]))
            return dict(pending_preparation=repo.preparation(package),preparations=repo.all('SELECT * FROM dbo.ChuanBiXuLyLai WHERE GoiId=? OR QuyetDinhId IN (SELECT QuyetDinhId FROM dbo.QuyetDinhXuLyLai WHERE GoiId=?) ORDER BY ChuanBiId',package,package),trace=self.trace(repo,package),chain=repo.chain(package),header=p,receipt=h,allocations=repo.allocations(package),decisions=decisions,can_stage=has_permission(a,g,'GHI_CONG_DOAN',h['KhoaId']),can_repack=has_permission(a,g,'DONG_GOI',h['KhoaId']))
    @staticmethod
    def trace(repo,package):
        family=repo.chain(package);events=[];totals={};first=True
        for pkg in family:
            for e in repo.all('SELECT * FROM dbo.LuotGiaoGoi WHERE GoiId=? ORDER BY LuotGiaoId',pkg['GoiId']):
                e['returned']=repo.return_for_event(e['LuotGiaoId']);events.append(e)
        events.sort(key=lambda e:e['LuotGiaoId'])
        for e in events:
            for allocation in repo.allocations(e['GoiId']):
                key=(allocation['NguonId'],allocation['DonVi']);t=totals.setdefault(key,dict(source_id=key[0],unit=key[1],first_delivery=0,delivered=0,returned=0));amount=allocation['SoLuong']
                if first:t['first_delivery']+=amount
                t['delivered']+=amount
                if e['returned']:t['returned']+=amount
            first=False
        return dict(events=events,totals=list(totals.values()))

    def command(self,session,command,package,action,data,execute,decision_id=None,expected=None):
        identifier=command_uuid(command);quantity(package,'Mã gói',positive=True);digest=content_fingerprint(dict(package=package,action=action,data=data,decision=decision_id,expected=expected))
        try:
            with self.storage.write() as repo:
                a,g=principal(repo,self.sessions,session,writing=True)
                p=repo.one('SELECT * FROM dbo.Goi WITH (READCOMMITTED) WHERE GoiId=?',package)
                if not p:raise BusinessError('Không tìm thấy gói được phép.')
                self.handover.lock_packages(repo,p['PhieuId'],[package]);p=repo.package(package);h=self.access(repo,a,g,p)
                if action in ('CONG_DOAN','DOI_CHIEU_CD'):require_permission(a,g,'GHI_CONG_DOAN',h['KhoaId'])
                if action=='DOI_CHIEU_GOI' or action=='QUYET_DINH' and data.get('branch')=='DONG_LAI':require_permission(a,g,'DONG_GOI',h['KhoaId'])
                if repo.command_group(identifier) not in (None,'XU_LY_LAI'):raise BusinessError('Mã thao tác thuộc nhóm khác.')
                if action=='CHUAN_BI':
                    prior=repo.decision(decision_id)
                    if prior and prior['Nhanh']=='DONG_LAI':require_permission(a,g,'DONG_GOI',h['KhoaId'])
                old=repo.reprocessing_command(identifier)
                if old:
                    if old['NguoiThucHienId']!=a['TaiKhoanId'] or bytes(old['DauNoiDung'])!=digest:raise BusinessError('Mã thao tác khác người/nội dung.')
                    return json.loads(old['KetQua'])
                d=repo.decision(decision_id) if decision_id else None
                if decision_id:
                    if not d or d['GoiId']!=package or d['TrangThaiQD']!='QD-01':raise BusinessError('Quyết định không còn đang thực hiện hoặc ngoài gói.')
                    version_matches(d['PhienBan'],expected)
                else:version_matches(p['PhienBan'],expected)
                result=execute(repo,a,g,p,h,d)
                repo.execute('UPDATE dbo.QuyetDinhXuLyLai SET TrangThaiQD=TrangThaiQD WHERE QuyetDinhId=?',result['decision_id']);repo.save_reprocessing_command(identifier,a['TaiKhoanId'],action,digest,result);return result
        except CommitIndeterminate:raise CommitUnknown(identifier) from None
    def decide(self,session,command,package,expected,*,branch,opened,condition,basis,person,at):
        if (branch,opened) not in (('GIU_MA','KHONG'),('DONG_LAI','CO')):raise BusinessError('Chưa mở mới giữ mã; đã mở phải đóng lại một–một, chưa chia/gộp.')
        d=dict(branch=branch,opened=opened,condition=text(condition,'Hiện trạng',required=True),basis=text(basis,'Căn cứ quyết định',required=True),person=text(person,'Người thực hiện',required=True,limit=200),at=instant(at))
        if not d['at']:raise BusinessError('Cần mốc thực tế quyết định, không dùng giờ lưu thay thế.')
        def execute(repo,a,g,p,h,_):
            if repo.outstanding(package):raise BusinessError('Còn lượt ở khoa, cần nhận lại đúng lượt trước quyết định.')
            if p['TrangThaiGO']!='GO-01' or repo.active_reprocessing(package) or repo.preparation(package):raise BusinessError('Mã đã kết thúc hoặc có quyết định đang thực hiện.')
            run=repo.current_run(package);physical=repo.delivery_in_run(package,run['LanXuLyId']) if run else None;r=None;at_value=datetime.fromisoformat(d['at'])
            if at_value<p['MocDongGoi'] or at_value>repo.server_now():raise BusinessError('Mốc quyết định trước đóng gói hoặc ở tương lai.')
            if run:
                grade=repo.assessment(run['LanXuLyId']);content=repo.content(grade['NoiDungChuTrinhId']) if grade else repo.content(repo.cycle(run['ChuTrinhId'])['NoiDungHienHanhId'])
                if content and content['KetThucThucTe'] and at_value<content['KetThucThucTe']:raise BusinessError('Mốc quyết định trước khi kết thúc lần xử lý trước.')
            if physical:
                ret=repo.return_for_event(physical['LuotGiaoId']);r=repo.returned(ret['NhanLaiId']) if ret else None
                if not r or not r['confirmation']:raise BusinessError('Gói đã giao phải có nhận lại và xác nhận đối chiếu đúng bản; đổi vị trí không thay nhận lại.')
                if at_value<r['content']['MocThucTe']:raise BusinessError('Mốc quyết định trước nhận lại.')
                if opened=='KHONG' and r['content']['DaMo']=='CO':raise BusinessError('Gói đã mở không được chọn giữ mã.')
            else:
                grade=repo.assessment(run['LanXuLyId']) if run else None;kept=repo.keeping(p['LuuGiuHienHanhId'])
                if not (grade and grade['KetLuan']=='CL-03' or kept and kept['BaoGoi']=='HONG'):raise BusinessError('Gói chưa giao cần căn cứ không đạt hoặc bao gói hỏng; không tạo nhận lại giả.')
            i=repo.one('INSERT dbo.QuyetDinhXuLyLai(GoiId,PhieuId,LanTruocId,NhanLaiId,SoBanNhanLai,Nhanh,DaMo,HienTrang,CanCu,NguoiThucHien,MocThucTe,NguoiGhiId) OUTPUT inserted.QuyetDinhId VALUES (?,?,?,?,?,?,?,?,?,?,CONVERT(datetimeoffset(0),?),?)',package,p['PhieuId'],run['LanXuLyId'] if run else None,r['NhanLaiId'] if r else None,r['SoBan'] if r else None,branch,opened,d['condition'],d['basis'],d['person'],d['at'],a['TaiKhoanId'])['QuyetDinhId']
            repo.execute('UPDATE dbo.Goi SET LuuGiuHienHanhId=LuuGiuHienHanhId WHERE GoiId=?',package)
            return dict(decision_id=i,message='Đã ghi quyết định; chưa chuyển mã, mở mẻ mới hoặc quyền bàn giao.')
        return self.command(session,command,package,'QUYET_DINH',d,execute,expected=expected)
    def record_stage(self,session,command,package,decision_id,expected,kind,*,person,start=None,end=None,result,basis='',missing='',reason=''):
        if kind not in STAGES:raise BusinessError('Công đoạn không hợp lệ.')
        d=dict(person=text(person,'Người thực hiện',limit=200),start=instant(start),end=instant(end),result=text(result,'Kết quả thực tế',required=True),basis=text(basis,'Căn cứ'),missing=text(missing,'Điểm thiếu'),reason=text(reason,'Lý do bổ sung'))
        def execute(repo,a,g,p,h,decision):
            start=datetime.fromisoformat(d['start']) if d['start'] else None;end=datetime.fromisoformat(d['end']) if d['end'] else None
            if any(x and x<decision['MocThucTe'] for x in (start,end)) or (start and end and end<start) or any(x and x>repo.server_now() for x in (start,end)):raise BusinessError('Mốc công đoạn trước quyết định, đảo mốc hoặc ở tương lai.')
            old=[r for r in repo.reprocessing_stages(decision_id) if r['LoaiCongDoan']==kind]
            if old and not d['reason']:raise BusinessError('Bổ sung công đoạn đã có cần lý do.')
            i=repo.one('INSERT dbo.CongDoanXuLyLai(QuyetDinhId,LoaiCongDoan,SoBan,NguoiThucHien,BatDauThucTe,KetThucThucTe,KetQua,CanCu,DiemThieu,LyDo,NguoiGhiId) OUTPUT inserted.CongDoanId VALUES (?,?,?,?,CONVERT(datetimeoffset(0),?),CONVERT(datetimeoffset(0),?),?,?,?,?,?)',decision_id,kind,len(old)+1,d['person'],d['start'],d['end'],d['result'],d['basis'],d['missing'],d['reason'],a['TaiKhoanId'])['CongDoanId']
            return dict(decision_id=decision_id,stage_id=i,message='Đã ghi thực tế riêng theo quyết định; chưa đối chiếu đủ điều kiện bước sau.')
        return self.command(session,command,package,'CONG_DOAN',dict(kind=kind,**d),execute,decision_id,expected)
    def review_stages(self,session,command,package,decision_id,expected,basis):
        basis=text(basis,'Căn cứ đối chiếu',required=True)
        def execute(repo,a,g,p,h,d):
            issues,latest=self.stage_issues(repo,d);issues+=self.handover.keeping.cycles.package_issues(repo,p,ignore_reprocessing=True)
            if issues:raise BusinessError('; '.join(issues))
            i=repo.one('INSERT dbo.DoiChieuCongDoanXuLyLai(QuyetDinhId,LamSachId,KhuKhuanId,LamKhoId,CanCu,NguoiGhiId) OUTPUT inserted.DoiChieuId VALUES (?,?,?,?,?,?)',decision_id,*[latest[k]['CongDoanId'] for k in STAGES],basis,a['TaiKhoanId'])['DoiChieuId']
            return dict(decision_id=decision_id,review_id=i,message='Đã đối chiếu đúng ba công đoạn; chưa mở lần xử lý mới.')
        return self.command(session,command,package,'DOI_CHIEU_CD',dict(basis=basis),execute,decision_id,expected)
    def compare(self,session,command,package,decision_id,expected,*,units,counts,basis,reason,at):
        data=IncidentReturns.return_data(dict(giver='Đối chiếu',receiver='Đối chiếu',location='Hồ sơ quyết định',reason=reason,components='',difference='',basis=basis,at=at,wrapping='CHUA_RO',opened='CO',units=units,counts=counts))
        def execute(repo,a,g,p,h,d):
            if d['Nhanh']!='DONG_LAI':raise BusinessError('Đối chiếu mở đóng lại chỉ cho nhánh đóng lại.')
            actual={**data};issues=IncidentReturns.quantities(repo,package,actual);moment=datetime.fromisoformat(data['at'])
            if moment<d['MocThucTe'] or moment>repo.server_now():raise BusinessError('Mốc đối chiếu trước quyết định hoặc ở tương lai.')
            old=repo.comparisons(decision_id);i=repo.one('INSERT dbo.DoiChieuDongLai(QuyetDinhId,GoiId,SoBan,CanCu,LyDo,NguoiGhiId,MocThucTe) OUTPUT inserted.DoiChieuId VALUES (?,?,?,?,?,?,CONVERT(datetimeoffset(0),?))',decision_id,package,len(old)+1,data['basis'],data['reason'],a['TaiKhoanId'],data['at'])['DoiChieuId']
            for r in actual['units']:repo.execute('INSERT dbo.LuongDoiChieuDongLai VALUES (?,?,?,?)',i,package,r['allocation_id'],r['amount'])
            for r in actual['counts']:repo.execute('INSERT dbo.ThanhPhanDoiChieuDongLai VALUES (?,?,?,?,?)',i,package,r['allocation_id'],r['type_id'],r['amount'])
            if not data['basis']:issues.append('Chưa có căn cứ đối chiếu.')
            return dict(decision_id=decision_id,comparison_id=i,ready=not issues,message='Đã lưu đối chiếu '+('còn chênh lệch/thiếu căn cứ; giữ chờ.' if issues else 'khớp; chưa xuất bản mã kế tiếp.'))
        return self.command(session,command,package,'DOI_CHIEU_GOI',data,execute,decision_id,expected)
    def prepare(self,session,command,package,decision_id,expected,*,basis,at,person='',wrapping=''):
        basis=text(basis,'Căn cứ chuẩn bị',required=True);at=instant(at);person=text(person,'Người đóng gói',limit=200);wrapping=text(wrapping,'Bao gói')
        if not at:raise BusinessError('Cần mốc thực tế chuẩn bị/đóng lại.')
        def execute(repo,a,g,p,h,d):
            issues,latest=self.stage_issues(repo,d);reviews=repo.reprocessing_reviews(decision_id);review=reviews[-1] if reviews else None
            if not review or any(not latest.get(k) or latest[k]['CongDoanId']!=review[col] for k,col in [('LAM_SACH','LamSachId'),('KHU_KHUAN','KhuKhuanId'),('LAM_KHO','LamKhoId')]):issues.append('Chưa đối chiếu đúng ba bản công đoạn hiện hành.')
            issues+=self.handover.keeping.cycles.package_issues(repo,p,ignore_reprocessing=True)
            if repo.outstanding(package):issues.append('Còn lượt ở khoa.')
            run=repo.current_run(package)
            if (run and run['LanXuLyId']!=d['LanTruocId']) or (run and run['TrangThaiLX']!='LX-03'):issues.append('Lần trước đã đổi hoặc còn đang thực hiện.')
            if d['NhanLaiId']:
                ret=repo.returned(d['NhanLaiId'])
                if not ret or ret['SoBan']!=d['SoBanNhanLai'] or not ret['confirmation']:issues.append('Bản nhận lại chưa khớp đối chiếu.')
            moment=datetime.fromisoformat(at)
            if moment<d['MocThucTe'] or moment>repo.server_now() or any(r['KetThucThucTe'] and moment<r['KetThucThucTe'] for r in latest.values()):issues.append('Mốc chuẩn bị/đóng lại không khớp công đoạn.')
            comparison=None
            if d['Nhanh']=='DONG_LAI':
                require_permission(a,g,'DONG_GOI',h['KhoaId']);comparisons=repo.comparisons(decision_id);comparison=comparisons[-1] if comparisons else None
                if not person or not wrapping:issues.append('Đóng lại cần người và mô tả bao gói.')
                if not comparison:issues.append('Chưa có đối chiếu lượng/thành phần mở đóng lại.')
                else:
                    issues+=self.comparison_issues(repo,package,comparison)
                    if moment<comparison['MocThucTe']:issues.append('Mốc đóng lại trước đối chiếu thực tế.')
            if issues:raise BusinessError('; '.join(dict.fromkeys(issues)))
            target=package
            if d['Nhanh']=='DONG_LAI':
                created=repo.insert_package(h['PhieuId'],dict(person=person,at=at,wrapping=wrapping,basis=basis),a['TaiKhoanId']);target=created['GoiId']
                repo.execute('INSERT dbo.DongLaiGoi VALUES (?,?,?,?)',package,target,decision_id,h['PhieuId'])
                for allocation in repo.allocations(package):
                    columns=['PhieuId','PhanXuLyNguonId','NguonId','NoiDungNhanId','DongId','DoiChieuId','SoLuong','DonVi','DinhMucId','TenLoaiLucDong','DoiChieuCanCuPhanId']
                    copied=repo.one('INSERT dbo.PhanBoNguon(GoiId,'+','.join(columns)+') OUTPUT inserted.PhanBoId VALUES ('+','.join('?' for _ in range(len(columns)+1))+')',target,*[allocation[c] for c in columns])['PhanBoId']
                    repo.execute('INSERT dbo.PhanBoKeThua VALUES (?,?,?,?)',copied,allocation['PhanBoId'],package,target)
                    for c in allocation['components']:repo.execute('INSERT dbo.ThanhPhanGoi VALUES (?,?,?,?,?)',copied,c['LoaiDungCuId'],c['SoLuong'],c['TenLoaiLucDong'],c['DonVi'])
                repo.execute("UPDATE dbo.Goi SET TrangThaiGO='GO-02' WHERE GoiId=?",package)
            identifier=repo.one('INSERT dbo.ChuanBiXuLyLai(QuyetDinhId,GoiId,DoiChieuCongDoanId,DoiChieuDongLaiId,CanCu,NguoiGhiId,MocThucTe) OUTPUT inserted.ChuanBiId VALUES (?,?,?,?,?,?,CONVERT(datetimeoffset(0),?))',decision_id,target,review['DoiChieuId'],comparison['DoiChieuId'] if comparison else None,basis,a['TaiKhoanId'],at)['ChuanBiId']
            repo.execute("UPDATE dbo.QuyetDinhXuLyLai SET TrangThaiQD='QD-02' WHERE QuyetDinhId=?",decision_id)
            repo.execute('UPDATE dbo.Goi SET LuuGiuHienHanhId=NULL WHERE GoiId=?',target)
            return dict(decision_id=decision_id,preparation_id=identifier,package_id=target,message='Đã chuẩn bị '+('mã kế tiếp một–một' if target!=package else 'giữ mã')+'; chưa mở mẻ mới, chưa đánh giá/lưu giữ/bàn giao mới.')
        return self.command(session,command,package,'CHUAN_BI',dict(basis=basis,at=at,person=person,wrapping=wrapping),execute,decision_id,expected)

    def resolve(self,session,command):
        identifier=command_uuid(command)
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);old=repo.reprocessing_command(identifier)
            if not old:return None
            d=repo.decision(old['QuyetDinhId']);h=self.access(repo,a,g,repo.package(d['GoiId']))
            if old['NguoiThucHienId']!=a['TaiKhoanId']:raise BusinessError('Không đối chiếu lệnh người khác.')
            if old['LoaiLenh'] in ('CONG_DOAN','DOI_CHIEU_CD'):require_permission(a,g,'GHI_CONG_DOAN',h['KhoaId'])
            if old['LoaiLenh']=='DOI_CHIEU_GOI' or old['LoaiLenh'] in ('QUYET_DINH','CHUAN_BI') and d['Nhanh']=='DONG_LAI':require_permission(a,g,'DONG_GOI',h['KhoaId'])
            return json.loads(old['KetQua'])
