"""Lưu giữ thực tế; tính điều kiện từ dữ liệu hiện hành, không sửa kết luận T."""
import json
from datetime import datetime
from uuid import UUID
from et3290.application.access import principal,require_permission
from et3290.application.cycles import Cycles
from et3290.application.receiving import version_matches
from et3290.domain.receipt import text,quantity,instant,content_fingerprint
from et3290.domain.errors import BusinessError,CommitIndeterminate,CommitUnknown


class Keeping:
    def __init__(self,storage,sessions):
        self.storage,self.sessions=storage,sessions;self.cycles=Cycles(storage,sessions)

    def scoped(self,repo,a,grants,package_id,locking=False):
        p=repo.package(package_id)
        if not p:raise BusinessError('Không tìm thấy gói được phép.')
        h=repo.receipt(p['PhieuId'],lock=locking)
        require_permission(a,grants,'GHI_LUU_GIU',h['KhoaId'])
        if locking:
            for part in sorted({x['PhanXuLyNguonId'] for x in repo.allocations(package_id)}):repo.part(part,lock=True)
            p=repo.package(package_id,lock=True)
        p['KhoaId']=h['KhoaId']
        return p

    def list_packages(self,session):
        with self.storage.read() as repo:
            a,grants=principal(repo,self.sessions,session)
            departments=sorted({g['KhoaId'] for g in grants if g['VaiTro']=='N' and g['MaThaoTac']=='GHI_LUU_GIU'})
            if not departments:raise BusinessError('Chưa có quyền ghi lưu giữ theo khoa.')
            marks=','.join('?' for _ in departments)
            return repo.all(f'''SELECT g.*,p.KhoaId,p.MaPhieu FROM dbo.Goi g JOIN dbo.PhieuNhan p ON p.PhieuId=g.PhieuId
              WHERE p.KhoaId IN ({marks}) ORDER BY g.GoiId DESC''',*departments)

    def reasons(self,repo,p,now,*,ignore_handover_proposal=None):
        issues=self.cycles.package_issues(repo,p)
        if any(x['DeNghiId']!=ignore_handover_proposal for x in repo.pending_handover(p['GoiId'])):issues.append('Còn đính chính bàn giao chờ đối chiếu phần gói này.')
        r=repo.current_run(p['GoiId'])
        if repo.outstanding(p['GoiId']):issues.append('Gói đã được khoa nhận thực tế; không chọn giao trùng.')
        returned=repo.physically_returned(p['GoiId'])
        if returned and (not r or not r.get('QuyetDinhId') or r['LanXuLyId']<=returned['LanXuLyId']):issues.append('Gói đã nhận lại; cần vòng xử lý mới đúng quyết định trước bàn giao.')
        if r and repo.delivery_in_run(p['GoiId'],r['LanXuLyId']):issues.append('Lần xử lý này đã giao; không giao trùng.')
        if not r:issues.append('Chưa có lần xử lý được đánh giá.')
        else:
            assessment=repo.assessment(r['LanXuLyId'])
            if not assessment:issues.append('Chưa có xác nhận chất lượng của T.')
            elif assessment['KetLuan']!='CL-02':issues.append('Kết luận chất lượng không đạt.')
            elif r['TrangThaiLX']!='LX-03':issues.append('Kết luận chất lượng chưa khớp lần/nội dung hiện hành.')
            if repo.pending_monitoring(r['LanXuLyId']):issues.append('Còn đề nghị sửa giám sát chưa được T quyết định cho lần xử lý này.')
        n=repo.keeping(p['LuuGiuHienHanhId'])
        if not n:issues.append('Chưa ghi lưu giữ.')
        else:
            if r and n.get('LanXuLyId')!=r['LanXuLyId']:issues.append('Lưu giữ chưa gắn đúng lần xử lý hiện hành.')
            if r and r.get('QuyetDinhId'):
                grade=repo.assessment(r['LanXuLyId']);content=repo.content(grade['NoiDungChuTrinhId']) if grade else None
                if content and content['KetThucThucTe'] and (not n['MocThucTe'] or n['MocThucTe']<content['KetThucThucTe']):issues.append('Cần lưu giữ mới sau xử lý hiện hành.')
            if not n['ViTri'] or n['TinhTrangViTri']!='KSNK':issues.append('Chưa xác định vị trí còn KSNK.')
            if n['BaoGoi']!='NGUYEN_VEN':issues.append('Bao gói hỏng hoặc chưa rõ nguyên vẹn.')
            if n['HanDung'] is None:issues.append('Chưa xác định hạn dùng.')
            elif n['HanDung']<=now:issues.append('Đã hết hạn dùng.')
            if not n['CanCuHan']:issues.append('Thiếu căn cứ hạn dùng.')
            if not n['NguoiThucHien'] or n['MocThucTe'] is None:issues.append('Thiếu người/mốc lưu giữ thực tế.')
            elif n['MocThucTe']>now:issues.append('Mốc lưu giữ thực tế còn ở tương lai.')
        return list(dict.fromkeys(issues))

    def eligibility(self,session,package_ids,at=None):
        ids=[quantity(i,'Mã gói',positive=True) for i in package_ids]
        if not ids or len(set(ids))!=len(ids):raise BusinessError('Chọn tập gói không rỗng, không trùng.')
        given=instant(at)
        with self.storage.read() as repo:
            a,grants=principal(repo,self.sessions,session);now=repo.server_now()
            check=max(now,datetime.fromisoformat(given)) if given else now
            packages=[self.scoped(repo,a,grants,i) for i in ids]
            result=[]
            for p in packages:
                issues=self.reasons(repo,p,check)
                result.append(dict(package_id=p['GoiId'],eligible=not issues,issues=issues,checked_at=now))
            return result

    def get(self,session,package_id):
        with self.storage.read() as repo:
            a,grants=principal(repo,self.sessions,session);p=self.scoped(repo,a,grants,package_id);now=repo.server_now()
            issues=self.reasons(repo,p,now)
            return dict(header=p,content=repo.keeping(p['LuuGiuHienHanhId']),history=repo.keeping_history(package_id),issues=issues,eligible=not issues,checked_at=now)

    def history(self,session,package_id):
        with self.storage.read() as repo:
            a,grants=principal(repo,self.sessions,session);self.scoped(repo,a,grants,package_id)
            return repo.keeping_history(package_id)

    def record(self,session,command_id,package_id,expected,*,location='',position='CHUA_RO',wrapping='CHUA_RO',expires=None,expiry_basis='',responsible='',at=None,note='',reason=''):
        try:identifier=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        quantity(package_id,'Mã gói',positive=True)
        if position not in ('KSNK','KHOA','CHUA_RO') or wrapping not in ('NGUYEN_VEN','HONG','CHUA_RO'):raise BusinessError('Tình trạng vị trí/bao gói không hợp lệ.')
        d=dict(location=text(location,'Vị trí',limit=300),position=position,wrapping=wrapping,expires=instant(expires),expiry_basis=text(expiry_basis,'Căn cứ hạn'),responsible=text(responsible,'Người thực hiện',limit=200),at=instant(at),note=text(note,'Ghi chú'),reason=text(reason,'Lý do sửa'))
        digest=content_fingerprint(dict(package=package_id,expected=expected,data=d))
        try:
            with self.storage.write() as repo:
                a,grants=principal(repo,self.sessions,session,writing=True);p=self.scoped(repo,a,grants,package_id,True)
                if repo.command_group(identifier) not in (None,'LUU_GIU'):raise BusinessError('Mã thao tác thuộc nhóm khác.')
                saved=repo.keeping_command(identifier)
                if saved:
                    if saved['NguoiThucHienId']!=a['TaiKhoanId'] or saved['GoiId']!=package_id or bytes(saved['DauNoiDung'])!=digest:raise BusinessError('Mã thao tác khác người/nội dung.')
                    return json.loads(saved['KetQua'])
                version_matches(p['PhienBan'],expected)
                if p['LuuGiuHienHanhId'] is not None and not d['reason']:raise BusinessError('Cần lý do bổ sung/sửa bản lưu giữ.')
                content=repo.save_keeping(p,d,a['TaiKhoanId'])
                result=dict(package_id=package_id,keeping_id=content,message='Đã ghi thực tế lưu giữ; điều kiện bàn giao được kiểm riêng.')
                repo.save_keeping_command(identifier,package_id,a['TaiKhoanId'],digest,result);return result
        except CommitIndeterminate:raise CommitUnknown(identifier) from None

    def resolve(self,session,command_id):
        try:identifier=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        with self.storage.read() as repo:
            a,grants=principal(repo,self.sessions,session);saved=repo.keeping_command(identifier)
            if not saved:return None
            self.scoped(repo,a,grants,saved['GoiId'])
            if saved['NguoiThucHienId']!=a['TaiKhoanId']:raise BusinessError('Không được đối chiếu thao tác người khác.')
            return json.loads(saved['KetQua'])
