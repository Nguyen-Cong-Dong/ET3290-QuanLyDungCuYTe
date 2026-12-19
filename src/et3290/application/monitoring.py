"""Sửa giám sát bằng snapshot ứng viên; N không tự đổi kết luận của T."""
import json
from uuid import UUID
from et3290.application.access import principal,has_permission,require_permission
from et3290.application.cycles import Cycles,decimal_value
from et3290.application.quality import Quality
from et3290.application.receiving import version_matches
from et3290.domain.receipt import text,instant,content_fingerprint
from et3290.domain.errors import BusinessError,CommitUnknown,CommitIndeterminate

EDIT='DE_NGHI_SUA_GIAM_SAT'
CONFIRM='XAC_NHAN_CHAT_LUONG'
FIELDS={'operator':'NguoiVanHanh','start':'BatDauThucTe','end':'KetThucThucTe',
 'temperature':'NhietDo','temperature_unit':'DonViNhietDo','duration':'ThoiGian',
 'duration_unit':'DonViThoiGian','chart':'BieuDo','basis':'CanCu','abnormal':'BatThuong'}


def payload(n):
    d={k:(n[v] if n[v] is not None else '') for k,v in FIELDS.items()}
    for k in ('start','end'):d[k]=n[FIELDS[k]].isoformat() if n[FIELDS[k]] else None
    for k in ('temperature','duration'):d[k]=str(n[FIELDS[k]]) if n[FIELDS[k]] is not None else None
    results=[dict(kind=r['Loai'],run_id=r['LanXuLyId'],bio=r['TrangThaiSH'],basis=r['CanCu'] or '',result=r['KetQua'] or '') for r in n['results']]
    return d,results


def common_key(n):
    return tuple(None if n[v]=='' else n[v] for v in FIELDS.values())+(n['BanMayLucGhiId'],n['CanDoiChieuMay'])


def result_key(n,run):
    return sorted((r['Loai'],r['TrangThaiSH'] or '',r['CanCu'] or '',r['KetQua'] or '')
                  for r in n['results'] if r['LanXuLyId']==run)


class MonitoringCorrections:
    def __init__(self,storage,sessions):
        self.storage,self.sessions=storage,sessions;self.quality=Quality(storage,sessions)

    def scope(self,repo,a,g,cycle,action=None,locking=False):
        h,runs=repo.outline(cycle) if locking else (repo.cycle(cycle),repo.cycle_packages(cycle))
        if not h:raise BusinessError('Không tìm thấy mẻ được phép.')
        visible=[r for r in runs if any(has_permission(a,g,x,r['KhoaId']) for x in ([action] if action else [EDIT,CONFIRM]))]
        if not visible:raise BusinessError('Không có quyền sửa/đánh giá lại trong phạm vi mẻ.')
        if locking:
            for i in sorted({r['PhieuId'] for r in runs}):repo.receipt(i,lock=True)
            for i in sorted({p['PhanXuLyNguonId'] for r in runs for p in repo.allocations(r['GoiId'])}):repo.part(i,lock=True)
            for r in sorted(runs,key=lambda r:r['GoiId']):repo.package(r['GoiId'],lock=True)
            repo.machine(h['MayId'],lock=True);h=repo.cycle(cycle,lock=True)
            runs=repo.cycle_packages(cycle)
            visible=[r for r in runs if any(has_permission(a,g,x,r['KhoaId']) for x in ([action] if action else [EDIT,CONFIRM]))]
        return h,runs,visible

    def list_cycles(self,session):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session)
            deps=sorted({x['KhoaId'] for x in g if x['MaThaoTac'] in (EDIT,CONFIRM) and x['KhoaId'] is not None})
            if not deps:raise BusinessError('Chưa có quyền sửa/đánh giá lại giám sát.')
            marks=','.join('?' for _ in deps)
            return repo.all(f'''SELECT DISTINCT c.ChuTrinhId,c.MaChuTrinh FROM dbo.ChuTrinh c JOIN dbo.LanXuLy l ON l.ChuTrinhId=c.ChuTrinhId
              JOIN dbo.Goi goi ON goi.GoiId=l.GoiId JOIN dbo.PhieuNhan p ON p.PhieuId=goi.PhieuId
              WHERE p.KhoaId IN ({marks}) AND EXISTS(SELECT 1 FROM dbo.DanhGiaChatLuong d WHERE d.ChuTrinhId=c.ChuTrinhId)
              ORDER BY c.ChuTrinhId DESC''',*deps)

    def get(self,session,cycle_id):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);h,all_runs,visible=self.scope(repo,a,g,cycle_id)
            ids={r['LanXuLyId'] for r in visible}
            def filtered(n):
                if n:n['results']=[r for r in n['results'] if r['LanXuLyId'] is None or r['LanXuLyId'] in ids]
                return n
            for r in visible:
                r['assessment']=repo.assessment(r['LanXuLyId']);r['delivered']=repo.delivery_in_run(r['GoiId'],r['LanXuLyId']) is not None
                r['can_edit']=has_permission(a,g,EDIT,r['KhoaId']);r['can_decide']=has_permission(a,g,CONFIRM,r['KhoaId'])
                r['effective']=filtered(repo.content(r['assessment']['NoiDungChuTrinhId'])) if r['assessment'] else None
            proposals=[]
            for p in repo.proposals(cycle_id):
                scope=[r for r in repo.monitoring_scope(p['DeNghiId'],p['SoBan']) if r['LanXuLyId'] in ids]
                if not scope:continue
                p['scope']=scope;p['version']=repo.proposal_version(p['DeNghiId'],p['SoBan'])
                p['content']=filtered(repo.content(p['version']['NoiDungUngVienId']))
                proposals.append(p)
            return dict(header=h,packages=visible,content=filtered(repo.content(h['NoiDungHienHanhId'])),proposals=proposals,machine=repo.machine(h['MayId']))

    def command(self,session,command_id,cycle_id,action,data,execute):
        try:identifier=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        digest=content_fingerprint(dict(cycle=cycle_id,action=action,data=data))
        try:
            with self.storage.write() as repo:
                a,g=principal(repo,self.sessions,session,writing=True)
                h,runs,visible=self.scope(repo,a,g,cycle_id,EDIT if action=='DE_NGHI' else CONFIRM,True)
                if repo.command_group(identifier) not in (None,'SUA_GIAM_SAT'):raise BusinessError('Mã thao tác thuộc nhóm khác.')
                old=repo.monitoring_command(identifier)
                if old:
                    result=json.loads(old['KetQua']);self.check_result(a,g,action,result,runs)
                    if old['NguoiThucHienId']!=a['TaiKhoanId'] or bytes(old['DauNoiDung'])!=digest:raise BusinessError('Mã thao tác khác người/nội dung.')
                    return result
                result=execute(repo,a,g,h,runs,visible)
                repo.save_monitoring_command(identifier,cycle_id,a['TaiKhoanId'],action,digest,result)
                return result
        except CommitIndeterminate:raise CommitUnknown(identifier) from None

    @staticmethod
    def check_result(a,g,action,result,runs):
        for identifier in result['run_ids']:
            r=next((r for r in runs if r['LanXuLyId']==identifier),None)
            if not r:raise BusinessError('Kết quả không thuộc mẻ.')
            require_permission(a,g,EDIT if action=='DE_NGHI' else CONFIRM,r['KhoaId'])

    def propose(self,session,command_id,cycle_id,expected,base_content_id,data,results,reason,proposal_id=None,proposal_version=None):
        reason=text(reason,'Lý do đề nghị/bổ sung',required=True)
        d={k:text(data.get(k,''),k,limit=200 if k=='operator' else 30 if k.endswith('_unit') else 2000)
           for k in ('operator','temperature_unit','duration_unit','basis','abnormal')}
        d.update(start=instant(data.get('start')),end=instant(data.get('end')),temperature=decimal_value(data.get('temperature')),duration=decimal_value(data.get('duration')),chart=data.get('chart','CHUA_RO'),reason=reason)
        if d['chart'] not in ('CO','KHONG','CHUA_RO'):raise BusinessError('Tình trạng biểu đồ không hợp lệ.')
        normalized=Cycles.normalize_results(results)
        def execute(repo,a,g,h,runs,visible):
            version_matches(h['PhienBan'],expected)
            if not repo.has_assessment(cycle_id):raise BusinessError('Mẻ chưa đánh giá: dùng chức năng ghi mẻ hiện hành.')
            base=repo.content(base_content_id)
            if not base or base['ChuTrinhId']!=cycle_id:raise BusinessError('Bản gốc không thuộc mẻ.')
            old=repo.proposal(proposal_id) if proposal_id else None
            if proposal_id:
                if not old or old['ChuTrinhId']!=cycle_id:raise BusinessError('Không tìm thấy đề nghị thuộc mẻ.')
                version_matches(old['PhienBan'],proposal_version)
                if any(x['Loai'] for x in repo.monitoring_scope(proposal_id,old['SoBan'])):raise BusinessError('Đề nghị đã có quyết định; lập đề nghị mới trên căn cứ hiện hành.')
                if repo.proposal_version(proposal_id,old['SoBan'])['NoiDungGocId']!=base_content_id:raise BusinessError('Giữ đúng bản gốc của đề nghị đang bổ sung.')
            ids={r['LanXuLyId'] for r in visible}
            if any(r['run_id'] is not None and r['run_id'] not in ids for r in normalized):raise BusinessError('Kết quả riêng ngoài phạm vi.')
            # Giữ nguyên kết quả riêng của khoa không được phép đọc/sửa.
            merged=normalized+[r for r in payload(base)[1] if r['run_id'] is not None and r['run_id'] not in ids]
            content=repo.save_content(h,repo.machine(h['MayId']),d,merged,a['TaiKhoanId'],promote=False,base_id=base_content_id)
            candidate=repo.content(content)
            common=common_key(base)!=common_key(candidate) or result_key(base,None)!=result_key(candidate,None)
            affected=[r for r in runs if common or result_key(base,r['LanXuLyId'])!=result_key(candidate,r['LanXuLyId'])]
            if not affected:raise BusinessError('Chưa có thay đổi giám sát so với bản gốc.')
            for r in affected:
                require_permission(a,g,EDIT,r['KhoaId'])
                assessment=repo.assessment(r['LanXuLyId'])
                if assessment:
                    effective=repo.content(assessment['NoiDungChuTrinhId'])
                    if common_key(effective)!=common_key(base) or result_key(effective,None)!=result_key(base,None) or result_key(effective,r['LanXuLyId'])!=result_key(base,r['LanXuLyId']):
                        raise BusinessError('Bản gốc đã cũ so với căn cứ hiệu lực; chọn bản mới trước khi đề nghị.')
            identifier,number=repo.save_proposal(cycle_id,old,base_content_id,content,affected,reason,a['TaiKhoanId'])
            repo.execute('UPDATE dbo.ChuTrinh SET NoiDungHienHanhId=NoiDungHienHanhId WHERE ChuTrinhId=?',cycle_id)
            return dict(cycle_id=cycle_id,proposal_id=identifier,number=number,content_id=content,run_ids=[r['LanXuLyId'] for r in affected],message='Đã lưu đề nghị riêng; chưa đổi kết luận của T hoặc bản mẻ gốc.')
        return self.command(session,command_id,cycle_id,'DE_NGHI',dict(expected=expected,base=base_content_id,data=d,results=normalized,proposal=proposal_id,version=proposal_version),execute)

    def decide(self,session,command_id,cycle_id,proposal_id,expected,content_id,run_versions,decisions,*,dismiss=False):
        if not decisions or len({d['run_id'] for d in decisions})!=len(decisions):raise BusinessError('Chọn các lần xử lý không rỗng, không trùng.')
        normalized=[]
        for d in decisions:
            conclusion=d.get('conclusion')
            if not dismiss and conclusion not in ('CL-02','CL-03'):raise BusinessError('Chọn rõ đạt hoặc không đạt.')
            normalized.append(dict(run_id=d['run_id'],conclusion=None if dismiss else conclusion,basis=text(d['basis'],'Căn cứ quyết định',required=True)))
        action='KHONG_AP_DUNG' if dismiss else 'DANH_GIA'
        def execute(repo,a,g,h,runs,visible):
            p=repo.proposal(proposal_id)
            if not p or p['ChuTrinhId']!=cycle_id:raise BusinessError('Đề nghị không thuộc mẻ.')
            version_matches(p['PhienBan'],expected)
            v=repo.proposal_version(proposal_id,p['SoBan'])
            if v['NoiDungUngVienId']!=content_id:raise BusinessError('Cần đúng bản đề nghị hiện hành.')
            n=repo.content(content_id);scope=repo.monitoring_scope(proposal_id,p['SoBan']);selected=[]
            for d in normalized:
                r=next((r for r in visible if r['LanXuLyId']==d['run_id']),None)
                s=next((s for s in scope if s['LanXuLyId']==d['run_id']),None)
                if not r or not s:raise BusinessError('Lần xử lý ngoài phạm vi đề nghị/quyền.')
                require_permission(a,g,CONFIRM,r['KhoaId'])
                if s['Loai']:raise BusinessError('Phạm vi đã có quyết định cho bản đề nghị này.')
                version_matches(r['PhienBan'],run_versions.get(d['run_id']))
                current=repo.assessment(d['run_id'])
                if not dismiss and (current['DanhGiaId'] if current else None)!=s['DanhGiaGocId']:raise BusinessError('Đã có đánh giá khác; đối chiếu bản gốc trước xác nhận lại.')
                assessment=None
                if not dismiss:
                    issues=self.quality.issues(repo,h,n,r,candidate=True)
                    if d['conclusion']=='CL-02' and issues:raise BusinessError('Chưa đủ căn cứ xác nhận đạt:\n'+'\n'.join(issues))
                    assessment=repo.save_assessment(r,n,d,a['TaiKhoanId'],[x for x in n['results'] if x['LanXuLyId'] in (None,d['run_id'])])
                repo.decision(p,d['run_id'],action,d['basis'],a['TaiKhoanId'],assessment);selected.append(d['run_id'])
            return dict(cycle_id=cycle_id,proposal_id=proposal_id,run_ids=selected,message='Đã ghi quyết định T đúng bản và phạm vi; giữ lịch sử và các hạn chế độc lập khác.')
        return self.command(session,command_id,cycle_id,action,dict(proposal=proposal_id,version=expected,content=content_id,versions=run_versions,decisions=normalized),execute)

    def resolve(self,session,command_id):
        try:identifier=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);s=repo.monitoring_command(identifier)
            if not s:return None
            if s['NguoiThucHienId']!=a['TaiKhoanId']:raise BusinessError('Không đối chiếu thao tác người khác.')
            _,runs,_=self.scope(repo,a,g,s['ChuTrinhId']);result=json.loads(s['KetQua']);self.check_result(a,g,s['LoaiLenh'],result,runs)
            return result
