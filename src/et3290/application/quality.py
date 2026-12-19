"""T xác nhận đúng bản đã gửi; kết luận không tự mở quyền bàn giao."""
import json
from uuid import UUID
from et3290.application.access import principal,has_permission,require_permission
from et3290.application.cycles import Cycles
from et3290.application.receiving import version_matches,content_fingerprint
from et3290.domain.receipt import text
from et3290.domain.errors import BusinessError,CommitUnknown,CommitIndeterminate


class Quality:
    def __init__(self,storage,sessions):
        self.storage=storage;self.sessions=sessions;self.cycles=Cycles(storage,sessions)

    def scoped(self,repo,account,grants,cycle):
        header=repo.cycle(cycle)
        if not header:raise BusinessError('Không tìm thấy hồ sơ được phép.')
        runs=[r for r in repo.cycle_packages(cycle) if has_permission(account,grants,'XAC_NHAN_CHAT_LUONG',r['KhoaId'])]
        if not runs:raise BusinessError('Không có quyền xác nhận trong phạm vi hồ sơ.')
        return header,runs

    def list_waiting(self,session):
        with self.storage.read() as repo:
            account,grants=principal(repo,self.sessions,session)
            departments=sorted({g['KhoaId'] for g in grants if g['VaiTro']=='T' and g['MaThaoTac']=='XAC_NHAN_CHAT_LUONG'})
            if not departments:raise BusinessError('Chưa có quyền T xác nhận chất lượng.')
            marks=','.join('?' for _ in departments)
            return repo.all(f'''SELECT DISTINCT c.ChuTrinhId,c.MaChuTrinh FROM dbo.ChuTrinh c
              JOIN dbo.LanXuLy l ON l.ChuTrinhId=c.ChuTrinhId JOIN dbo.Goi g ON g.GoiId=l.GoiId
              JOIN dbo.PhieuNhan p ON p.PhieuId=g.PhieuId
              WHERE p.KhoaId IN ({marks}) AND c.NoiDungDaGuiId IS NOT NULL ORDER BY c.ChuTrinhId DESC''',*departments)

    def issues(self,repo,header,n,run,*,candidate=False):
        reasons=[]
        if not n or (not candidate and header['NoiDungDaGuiId']!=header['NoiDungHienHanhId']):
            return ['Cần đúng bản nội dung hiện hành đã gửi.']
        if not n['NguoiVanHanh'] or not n['BatDauThucTe'] or not n['KetThucThucTe']:reasons.append('Thiếu người/mốc vận hành.')
        if n['BatDauThucTe'] and n['KetThucThucTe'] and (n['KetThucThucTe']<n['BatDauThucTe'] or n['BatDauThucTe']<run['MocDongGoi']):reasons.append('Mốc vận hành cần đối chiếu.')
        if candidate and any(n[k] and n[k]>repo.server_now() for k in ('BatDauThucTe','KetThucThucTe')):reasons.append('Mốc vận hành còn ở tương lai, cần đối chiếu.')
        for v,u in [('NhietDo','DonViNhietDo'),('ThoiGian','DonViThoiGian')]:
            if n[v] is None or n[v]<0 or not n[u]:reasons.append('Thiếu thông số/đơn vị '+v)
        if n['BieuDo']=='CHUA_RO' or not n['CanCu']:reasons.append('Thiếu căn cứ vận hành/biểu đồ.')
        m=repo.machine(header['MayId'])
        if n['CanDoiChieuMay'] or m['BanHienHanhId']!=n['BanMayLucGhiId']:reasons.append('Trạng thái máy cần đối chiếu.')
        if n['BatThuong']:reasons.append('Bất thường đã ghi: '+n['BatThuong'])
        results=[r for r in n['results'] if r['LanXuLyId'] in (None,run['LanXuLyId'])]
        for kind in ('CO_HOC','HOA_HOC','SINH_HOC'):
            rows=[r for r in results if r['Loai']==kind]
            if not rows:reasons.append('Thiếu phạm vi giám sát '+kind)
            for r in rows:
                if kind=='SINH_HOC':
                    if r['TrangThaiSH'] in ('SH-01','SH-03'):reasons.append('Sinh học chưa đủ căn cứ/kết quả.')
                elif not r['KetQua'] or not r['CanCu']:reasons.append('Thiếu kết quả/căn cứ '+kind)
        reasons.extend(self.cycles.package_issues(repo,repo.package(run['GoiId'])))
        return reasons

    def get(self,session,cycle_id):
        with self.storage.read() as repo:
            account,grants=principal(repo,self.sessions,session);h,runs=self.scoped(repo,account,grants,cycle_id)
            n=repo.content(h['NoiDungDaGuiId']);ids={r['LanXuLyId'] for r in runs}
            for r in runs:
                r['assessment']=repo.assessment(r['LanXuLyId']);r['issues']=self.issues(repo,h,n,r)
                # Mẻ gốc giữ nguyên; căn cứ hiệu lực có thể là bản đã T đánh giá lại riêng lần này.
                r['effective_content_id']=r['assessment']['NoiDungChuTrinhId'] if r['assessment'] else None
            if n:n['results']=[r for r in n['results'] if r['LanXuLyId'] is None or r['LanXuLyId'] in ids]
            return dict(header=h,content=n,packages=runs,issues=list(dict.fromkeys(x for r in runs for x in r['issues'])))

    def confirm(self,session,command_id,cycle_id,content_id,run_versions,decisions):
        try:identifier=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        if not decisions or len({d['run_id'] for d in decisions})!=len(decisions):raise BusinessError('Chọn tập lần xử lý không rỗng, không trùng.')
        normalized=[]
        for d in decisions:
            if d['conclusion'] not in ('CL-02','CL-03'):raise BusinessError('Kết luận không hợp lệ.')
            normalized.append(dict(run_id=d['run_id'],conclusion=d['conclusion'],basis=text(d['basis'],'Căn cứ kết luận',required=True)))
        digest=content_fingerprint(dict(cycle=cycle_id,content=content_id,versions=run_versions,decisions=normalized))
        try:
            with self.storage.write() as repo:
                account,grants=principal(repo,self.sessions,session,writing=True)
                h,visible=self.scoped(repo,account,grants,cycle_id);all_runs=repo.cycle_packages(cycle_id)
                selected=[]
                for d in normalized:
                    r=next((r for r in visible if r['LanXuLyId']==d['run_id']),None)
                    if not r:raise BusinessError('Lần xử lý ngoài phạm vi hoặc không thuộc mẻ.')
                    require_permission(account,grants,'XAC_NHAN_CHAT_LUONG',r['KhoaId']);selected.append(r)
                # Cùng hàng rào cha với Cycles.save/submit; không giữ khóa qua thời gian nhập GUI.
                for pid in sorted({r['PhieuId'] for r in all_runs}):repo.receipt(pid,lock=True)
                part_ids={a['PhanXuLyNguonId'] for r in all_runs for a in repo.allocations(r['GoiId'])}
                for pid in sorted(part_ids):repo.part(pid,lock=True)
                for r in sorted(all_runs,key=lambda r:r['GoiId']):repo.package(r['GoiId'],lock=True)
                repo.machine(h['MayId'],lock=True);h=repo.cycle(cycle_id,lock=True)
                if repo.command_group(identifier) not in (None,'CHAT_LUONG'):raise BusinessError('Mã thao tác thuộc nhóm khác.')
                saved=repo.quality_command(identifier)
                if saved:
                    if saved['NguoiThucHienId']!=account['TaiKhoanId'] or bytes(saved['DauNoiDung'])!=digest:raise BusinessError('Mã thao tác khác người/nội dung.')
                    return json.loads(saved['KetQua'])
                if content_id is None or h['NoiDungDaGuiId']!=content_id or h['NoiDungHienHanhId']!=content_id:raise BusinessError('Cần đúng bản hiện hành đã gửi.')
                n=repo.content(content_id);assessments=[]
                for d,r in zip(normalized,selected):
                    current=repo.one('SELECT * FROM dbo.LanXuLy WITH (UPDLOCK,HOLDLOCK) WHERE LanXuLyId=?',r['LanXuLyId'])
                    version_matches(current['PhienBan'],run_versions.get(r['LanXuLyId']))
                    if current['TrangThaiLX']!='LX-02' or repo.assessment(r['LanXuLyId']):raise BusinessError('Lần xử lý đã xác nhận hoặc chưa chờ đánh giá.')
                    reasons=self.issues(repo,h,n,r)
                    if d['conclusion']=='CL-02' and reasons:raise BusinessError('Chưa đủ căn cứ xác nhận đạt:\n'+'\n'.join(reasons))
                    assessments.append(repo.save_assessment(r,n,d,account['TaiKhoanId'],[x for x in n['results'] if x['LanXuLyId'] in (None,r['LanXuLyId'])]))
                result=dict(cycle_id=cycle_id,run_ids=[r['LanXuLyId'] for r in selected],assessment_ids=assessments,message='Đã xác nhận chất lượng đúng nội dung; chưa xác nhận lưu giữ hoặc bàn giao.')
                repo.save_quality_command(identifier,cycle_id,account['TaiKhoanId'],digest,result);return result
        except CommitIndeterminate:raise CommitUnknown(identifier) from None

    def resolve(self,session,command_id):
        try:identifier=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        with self.storage.read() as repo:
            account,grants=principal(repo,self.sessions,session);s=repo.quality_command(identifier)
            if not s:return None
            if s['NguoiThucHienId']!=account['TaiKhoanId']:raise BusinessError('Không được đối chiếu thao tác người khác.')
            result=json.loads(s['KetQua']);h,runs=self.scoped(repo,account,grants,result['cycle_id'])
            if not set(result['run_ids']).issubset({r['LanXuLyId'] for r in runs}):raise BusinessError('Không đủ quyền đối chiếu tập đã xác nhận.')
            return result
