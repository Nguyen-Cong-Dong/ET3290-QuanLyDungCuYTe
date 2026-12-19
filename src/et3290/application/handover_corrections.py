"""Bản sửa chứng từ giữ nguyên nhận diện/lượng và sự kiện giao vật lý."""
import json
from datetime import datetime
from uuid import UUID
from et3290.application.access import principal,require_permission,has_permission
from et3290.application.handover import Handover
from et3290.application.receiving import version_matches
from et3290.domain.receipt import text,instant,content_fingerprint
from et3290.domain.errors import BusinessError,CommitUnknown,CommitIndeterminate

EDIT='LAP_BO_SUNG_RUT_DINH_CHINH_GIAO'
CONFIRM='XAC_NHAN_DINH_CHINH_GIAO'


def rows_payload(content):
    return [dict(package_id=r['GoiId'],state=r['TrangThaiBG'],giver=r['NguoiGiao'],receiver=r['NguoiNhan'],at=r['MocThucTe'].isoformat() if r['MocThucTe'] else None,reason=r['LyDo']) for r in content['results']]


class HandoverCorrections:
    def __init__(self,storage,sessions):self.storage,self.sessions=storage,sessions;self.handover=Handover(storage,sessions)
    def scoped(self,repo,a,g,dot,permission=None,locking=False):
        h=repo.outline(dot)
        if not h:raise BusinessError('Không tìm thấy đợt được phép.')
        r=repo.one('SELECT KhoaId FROM dbo.PhieuNhan WITH (READCOMMITTED) WHERE PhieuId=?',h['PhieuId'])
        if permission:require_permission(a,g,permission,r['KhoaId'])
        elif not any(has_permission(a,g,p,r['KhoaId']) for p in ('XEM_PHIEU',EDIT,CONFIRM)):raise BusinessError('Không được xem đợt ngoài phạm vi.')
        if locking:
            repo.receipt(h['PhieuId'],lock=True)
            content=repo.handover_content(h['NoiDungHienHanhId'])
            self.handover.lock_packages(repo,h['PhieuId'],[x['GoiId'] for x in content['results']]);h=repo.handover(dot,True)
        if not h['BanChinhThucId']:raise BusinessError('Chỉ đính chính đợt đã có chứng từ chính thức.')
        return h,r['KhoaId']
    def list(self,session):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);deps=sorted({r['KhoaId'] for r in g if r['KhoaId'] is not None and any(has_permission(a,g,x,r['KhoaId']) for x in ('XEM_PHIEU',EDIT,CONFIRM))})
            if not deps:return []
            marks=','.join('?' for _ in deps)
            return repo.all(f'SELECT d.* FROM dbo.DotBanGiao d JOIN dbo.PhieuNhan p ON p.PhieuId=d.PhieuId WHERE p.KhoaId IN ({marks}) AND d.BanChinhThucId IS NOT NULL ORDER BY d.DotId DESC',*deps)
    def get(self,session,dot):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);h,dep=self.scoped(repo,a,g,dot)
            official=repo.one('SELECT * FROM dbo.BanGiaoChinhThuc WHERE BanChinhThucId=?',h['BanChinhThucId']);p=repo.pending_correction(dot)
            return dict(header=h,official=repo.handover_content(official['NoiDungBanGiaoId']),actual=repo.handover_content(h['NoiDungHienHanhId']),
              proposal=repo.proposal(p['DeNghiId']) if p else None,history=repo.correction_history(dot),official_history=repo.all('SELECT * FROM dbo.BanGiaoChinhThuc WHERE DotId=? ORDER BY SoBan',dot),
              can_edit=has_permission(a,g,EDIT,dep),can_confirm=has_permission(a,g,CONFIRM,dep))
    def command(self,session,command,dot,expected,action,permission,data,execute):
        try:identifier=str(UUID(str(command)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        digest=content_fingerprint(dict(dot=dot,expected=expected,action=action,data=data))
        try:
            with self.storage.write() as repo:
                a,g=principal(repo,self.sessions,session,writing=True);h,dep=self.scoped(repo,a,g,dot,permission,True)
                if repo.command_group(identifier) not in (None,'DINH_CHINH_GIAO'):raise BusinessError('Mã thao tác thuộc nhóm khác.')
                old=repo.correction_command(identifier)
                if old:
                    if old['NguoiThucHienId']!=a['TaiKhoanId'] or bytes(old['DauNoiDung'])!=digest:raise BusinessError('Mã thao tác khác người/nội dung.')
                    return json.loads(old['KetQua'])
                version_matches(h['PhienBan'],expected);result=execute(repo,a,g,h,dep)
                repo.execute('UPDATE dbo.DotBanGiao SET NoiDungHienHanhId=NoiDungHienHanhId WHERE DotId=?',dot)
                result=dict(handover_id=dot,**result);repo.save_correction_command(identifier,dot,a['TaiKhoanId'],action,digest,result);return result
        except CommitIndeterminate:raise CommitUnknown(identifier) from None
    @staticmethod
    def selected(repo,h,identifier,expected):
        p=repo.proposal(identifier)
        if not p or p['DotId']!=h['DotId'] or p['TrangThaiDC']!='DC-01':raise BusinessError('Đề nghị không còn chờ hoặc ngoài đợt.')
        version_matches(p['PhienBan'],expected)
        if p['BanGocId']!=h['BanChinhThucId']:raise BusinessError('Bản chính thức gốc đã đổi.')
        return p
    def propose(self,session,command,dot,expected,rows,reason,note='',proposal_id=None,proposal_version=None):
        reason=text(reason,'Lý do đính chính',required=True);note=text(note,'Ghi chú')
        if not rows or len({r['package_id'] for r in rows})!=len(rows):raise BusinessError('Giữ tập gói không rỗng, không trùng.')
        normalized=[dict(GoiId=r['package_id'],TrangThaiBG=r['state'],NguoiGiao=text(r.get('giver',''),'Người giao',limit=200),NguoiNhan=text(r.get('receiver',''),'Người nhận',limit=200),MocThucTe=instant(r.get('at')),LyDo=text(r.get('reason',''),'Lý do từ chối')) for r in rows]
        def execute(repo,a,g,h,dep):
            p=self.selected(repo,h,proposal_id,proposal_version) if proposal_id else None
            if not p and repo.pending_correction(dot):raise BusinessError('Đã có đề nghị chờ; bổ sung đúng bản hiện hành.')
            actual=repo.handover_content(h['NoiDungHienHanhId']);before={r['GoiId']:r for r in actual['results']}
            if set(before)!={r['GoiId'] for r in normalized}:raise BusinessError('Không đổi nhận diện/tập gói hoặc số lượng bằng đính chính.')
            candidate=[];affected=[]
            for r in normalized:
                old=before[r['GoiId']]
                if r['TrangThaiBG']!=old['TrangThaiBG']:raise BusinessError('Không đổi thực nhận/từ chối bằng sửa giấy; ghi sự kiện thực tế hoặc nhận lại riêng.')
                row={**old,**r};row['MocThucTe']=datetime.fromisoformat(r['MocThucTe']) if r['MocThucTe'] else None
                if row['TrangThaiBG']=='BG-02' and (not row['NguoiGiao'] or not row['NguoiNhan'] or not row['MocThucTe']):raise BusinessError('Giữ đủ nhận diện người/mốc thực nhận; không xóa sự kiện.')
                if row['TrangThaiBG']=='BG-04' and not row['LyDo']:raise BusinessError('Từ chối cần lý do.')
                if any(row[k]!=old[k] for k in ('NguoiGiao','NguoiNhan','MocThucTe','LyDo')):affected.append(row['GoiId'])
                candidate.append(row)
            if note!=actual['GhiChu']:affected=list(before)
            if not affected:raise BusinessError('Chưa có thay đổi so với nội dung hiệu lực.')
            content=repo.save_handover_content(h,[{**r,'MocThucTe':r['MocThucTe'].isoformat() if r['MocThucTe'] else None} for r in candidate],note,reason,a['TaiKhoanId'],promote=False)
            identifier=repo.create_proposal(h,p,content,reason,a['TaiKhoanId'],affected)
            return dict(proposal_id=identifier,content_id=content,message='Đã lưu bản đề nghị riêng; chứng từ chính thức và sự kiện giao không đổi.')
        return self.command(session,command,dot,expected,'DE_NGHI',EDIT,dict(rows=normalized,reason=reason,note=note,proposal=proposal_id,version=proposal_version),execute)
    def sign(self,session,command,dot,expected,proposal_id,proposal_version,content_id,side,signer,reference,*,actually_signed=False,at=None,reason=''):
        if side not in ('GIAO_KSNK','NHAN_KHOA') or actually_signed is not True:raise BusinessError('Cần giấy ký đúng phía/nội dung được đối chiếu.')
        signer=text(signer,'Người ký',required=True,limit=200);reference=text(reference,'Tham chiếu',required=True);at=instant(at);reason=text(reason,'Lý do thay căn cứ')
        def execute(repo,a,g,h,dep):
            p=self.selected(repo,h,proposal_id,proposal_version);n=p['content']
            if n['NoiDungBanGiaoId']!=content_id:raise BusinessError('Chữ ký phải khớp đúng bản đề nghị mới nhất.')
            if at and datetime.fromisoformat(at)>repo.server_now():raise BusinessError('Mốc ký ở tương lai.')
            old=next((s for s in n['signatures'] if s['BenKy']==side),None)
            if old and not reason:raise BusinessError('Thay căn cứ đã ghi cần lý do.')
            identifier=repo.save_handover_signature(h,n,side,signer,reference,at,old['CanCuKyId'] if old else None,reason,a['TaiKhoanId'])
            return dict(signature_id=identifier,message='Đã ghi căn cứ ký đúng ứng viên; chưa xác nhận đính chính.')
        return self.command(session,command,dot,expected,'GHI_KY',EDIT,dict(proposal=proposal_id,version=proposal_version,content=content_id,side=side,signer=signer,reference=reference,at=at,reason=reason),execute)
    def confirm(self,session,command,dot,expected,proposal_id,proposal_version):
        def execute(repo,a,g,h,dep):
            p=self.selected(repo,h,proposal_id,proposal_version);n=p['content']
            if p['version']['NoiDungThucTeGocId']!=h['NoiDungHienHanhId']:raise BusinessError('Thực tế đã bổ sung; đối chiếu và bổ sung đề nghị mới trước xác nhận.')
            sides={s['BenKy']:s['CanCuKyId'] for s in n['signatures']}
            if set(sides)!={'GIAO_KSNK','NHAN_KHOA'}:raise BusinessError('Chưa đủ hai căn cứ ký đúng bản đề nghị.')
            affected={r['GoiId'] for r in repo.all('SELECT GoiId FROM dbo.PhamViDinhChinhGiao WHERE DeNghiId=? AND SoBan=?',p['DeNghiId'],p['SoBan'])}
            for row in n['results']:
                if row['TrangThaiBG']!='BG-02':continue
                event=repo.effective_event(row['LuotGiaoId'])
                if not event or any(event[k]!=row[k] for k in ('GoiId','LanXuLyId','PhieuId','DotId')):raise BusinessError('Sự kiện thực nhận cần đối chiếu đúng gói/lượt.')
                if row['GoiId'] not in affected:continue
                returned=repo.one('SELECT TOP (1) b.MocThucTe FROM dbo.NhanLaiGoi r JOIN dbo.BanThongTinNhanLai b ON b.NhanLaiId=r.NhanLaiId AND b.SoBan=r.SoBan WHERE r.LuotGiaoId=?',row['LuotGiaoId'])
                if returned and row['MocThucTe']>returned['MocThucTe']:raise BusinessError('Mốc giao sửa sau mốc nhận lại; giữ đề nghị chờ đối chiếu chuỗi.')
                at=row['MocThucTe'];basis=repo.one('SELECT * FROM dbo.CanCuChatLuongLucGiao WHERE LuotGiaoId=?',row['LuotGiaoId'])
                assessment=repo.one('SELECT * FROM dbo.DanhGiaChatLuong WHERE DanhGiaId=?',basis['DanhGiaId']) if basis else None
                current=repo.assessment(row['LanXuLyId'])
                if not assessment or assessment['KetLuan']!='CL-02' or not current or current['KetLuan']!='CL-02':raise BusinessError('Căn cứ chất lượng lúc giao/hiện hành cần đối chiếu.')
                content=repo.content(assessment['NoiDungChuTrinhId']) if assessment else None
                if not at or at>repo.server_now() or (content and content['KetThucThucTe'] and at<content['KetThucThucTe']):raise BusinessError('Mốc giao không khớp xử lý hoặc ở tương lai; giữ đề nghị chờ.')
                # Không sửa mốc ngược qua bản lưu giữ có căn cứ trước khi giao.
                histories=repo.keeping_history(row['GoiId']);before=[r for r in histories if r['TinhTrangViTri']=='KSNK' and r['MocGhi']<=event['MocGhi']]
                if before:
                    kept=before[-1]
                    if kept['MocThucTe'] and at<kept['MocThucTe'] or kept['HanDung'] and at>=kept['HanDung']:raise BusinessError('Mốc sửa không khớp căn cứ lưu giữ/hạn lúc giao.')
                if repo.pending_monitoring(row['LanXuLyId']):raise BusinessError('Giám sát còn chờ đối chiếu, không tự gỡ hạn chế khác.')
                issues=self.handover.keeping.cycles.package_issues(repo,repo.package(row['GoiId']),ignore_reprocessing=True,allow_closed=True)
                if issues:raise BusinessError('Căn cứ nguồn/công đoạn cần đối chiếu: '+'; '.join(issues))
            identifier=repo.publish(h,p,sides,a['TaiKhoanId'])
            return dict(official_id=identifier,message='Đã xác nhận bản chứng từ kế tiếp; giữ nguyên sự kiện giao và căn cứ lúc giao.')
        return self.command(session,command,dot,expected,'XAC_NHAN',CONFIRM,dict(proposal=proposal_id,version=proposal_version),execute)
    def end_pending(self,session,command,dot,expected,proposal_id,proposal_version,reason):
        reason=text(reason,'Lý do kết thúc',required=True)
        def execute(repo,a,g,h,dep):
            p=self.selected(repo,h,proposal_id,proposal_version);repo.end_proposal(p,'DC-03',reason,a['TaiKhoanId'])
            return dict(message='Đã kết thúc đề nghị chờ, giữ tác giả/nội dung và các hạn chế độc lập khác.')
        return self.command(session,command,dot,expected,'KET_THUC',EDIT,dict(proposal=proposal_id,version=proposal_version,reason=reason),execute)
    def resolve(self,session,command):
        try:identifier=str(UUID(str(command)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);old=repo.correction_command(identifier)
            if not old:
                prior=repo.handover_command(identifier)
                if prior:
                    result=json.loads(prior['KetQua'])
                    if result.get('correction_proposal'):
                        self.scoped(repo,a,g,prior['DotId'],EDIT)
                        return self.handover.resolve(session,identifier)
                return None
            self.scoped(repo,a,g,old['DotId'],CONFIRM if old['LoaiLenh']=='XAC_NHAN' else EDIT)
            if old['NguoiThucHienId']!=a['TaiKhoanId']:raise BusinessError('Không đối chiếu lệnh người khác.')
            return json.loads(old['KetQua'])

    def record_actual(self,session,command,dot,expected,proposal_id,rows,reason):
        return self.handover.record_results(session,command,dot,expected,rows,reason,_correction_proposal=proposal_id)
