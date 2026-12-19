"""Thực nhận chống giao trùng; đủ giấy là bước xác nhận độc lập."""
import json
from datetime import datetime
from uuid import UUID
from et3290.application.access import principal,require_permission,has_permission
from et3290.application.keeping import Keeping
from et3290.application.receiving import version_matches
from et3290.domain.receipt import text,quantity,instant,content_fingerprint
from et3290.domain.errors import BusinessError,CommitUnknown,CommitIndeterminate


class Handover:
    def __init__(self,storage,sessions):
        self.storage,self.sessions=storage,sessions;self.keeping=Keeping(storage,sessions)

    def receipt_access(self,repo,a,grants,receipt,write=False):
        h=repo.receipt(receipt,lock=False)
        if not h:raise BusinessError('Không tìm thấy phiếu được phép.')
        if write:require_permission(a,grants,'BAN_GIAO',h['KhoaId'])
        elif not (has_permission(a,grants,'BAN_GIAO',h['KhoaId']) or has_permission(a,grants,'XEM_PHIEU',h['KhoaId'])):raise BusinessError('Không được xem bàn giao ngoài phạm vi.')
        return h

    def list_receipts(self,session):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session)
            departments=sorted({r['KhoaId'] for r in g if r['LoaiPhamVi']=='KHOA' and (has_permission(a,g,'BAN_GIAO',r['KhoaId']) or has_permission(a,g,'XEM_PHIEU',r['KhoaId']))})
            if not departments:return []
            marks=','.join('?' for _ in departments)
            return repo.all(f'SELECT PhieuId,MaPhieu,KhoaId FROM dbo.PhieuNhan WHERE KhoaId IN ({marks}) ORDER BY PhieuId DESC',*departments)

    def list(self,session,receipt_id=None):
        receipts=self.list_receipts(session)
        if receipt_id is not None and receipt_id not in {h['PhieuId'] for h in receipts}:raise BusinessError('Không được xem phiếu ngoài phạm vi.')
        ids=[receipt_id] if receipt_id is not None else [h['PhieuId'] for h in receipts]
        if not ids:return []
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session)
            for i in ids:self.receipt_access(repo,a,g,i)
            marks=','.join('?' for _ in ids)
            return repo.all(f'SELECT * FROM dbo.DotBanGiao WHERE PhieuId IN ({marks}) ORDER BY DotId DESC',*ids)

    def candidates(self,session,receipt_id):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);self.receipt_access(repo,a,g,receipt_id,True);now=repo.server_now()
            rows=repo.packages(receipt_id)
            result=[]
            for p in rows:
                issues=self.keeping.reasons(repo,p,now);r=repo.current_run(p['GoiId'])
                # Gói đã nhận thực tế không xuất hiện như ứng viên giao mới.
                if repo.outstanding(p['GoiId']) or r and repo.delivery_in_run(p['GoiId'],r['LanXuLyId']):continue
                p.update(issues=issues,eligible=not issues,LanXuLyId=r['LanXuLyId'] if r else None);result.append(p)
            return result

    def scoped(self,repo,a,g,identifier,write=False):
        h=repo.handover(identifier)
        if not h:raise BusinessError('Không tìm thấy đợt được phép.')
        self.receipt_access(repo,a,g,h['PhieuId'],write)
        return h

    def totals(self,repo,rows):
        result={'BO':0,'CHIEC':0}
        for r in rows:
            if r['TrangThaiBG']=='BG-02':
                for a in repo.allocations(r['GoiId']):result[a['DonVi']]+=a['SoLuong']
        return result

    def get(self,session,handover_id):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);h=self.scoped(repo,a,g,handover_id);n=repo.handover_content(h['NoiDungHienHanhId']);r=repo.receipt(h['PhieuId'])
            history=repo.all('SELECT * FROM dbo.NoiDungBanGiao WHERE DotId=? ORDER BY SoBan',handover_id)
            official=repo.one('SELECT * FROM dbo.BanGiaoChinhThuc WHERE BanChinhThucId=?',h['BanChinhThucId'])
            return dict(header=h,content=n,history=history,actual_totals=self.totals(repo,n['results']) if n else {'BO':0,'CHIEC':0},official_totals=self.totals(repo,repo.handover_content(official['NoiDungBanGiaoId'])['results']) if official else {'BO':0,'CHIEC':0},can_write=has_permission(a,g,'BAN_GIAO',r['KhoaId']))

    def command(self,session,identifier,action,payload,execute):
        try:identifier=str(UUID(str(identifier)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        digest=content_fingerprint(dict(action=action,data=payload))
        try:
            with self.storage.write() as repo:
                a,g=principal(repo,self.sessions,session,writing=True)
                if repo.command_group(identifier) not in (None,'BAN_GIAO'):raise BusinessError('Mã thao tác thuộc nhóm khác.')
                old=repo.handover_command(identifier)
                if old:
                    result=json.loads(old['KetQua']);self.scoped(repo,a,g,result['handover_id'],True)
                    if result.get('correction_proposal'):
                        header=repo.handover(result['handover_id']);dep=repo.receipt(header['PhieuId'])['KhoaId'];require_permission(a,g,'LAP_BO_SUNG_RUT_DINH_CHINH_GIAO',dep)
                    if old['NguoiThucHienId']!=a['TaiKhoanId'] or old['LoaiLenh']!=action or bytes(old['DauNoiDung'])!=digest:raise BusinessError('Mã thao tác khác người/nội dung.')
                    return result
                result=execute(repo,a,g);repo.save_handover_command(identifier,a['TaiKhoanId'],action,digest,result);return result
        except CommitIndeterminate:raise CommitUnknown(identifier) from None

    def lock_packages(self,repo,receipt,ids):
        repo.receipt(receipt,lock=True)
        packages=[repo.package(i) for i in sorted(ids)]
        if any(not p or p['PhieuId']!=receipt for p in packages):raise BusinessError('Gói phải cùng phiếu/khoa của đợt.')
        for part in sorted({a['PhanXuLyNguonId'] for p in packages for a in repo.allocations(p['GoiId'])}):repo.part(part,lock=True)
        packages=[repo.package(p['GoiId'],lock=True) for p in packages]
        runs=[r for p in packages for r in repo.all('SELECT * FROM dbo.LanXuLy WHERE GoiId=? ORDER BY SoLan',p['GoiId'])]
        cycles=[repo.cycle(r['ChuTrinhId']) for r in runs if r]
        for m in sorted({c['MayId'] for c in cycles}):repo.machine(m,lock=True)
        for c in sorted({r['ChuTrinhId'] for r in runs if r}):repo.cycle(c,lock=True)
        return packages

    def create(self,session,command_id,receipt_id,packages,note=''):
        quantity(receipt_id,'Mã phiếu',positive=True);note=text(note,'Ghi chú')
        if not packages or len({r['package_id'] for r in packages})!=len(packages):raise BusinessError('Chọn tập gói không rỗng, không trùng.')
        for r in packages:quantity(r['package_id'],'Mã gói',positive=True)
        def execute(repo,a,g):
            self.receipt_access(repo,a,g,receipt_id,True);rows=self.lock_packages(repo,receipt_id,[r['package_id'] for r in packages]);now=repo.server_now();versions={r['package_id']:r['version'] for r in packages}
            result=[]
            for p in rows:
                version_matches(p['PhienBan'],versions[p['GoiId']]);issues=self.keeping.reasons(repo,p,now)
                if issues:raise BusinessError(p['MaGoi']+': '+'; '.join(issues))
                run=repo.current_run(p['GoiId']);result.append(dict(GoiId=p['GoiId'],LanXuLyId=run['LanXuLyId'],TrangThaiBG='BG-01',NguoiGiao='',NguoiNhan='',MocThucTe=None,LyDo='',LuotGiaoId=None))
            identifier=repo.create_handover(receipt_id,a['TaiKhoanId']);h=repo.handover(identifier)
            content=repo.save_handover_content(h,result,note,'',a['TaiKhoanId'])
            return dict(handover_id=identifier,content_id=content,message='Đã lập đợt nháp; chưa ghi nhận thực giao.')
        return self.command(session,command_id,'LAP_DOT',dict(receipt=receipt_id,packages=packages,note=note),execute)

    def locked_content(self,repo,a,g,identifier,expected,content_id=None,correction_proposal=None):
        h=self.scoped(repo,a,g,identifier,True);n=repo.handover_content(h['NoiDungHienHanhId'])
        self.lock_packages(repo,h['PhieuId'],[r['GoiId'] for r in n['results']]);h=repo.handover(identifier,True);version_matches(h['PhienBan'],expected)
        if h['BanChinhThucId'] is not None:
            if correction_proposal is None:raise BusinessError('Bản bàn giao chính thức không sửa trực tiếp.')
            require_permission(a,g,'LAP_BO_SUNG_RUT_DINH_CHINH_GIAO',repo.receipt(h['PhieuId'])['KhoaId'])
            if not repo.one("SELECT DeNghiId FROM dbo.DeNghiDinhChinhGiao WHERE DeNghiId=? AND DotId=? AND TrangThaiDC='DC-01'",correction_proposal,identifier):raise BusinessError('Cần đề nghị chờ đúng đợt để ghi bổ sung thực tế riêng.')
        if content_id is not None and content_id!=h['NoiDungHienHanhId']:raise BusinessError('Bản nội dung đã thay đổi; đối chiếu bản mới.')
        return h,repo.handover_content(h['NoiDungHienHanhId'])

    def record_results(self,session,command_id,handover_id,expected,results,reason='',*,_correction_proposal=None):
        reason=text(reason,'Lý do sửa',required=True)
        if not results or len({r['package_id'] for r in results})!=len(results):raise BusinessError('Tập kết quả không rỗng, không trùng.')
        data=[]
        for r in results:
            if r['state'] not in ('BG-01','BG-02','BG-04'):raise BusinessError('Kết quả giao không hợp lệ.')
            data.append(dict(GoiId=quantity(r['package_id'],'Mã gói',positive=True),TrangThaiBG=r['state'],NguoiGiao=text(r.get('giver',''),'Người giao',limit=200),NguoiNhan=text(r.get('receiver',''),'Người nhận',limit=200),MocThucTe=instant(r.get('at')),LyDo=text(r.get('reason',''),'Lý do từ chối')))
        def execute(repo,a,g):
            h,n=self.locked_content(repo,a,g,handover_id,expected,correction_proposal=_correction_proposal);old={r['GoiId']:r for r in n['results']}
            if set(old)!={r['GoiId'] for r in data}:raise BusinessError('Giữ đúng tập gói của đợt; không bỏ sự kiện đã ghi.')
            now=repo.server_now();new=[]
            for d in data:
                previous=old[d['GoiId']];r={**d,'LanXuLyId':previous['LanXuLyId'],'LuotGiaoId':None}
                if previous['TrangThaiBG']=='BG-02':
                    same_fields=all(previous[k]==v for k,v in d.items() if k!='MocThucTe')
                    same_time=bool(d['MocThucTe']) and datetime.fromisoformat(d['MocThucTe'])==previous['MocThucTe']
                    if not same_fields or not same_time:raise BusinessError('Không đổi/xóa sự kiện thực nhận; cần nhánh đối chiếu tuần 12.')
                    r=previous
                elif d['TrangThaiBG']=='BG-02':
                    if not d['NguoiGiao'] or not d['NguoiNhan'] or not d['MocThucTe']:raise BusinessError('Thực nhận cần người giao/nhận và mốc thực tế.')
                    at=datetime.fromisoformat(d['MocThucTe'])
                    if at>now:raise BusinessError('Mốc thực giao chưa được ở tương lai.')
                    p=repo.package(d['GoiId']);run=repo.current_run(p['GoiId'])
                    if not run or run['LanXuLyId']!=previous['LanXuLyId']:raise BusinessError('Lần xử lý của gói đã thay đổi.')
                    issues=self.keeping.reasons(repo,p,now,ignore_handover_proposal=_correction_proposal)
                    if issues:raise BusinessError(p['MaGoi']+': '+'; '.join(issues))
                    kept=repo.keeping(p['LuuGiuHienHanhId']);assessment=repo.assessment(run['LanXuLyId']);content=repo.content(assessment['NoiDungChuTrinhId'])
                    if (kept['MocThucTe'] and at<kept['MocThucTe']) or (content['KetThucThucTe'] and at<content['KetThucThucTe']) or at>=kept['HanDung']:raise BusinessError('Mốc thực giao không khớp lưu giữ/xử lý/hạn dùng.')
                    r['LuotGiaoId']=repo.receive_package(h,r,a['TaiKhoanId'])
                    repo.save_keeping(p,dict(location='Tại khoa theo lượt giao '+str(r['LuotGiaoId']),position='KHOA',wrapping=kept['BaoGoi'],expires=kept['HanDung'].isoformat(),expiry_basis=kept['CanCuHan'],responsible=d['NguoiGiao'],at=d['MocThucTe'],note='Thực nhận đã ghi, giấy được theo dõi riêng.',reason='Bàn giao thực tế'),a['TaiKhoanId'])
                elif d['TrangThaiBG']=='BG-04' and not d['LyDo']:raise BusinessError('Từ chối gói cần lý do.')
                new.append(r)
            content=repo.save_handover_content(h,new,n['GhiChu'],reason,a['TaiKhoanId'])
            result=dict(handover_id=handover_id,content_id=content,message='Đã ghi kết quả thực tế; chưa tự xác nhận đủ giấy.')
            if _correction_proposal is not None:result['correction_proposal']=_correction_proposal
            return result
        payload=dict(batch=handover_id,expected=expected,results=data,reason=reason)
        if _correction_proposal is not None:payload['correction_proposal']=_correction_proposal
        return self.command(session,command_id,'GHI_KET_QUA',payload,execute)

    def record_signature(self,session,command_id,handover_id,expected,content_id,side,signer,reference,*,actually_signed=False,at=None,reason=''):
        if side not in ('GIAO_KSNK','NHAN_KHOA') or actually_signed is not True:raise BusinessError('Cần đối chiếu giấy đã ký đúng phía và nội dung.')
        signer=text(signer,'Người ký',required=True,limit=200);reference=text(reference,'Tham chiếu giấy',required=True);at=instant(at);reason=text(reason,'Lý do sửa căn cứ')
        def execute(repo,a,g):
            h,n=self.locked_content(repo,a,g,handover_id,expected,content_id);previous=next((s for s in n['signatures'] if s['BenKy']==side),None)
            if previous and not reason:raise BusinessError('Cần lý do thay căn cứ ký đã ghi.')
            if at and datetime.fromisoformat(at)>repo.server_now():raise BusinessError('Mốc ký chưa được ở tương lai.')
            signature=repo.save_handover_signature(h,n,side,signer,reference,at,previous['CanCuKyId'] if previous else None,reason,a['TaiKhoanId'])
            repo.execute('UPDATE dbo.DotBanGiao SET NoiDungHienHanhId=NoiDungHienHanhId WHERE DotId=?',handover_id)
            return dict(handover_id=handover_id,content_id=content_id,signature_id=signature,message='Đã ghi căn cứ giấy đúng nội dung; chưa chốt chứng từ.')
        return self.command(session,command_id,'GHI_KY',dict(batch=handover_id,expected=expected,content=content_id,side=side,signer=signer,reference=reference,at=at,reason=reason),execute)

    def finalize(self,session,command_id,handover_id,expected,content_id):
        def execute(repo,a,g):
            h,n=self.locked_content(repo,a,g,handover_id,expected,content_id);received=[r for r in n['results'] if r['TrangThaiBG']=='BG-02']
            if not received:raise BusinessError('Chưa có gói thực nhận để xác nhận chứng từ.')
            sides={s['BenKy']:s['CanCuKyId'] for s in n['signatures']}
            if set(sides)!={'GIAO_KSNK','NHAN_KHOA'}:raise BusinessError('Chưa đủ căn cứ ký giấy hai bên đúng bản nội dung.')
            for r in received:
                p=repo.package(r['GoiId']);run=repo.one('SELECT * FROM dbo.LanXuLy WHERE LanXuLyId=? AND GoiId=?',r['LanXuLyId'],r['GoiId'])
                basis=repo.one('SELECT * FROM dbo.CanCuChatLuongLucGiao WHERE LuotGiaoId=? AND LanXuLyId=?',r['LuotGiaoId'],r['LanXuLyId'])
                assessment=repo.one('SELECT * FROM dbo.DanhGiaChatLuong WHERE DanhGiaId=?',basis['DanhGiaId']) if basis else None
                issues=self.keeping.cycles.package_issues(repo,p,ignore_reprocessing=True,allow_closed=True)
                physical=repo.one('SELECT * FROM dbo.LuotGiaoGoi WHERE LuotGiaoId=?',r['LuotGiaoId'])
                if not run or not assessment or assessment['KetLuan']!='CL-02' or repo.pending_monitoring(r['LanXuLyId']):issues.append('Căn cứ chất lượng lúc giao/giám sát cần đối chiếu.')
                if not physical or physical['GoiId']!=r['GoiId'] or physical['LanXuLyId']!=r['LanXuLyId'] or physical['DotId']!=handover_id:issues.append('Sự kiện thực nhận không khớp đợt/lần.')
                if issues:raise BusinessError(p['MaGoi']+': '+'; '.join(issues))
            official=repo.finalize_handover(h,n,sides['GIAO_KSNK'],sides['NHAN_KHOA'],a['TaiKhoanId'])
            return dict(handover_id=handover_id,content_id=content_id,official_id=official,message='Đã xác nhận chứng từ; không tạo lần thực giao mới.')
        return self.command(session,command_id,'CHOT_GIAY',dict(batch=handover_id,expected=expected,content=content_id),execute)

    def resolve(self,session,command_id):
        try:identifier=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);saved=repo.handover_command(identifier)
            if not saved:return None
            result=json.loads(saved['KetQua']);self.scoped(repo,a,g,result['handover_id'],True)
            if result.get('correction_proposal'):
                header=repo.handover(result['handover_id']);require_permission(a,g,'LAP_BO_SUNG_RUT_DINH_CHINH_GIAO',repo.receipt(header['PhieuId'])['KhoaId'])
            if saved['NguoiThucHienId']!=a['TaiKhoanId']:raise BusinessError('Không được đối chiếu lệnh người khác.')
            return result
