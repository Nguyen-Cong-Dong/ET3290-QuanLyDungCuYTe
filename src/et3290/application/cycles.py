"""Máy/mẻ và giám sát: ghi thực tế, chưa kết luận chất lượng."""
import json
from uuid import UUID
from decimal import Decimal,InvalidOperation
from et3290.application.access import principal,require_permission,has_permission
from et3290.application.receiving import version_matches
from et3290.application.packaging import Packaging
from et3290.domain.receipt import text,quantity,instant,content_fingerprint
from et3290.domain.errors import BusinessError,CommitIndeterminate,CommitUnknown


def decimal_value(value):
    if value is None or value=='':return None
    try:
        if isinstance(value,(float,bool)):raise ValueError()
        d=Decimal(value)
        if not d.is_finite() or abs(d)>=Decimal('1000000000000000') or d!=d.quantize(Decimal('.001')):raise ValueError()
        return str(d)
    except (ValueError,InvalidOperation,TypeError):raise BusinessError('Thông số cần số thập phân hữu hạn, tối đa 3 chữ số lẻ; chưa biết để trống.') from None


class Cycles:
    def __init__(self,storage,sessions):
        self.storage,self.sessions=storage,sessions;self.packaging=Packaging(storage,sessions)

    @staticmethod
    def departments(grants):return sorted({g['KhoaId'] for g in grants if g['MaThaoTac']=='GHI_CHU_TRINH' and g['LoaiPhamVi']=='KHOA'})

    def scope(self,repo,account,grants,cycle_id,*,locking=False):
        c=repo.cycle(cycle_id)
        if not c:raise BusinessError('Không tìm thấy mẻ được phép.')
        packages=repo.cycle_packages(cycle_id)
        if not packages:raise BusinessError('Mẻ chưa có tập gói để kiểm phạm vi.')
        for p in packages:require_permission(account,grants,'GHI_CHU_TRINH',p['KhoaId'])
        if locking:
            for identifier in sorted({p['PhieuId'] for p in packages}):repo.receipt(identifier,lock=True)
            part_ids={a['PhanXuLyNguonId'] for p in packages for a in repo.allocations(p['GoiId'])}
            for identifier in sorted(part_ids):repo.part(identifier,lock=True)
            for p in sorted(packages,key=lambda p:p['GoiId']):repo.package(p['GoiId'],lock=True)
            machine=repo.machine(c['MayId'],lock=True);c=repo.cycle(cycle_id,lock=True)
        else:machine=repo.machine(c['MayId'])
        return c,packages,machine

    def result_access(self,repo,account,grants,result):
        if result.get('machine_id'):require_permission(account,grants,'QUAN_LY_MAY')
        else:self.scope(repo,account,grants,result['cycle_id'])

    def command(self,session,identifier,action,payload,execute):
        try:identifier=str(UUID(str(identifier)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        digest=content_fingerprint(dict(action=action,data=payload))
        try:
            with self.storage.write() as repo:
                account,grants=principal(repo,self.sessions,session,writing=True)
                if repo.command_group(identifier) not in (None,'ME_XU_LY'):raise BusinessError('Mã thao tác đã dùng cho nhóm khác.')
                saved=repo.cycle_command(identifier)
                if saved:
                    result=json.loads(saved['KetQua']);self.result_access(repo,account,grants,result)
                    if saved['NguoiThucHienId']!=account['TaiKhoanId'] or saved['LoaiLenh']!=action or bytes(saved['DauNoiDung'])!=digest:
                        raise BusinessError('Mã thao tác đã dùng cho người hoặc nội dung khác.')
                    return result
                result=execute(repo,account,grants)
                repo.save_cycle_command(identifier,account['TaiKhoanId'],action,digest,result);return result
        except CommitIndeterminate:raise CommitUnknown(identifier) from None

    def package_issues(self,repo,package,*,ignore_reprocessing=False,allow_closed=False):
        h=repo.receipt(package['PhieuId']);issues=[]
        if not ignore_reprocessing and repo.active_reprocessing(package['GoiId']):issues.append('Gói đang có quyết định xử lý lại; chưa đủ điều kiện bước mới.')
        if package['TrangThaiGO']!='GO-01' and not allow_closed:issues.append('Mã gói đã kết thúc.')
        allocations=repo.allocations(package['GoiId'])
        if not allocations:issues.append('Gói chưa có phân bổ nguồn.')
        for a in allocations:
            p=repo.part(a['PhanXuLyNguonId'],lock=False);reasons,review=self.packaging.readiness(repo,h,p);issues.extend(reasons)
            if not review or any(a['review'][k]!=review[k] for k in ('LamSachId','KhuKhuanId','LamKhoId')):
                issues.append('Công đoạn gắn với gói cần đối chiếu lại.')
        return issues

    def metadata(self,session):
        with self.storage.read() as repo:
            account,grants=principal(repo,self.sessions,session);departments=self.departments(grants)
            manager=has_permission(account,grants,'QUAN_LY_MAY')
            if not manager and not departments:raise BusinessError('Chưa có quyền máy hoặc mẻ được phân công.')
            packages=repo.candidate_packages(departments)
            for p in packages:p['issues']=self.package_issues(repo,p)
            return dict(machines=repo.machines(),packages=packages,cycles=repo.cycles(departments),can_manage=manager)

    def save_machine(self,session,command_id,identifier,expected,*,code,name,info='',state,basis,responsible,at=None):
        code=text(code,'Mã máy',required=True,limit=80)
        data=dict(name=text(name,'Tên máy',required=True,limit=200),info=text(info,'Thông tin'),state=state,
          basis=text(basis,'Căn cứ',required=True),responsible=text(responsible,'Người chịu trách nhiệm',required=True,limit=200),at=instant(at))
        if state not in ('MY-01','MY-02'):raise BusinessError('Tình trạng máy không hợp lệ.')
        def execute(repo,a,grants):
            require_permission(a,grants,'QUAN_LY_MAY')
            if identifier is not None:
                m=repo.machine(identifier,lock=True)
                if not m:raise BusinessError('Không tìm thấy máy.')
                version_matches(m['PhienBan'],expected)
                if m['MaMay']!=code:raise BusinessError('Giữ mã máy của lịch sử; chỉ sửa thông tin/trạng thái.')
            identifier_saved=repo.save_machine(identifier,code,data,a['TaiKhoanId'])
            return dict(machine_id=identifier_saved,message='Đã ghi máy/trạng thái và giữ lịch sử; không sửa kết quả mẻ cũ.')
        return self.command(session,command_id,'GHI_MAY',dict(identifier=identifier,expected=expected,code=code,**data),execute)

    def machine_history(self,session,identifier):
        with self.storage.read() as repo:
            account,grants=principal(repo,self.sessions,session)
            if not has_permission(account,grants,'QUAN_LY_MAY') and not self.departments(grants):raise BusinessError('Chưa có quyền máy/mẻ.')
            return repo.machine_history(identifier)

    def create(self,session,command_id,machine_id,machine_version,packages):
        if not isinstance(packages,list) or not packages:raise BusinessError('Cần chọn ít nhất một gói cho mẻ.')
        ids=[quantity(p['package_id'],'Mã gói',positive=True) for p in packages]
        if len(ids)!=len(set(ids)):raise BusinessError('Gói bị chọn trùng trong mẻ.')
        def execute(repo,a,grants):
            rows=[]
            for identifier in sorted(ids):
                p=repo.package(identifier)
                if not p:raise BusinessError('Không tìm thấy gói được phép.')
                rows.append(p)
            headers={}
            for identifier in sorted({p['PhieuId'] for p in rows}):
                h=repo.receipt(identifier,lock=True);require_permission(a,grants,'GHI_CHU_TRINH',h['KhoaId']);headers[identifier]=h
            part_ids={a['PhanXuLyNguonId'] for p in rows for a in repo.allocations(p['GoiId'])}
            for part_id in sorted(part_ids):repo.part(part_id,lock=True)
            for p in rows:
                p.update(repo.package(p['GoiId'],lock=True));given=next(x for x in packages if x['package_id']==p['GoiId'])
                version_matches(p['PhienBan'],given['version']);version_matches(headers[p['PhieuId']]['PhienBan'],given['receipt_version'])
                issues=self.package_issues(repo,p)
                if issues:raise BusinessError('Gói chưa đủ điều kiện lập mẻ:\n'+'\n'.join(issues))
                prior=repo.latest_run(p['GoiId']);prep=repo.preparation(p['GoiId'])
                if prior and not prep:raise BusinessError('Gói đã có lần xử lý; cần căn cứ chuẩn bị vòng mới.')
                if prep:
                    issues=repo.preparation_issues(p['GoiId'],prep)
                    if prior and prior['TrangThaiLX']!='LX-03':issues.append('Lần trước chưa kết thúc đánh giá.')
                    if issues:raise BusinessError('; '.join(issues))
            m=repo.machine(machine_id,lock=True)
            if not m:raise BusinessError('Không tìm thấy máy.')
            version_matches(m['PhienBan'],machine_version)
            if m['content']['TrangThaiMY']!='MY-01' or m['content']['MocThucTe'] is None:raise BusinessError('Máy ngừng hoặc chưa đủ căn cứ thời điểm được dùng; không lập mẻ mới.')
            c=repo.create_cycle(m,rows,a['TaiKhoanId'])
            return dict(cycle_id=c['ChuTrinhId'],code=c['MaChuTrinh'],message='Đã lập mẻ và lần xử lý; chưa ghi vận hành hoặc xác nhận chất lượng.')
        return self.command(session,command_id,'LAP_ME',dict(machine=machine_id,version=machine_version,packages=packages),execute)

    @staticmethod
    def normalize_results(results):
        normalized=[];seen=set()
        for r in results:
            kind=r['kind'];run=r.get('run_id');bio=r.get('bio');basis=text(r.get('basis',''),'Căn cứ giám sát');result=text(r.get('result',''),'Kết quả')
            if kind not in ('CO_HOC','HOA_HOC','SINH_HOC'):raise BusinessError('Loại giám sát không hợp lệ.')
            if run is not None:quantity(run,'Lần xử lý',positive=True)
            if (kind,run) in seen:raise BusinessError('Trùng loại giám sát trong cùng phạm vi.')
            seen.add((kind,run))
            if kind=='SINH_HOC':
                if bio not in ('SH-01','SH-02','SH-03','SH-04'):raise BusinessError('Cần xác định đúng tình trạng áp dụng sinh học.')
                if bio!='SH-01' and not basis:raise BusinessError('Tình trạng sinh học cần căn cứ áp dụng.')
                if (bio=='SH-04' and not result) or (bio!='SH-04' and result):raise BusinessError('Kết quả sinh học chưa khớp tình trạng áp dụng.')
            elif bio is not None:raise BusinessError('Trạng thái sinh học chỉ dành kết quả sinh học.')
            normalized.append(dict(kind=kind,run_id=run,bio=bio,basis=basis,result=result))
        if not any(r['kind']=='SINH_HOC' for r in normalized):normalized.append(dict(kind='SINH_HOC',run_id=None,bio='SH-01',basis='',result=''))
        return normalized

    def save(self,session,command_id,cycle_id,expected,*,operator='',start=None,end=None,temperature=None,temperature_unit='',duration=None,duration_unit='',chart='CHUA_RO',basis='',abnormal='',reason='',results=()):
        data={k:text(v,k,limit=200 if k=='operator' else 30 if k.endswith('_unit') else 2000) for k,v in dict(operator=operator,temperature_unit=temperature_unit,duration_unit=duration_unit,basis=basis,abnormal=abnormal,reason=reason).items()}
        data.update(start=instant(start),end=instant(end),temperature=decimal_value(temperature),duration=decimal_value(duration),chart=chart)
        if chart not in ('CHUA_RO','CO','KHONG'):raise BusinessError('Tình trạng biểu đồ không hợp lệ.')
        normalized=self.normalize_results(results)
        def execute(repo,a,grants):
            c,packages,m=self.scope(repo,a,grants,cycle_id,locking=True);version_matches(c['PhienBan'],expected)
            if repo.has_assessment(cycle_id):raise BusinessError('Mẻ đã có xác nhận chất lượng; không sửa trực tiếp nội dung.')
            if c['NoiDungHienHanhId'] and not data['reason']:raise BusinessError('Cần lý do bổ sung/sửa nội dung đã lưu.')
            runs={p['LanXuLyId'] for p in packages}
            if any(r['run_id'] is not None and r['run_id'] not in runs for r in normalized):raise BusinessError('Kết quả riêng gói phải thuộc đúng mẻ đang ghi.')
            content=repo.save_content(c,m,data,normalized,a['TaiKhoanId'])
            return dict(cycle_id=cycle_id,content_id=content,message='Đã ghi thực tế và giữ lịch sử; hồ sơ đang ghi, chưa gửi hoặc kết luận chất lượng.')
        return self.command(session,command_id,'GHI_KET_QUA',dict(cycle=cycle_id,expected=expected,data=data,results=normalized),execute)

    def get(self,session,cycle_id):
        with self.storage.read() as repo:
            account,grants=principal(repo,self.sessions,session);c,packages,m=self.scope(repo,account,grants,cycle_id)
            n=repo.content(c['NoiDungHienHanhId']);issues=[]
            for p in packages:issues.extend(self.package_issues(repo,repo.package(p['GoiId'])))
            if not n:issues.append('Chưa ghi nội dung vận hành/giám sát.')
            else:
                if not n['NguoiVanHanh'] or n['BatDauThucTe'] is None or n['KetThucThucTe'] is None:issues.append('Chưa đủ người/mốc vận hành thực tế.')
                if n['BatDauThucTe'] and n['KetThucThucTe'] and n['KetThucThucTe']<n['BatDauThucTe']:issues.append('Mốc thực tế đảo, cần đối chiếu.')
                if n['BatDauThucTe'] and any(n['BatDauThucTe']<p['MocDongGoi'] for p in packages):issues.append('Mốc bắt đầu trước đóng gói, cần đối chiếu.')
                for value,unit,label in [('NhietDo','DonViNhietDo','nhiệt độ'),('ThoiGian','DonViThoiGian','thời gian máy')]:
                    if n[value] is None or not n[unit] or n[value]<0:issues.append('Thông số/đơn vị cần đối chiếu: '+label)
                if n['BieuDo']=='CHUA_RO' or not n['CanCu']:issues.append('Chưa đủ căn cứ vận hành/biểu đồ.')
                if n['CanDoiChieuMay'] or n['BanMayLucGhiId']!=m['BanHienHanhId']:issues.append('Tình trạng máy thay đổi; đối chiếu với thời điểm vận hành, không tự kết luận mọi mẻ cũ sai.')
                if n['BatThuong']:issues.append('Bất thường đã ghi: '+n['BatThuong'])
                for r in n['results']:
                    if r['Loai']=='SINH_HOC' and r['TrangThaiSH'] in ('SH-01','SH-03'):issues.append('Sinh học chưa xác định áp dụng hoặc chưa có kết quả trong phạm vi đã ghi.')
                    elif r['Loai']!='SINH_HOC' and (not r['KetQua'] or not r['CanCu']):issues.append('Thiếu kết quả/căn cứ '+r['Loai'])
                for kind in ('CO_HOC','HOA_HOC','SINH_HOC'):
                    covered=[r for r in n['results'] if r['Loai']==kind]
                    if not any(r['LanXuLyId'] is None for r in covered) and any(not any(r['LanXuLyId']==p['LanXuLyId'] for r in covered) for p in packages):issues.append('Chưa đủ phạm vi giám sát '+kind)
            return dict(header=c,packages=packages,machine=m,content=n,history=repo.contents(cycle_id),issues=issues)

    def submit(self,session,command_id,cycle_id,expected,content_id):
        def execute(repo,a,grants):
            c,_,_=self.scope(repo,a,grants,cycle_id,locking=True);version_matches(c['PhienBan'],expected)
            if repo.has_assessment(cycle_id):raise BusinessError('Mẻ đã có xác nhận chất lượng; không gửi thay bản đã xác nhận.')
            if content_id is None or c['NoiDungHienHanhId']!=content_id:raise BusinessError('Cần đúng bản nội dung đã lưu để gửi đánh giá.')
            repo.submit(cycle_id)
            return dict(cycle_id=cycle_id,content_id=content_id,message='Đã gửi hồ sơ chờ đánh giá; giữ các mục thiếu, chưa có kết luận chất lượng hoặc quyền bàn giao.')
        return self.command(session,command_id,'GUI_DANH_GIA',dict(cycle=cycle_id,expected=expected,content=content_id),execute)

    def resolve(self,session,command_id):
        try:command_id=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        with self.storage.read() as repo:
            a,grants=principal(repo,self.sessions,session);saved=repo.cycle_command(command_id)
            if not saved:return None
            result=json.loads(saved['KetQua']);self.result_access(repo,a,grants,result)
            if saved['NguoiThucHienId']!=a['TaiKhoanId']:raise BusinessError('Không được đối chiếu thao tác của người khác.')
            return result
