"""Phản ánh, đối chiếu và quay về thực tế; không tự mở vòng xử lý mới."""
import json
from uuid import UUID
from datetime import datetime
from et3290.application.access import principal,require_permission,has_permission
from et3290.application.receiving import version_matches
from et3290.application.handover import Handover
from et3290.domain.receipt import text,quantity,instant,content_fingerprint
from et3290.domain.errors import BusinessError,CommitUnknown,CommitIndeterminate

REPORT='PHAN_ANH_SU_CO'
RECONCILE='DOI_CHIEU_SU_CO'
RETURN='GHI_NHAN_LAI'
PERMISSIONS={'PHAN_ANH':REPORT,'DOI_CHIEU':RECONCILE,'NHAN_LAI':RETURN,'BO_SUNG':RETURN,'XAC_NHAN':RETURN}

def command_uuid(command):
    try:return str(UUID(str(command)))
    except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None

class IncidentReturns:
    def __init__(self,storage,sessions):self.storage,self.sessions=storage,sessions;self.handover=Handover(storage,sessions)
    @staticmethod
    def access(repo,a,g,receipt,permission=None):
        h=repo.receipt(receipt)
        if not h:raise BusinessError('Không tìm thấy phiếu được phép.')
        if permission:require_permission(a,g,permission,h['KhoaId'])
        elif not any(has_permission(a,g,k,h['KhoaId']) for k in (REPORT,RECONCILE,RETURN)):raise BusinessError('Không được xem sự cố/nhận lại ngoài phạm vi.')
        return h
    def list_receipts(self,session):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session)
            deps=sorted({r['KhoaId'] for r in g if r['LoaiPhamVi']=='KHOA' and any(has_permission(a,g,k,r['KhoaId']) for k in (REPORT,RECONCILE,RETURN))})
            if not deps:return []
            marks=','.join('?' for _ in deps)
            return repo.all(f'SELECT PhieuId,MaPhieu,KhoaId FROM dbo.PhieuNhan WHERE KhoaId IN ({marks}) ORDER BY PhieuId DESC',*deps)
    def get(self,session,receipt):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);h=self.access(repo,a,g,receipt)
            events=repo.all('SELECT e.*,p.MaGoi FROM dbo.LuotGiaoGoi e JOIN dbo.Goi p ON p.GoiId=e.GoiId WHERE e.PhieuId=? ORDER BY e.LuotGiaoId',receipt)
            for e in events:
                e.update(repo.effective_event(e['LuotGiaoId']));r=repo.return_for_event(e['LuotGiaoId'])
                e['returned']=repo.returned(r['NhanLaiId']) if r else None
                e['return_history']=repo.all('SELECT * FROM dbo.BanThongTinNhanLai WHERE NhanLaiId=? ORDER BY SoBan',r['NhanLaiId']) if r else []
                e['allocations']=repo.allocations(e['GoiId'])
                for version in e['return_history']:
                    units=repo.all('SELECT * FROM dbo.LuongNhanLai WHERE NhanLaiId=? AND SoBan=?',version['NhanLaiId'],version['SoBan']);counts=repo.all('SELECT * FROM dbo.ThanhPhanNhanLai WHERE NhanLaiId=? AND SoBan=?',version['NhanLaiId'],version['SoBan'])
                    unit_map={x['PhanBoId']:x['SoLuongThucTe'] for x in units};count_map={(x['PhanBoId'],x['LoaiDungCuId']):x['SoLuongThucTe'] for x in counts};summary=[]
                    for allocation in e['allocations']:
                        value=unit_map.get(allocation['PhanBoId']);summary.append(f"Phân bổ {allocation['PhanBoId']}: {value if value is not None else 'chưa kiểm'} / {allocation['SoLuong']} {allocation['DonVi']}")
                        for c in allocation['components']:
                            value=count_map.get((allocation['PhanBoId'],c['LoaiDungCuId']));summary.append(f"{c['TenLoaiLucDong']}: {value if value is not None else 'chưa kiểm'} / {c['SoLuong']} chiếc")
                    version['quantity_summary']='; '.join(summary)
                if e['returned']:
                    rr=e['returned'];details=dict(units=[dict(allocation_id=x['PhanBoId'],amount=x['SoLuongThucTe']) for x in rr['units']],counts=[dict(allocation_id=x['PhanBoId'],type_id=x['LoaiDungCuId'],amount=x['SoLuongThucTe']) for x in rr['counts']]);rr['quantity_issues']=self.quantities(repo,e['GoiId'],details)
                e['package_version']=repo.package(e['GoiId'])['PhienBan']
            incidents=repo.all('SELECT * FROM dbo.HoSoSuCo WHERE PhieuId=? ORDER BY SuCoId',receipt)
            for i in incidents:i['history']=repo.incident_history(i['SuCoId'])
            return dict(header=h,events=events,incidents=incidents,can_report=has_permission(a,g,REPORT,h['KhoaId']),can_reconcile=has_permission(a,g,RECONCILE,h['KhoaId']),can_return=has_permission(a,g,RETURN,h['KhoaId']),actor=a['TaiKhoanId'])
    def command(self,session,command,receipt,action,data,execute,package=None):
        identifier=command_uuid(command);quantity(receipt,'Mã phiếu',positive=True)
        digest=content_fingerprint(dict(receipt=receipt,action=action,data=data,package=package))
        try:
            with self.storage.write() as repo:
                a,g=principal(repo,self.sessions,session,writing=True)
                # Chỉ đọc quyền/nhận diện trước khóa cha; mọi quyết định đọc lại trong giao dịch.
                repo.receipt(receipt,lock=True);self.access(repo,a,g,receipt,PERMISSIONS[action])
                if package:self.handover.lock_packages(repo,receipt,[package])
                if repo.command_group(identifier) not in (None,'SU_CO_NHAN_LAI'):raise BusinessError('Mã thao tác thuộc nhóm khác.')
                old=repo.incident_return_command(identifier)
                if old:
                    if old['NguoiThucHienId']!=a['TaiKhoanId'] or bytes(old['DauNoiDung'])!=digest:raise BusinessError('Mã thao tác khác người/nội dung.')
                    return json.loads(old['KetQua'])
                result=execute(repo,a,g)
                repo.save_incident_return_command(identifier,receipt,a['TaiKhoanId'],action,digest,result);return result
        except CommitIndeterminate:raise CommitUnknown(identifier) from None
    def resolve(self,session,command):
        identifier=command_uuid(command)
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);r=repo.incident_return_command(identifier)
            if not r:return None
            self.access(repo,a,g,r['PhieuId'],PERMISSIONS[r['LoaiLenh']])
            if r['NguoiThucHienId']!=a['TaiKhoanId']:raise BusinessError('Không đối chiếu lệnh người khác.')
            return json.loads(r['KetQua'])
    @staticmethod
    def event(repo,receipt,event_id,package=None):
        quantity(event_id,'Mã lượt giao',positive=True);e=repo.effective_event(event_id)
        if not e or e['PhieuId']!=receipt or package is not None and e['GoiId']!=package:raise BusinessError('Sai gói/lượt/phiếu hoặc chưa thực nhận; không đoán nhận diện.')
        return e
    def incident_write(self,session,command,receipt,content,*,part,basis='',at=None,reason='',incident_id=None,expected=None,event_id=None):
        if part not in ('K','N'):raise BusinessError('Phần sự cố không hợp lệ.')
        content=text(content,'Nội dung',required=True);basis=text(basis,'Căn cứ');reason=text(reason,'Lý do bổ sung');at=instant(at)
        action='PHAN_ANH' if part=='K' else 'DOI_CHIEU'
        def execute(repo,a,g):
            if at and datetime.fromisoformat(at)>repo.server_now():raise BusinessError('Mốc sự cố ở tương lai.')
            if incident_id:
                h=repo.incident(incident_id)
                if not h or h['PhieuId']!=receipt:raise BusinessError('Hồ sơ sự cố ngoài phiếu.')
                version_matches(h['PhienBan'],expected)
                if event_id!=h['LuotGiaoId']:raise BusinessError('Không chuyển nhận diện hồ sơ; ghi đối chiếu riêng.')
                history=[r for r in repo.incident_history(incident_id) if r['Phan']==part]
                if part=='K' and history and history[0]['NguoiGhiId']!=a['TaiKhoanId']:raise BusinessError('K chỉ được bổ sung phần phản ánh của chính mình.')
                if history and not reason:raise BusinessError('Bổ sung phần đã có cần lý do.')
                i=incident_id;number=len(history)+1
            else:
                e=self.event(repo,receipt,event_id) if event_id else None
                i=repo.one('INSERT dbo.HoSoSuCo(PhieuId,LuotGiaoId,GoiId,LanXuLyId,DotId,NguoiLapId) OUTPUT inserted.SuCoId VALUES (?,?,?,?,?,?)',receipt,e['LuotGiaoId'] if e else None,e['GoiId'] if e else None,e['LanXuLyId'] if e else None,e['DotId'] if e else None,a['TaiKhoanId'])['SuCoId'];number=1
            repo.execute('INSERT dbo.NoiDungSuCo(SuCoId,Phan,SoBan,NoiDung,CanCu,LyDo,NguoiGhiId,MocThucTe) VALUES (?,?,?,?,?,?,?,CONVERT(datetimeoffset(0),?))',i,part,number,content,basis,reason,a['TaiKhoanId'],at)
            repo.execute('UPDATE dbo.HoSoSuCo SET SoBan=SoBan+1 WHERE SuCoId=?',i)
            return dict(incident_id=i,message='Đã ghi phần '+part+' có lịch sử; không tự tạo nhận lại hoặc kết luận trách nhiệm.')
        return self.command(session,command,receipt,action,dict(content=content,part=part,basis=basis,at=at,reason=reason,id=incident_id,expected=expected,event=event_id),execute)
    @staticmethod
    def return_data(data):
        d={k:text(data.get(k,''),label,required=k in ('giver','receiver','location','reason'),limit=200 if k in ('giver','receiver') else 2000) for k,label in [('giver','Người giao'),('receiver','Người nhận'),('location','Vị trí thực tế'),('reason','Lý do ghi/bổ sung'),('components','Thành phần/hiện trạng thực tế'),('difference','Chênh lệch và đơn vị cần đối chiếu'),('basis','Căn cứ nhận lại')]}
        d.update(at=instant(data.get('at')),wrapping=data.get('wrapping'),opened=data.get('opened'))
        if not d['at']:raise BusinessError('Nhận lại thực tế cần mốc xác định, không dùng giờ lưu thay thế.')
        if d['wrapping'] not in ('NGUYEN_VEN','HONG','CHUA_RO') or d['opened'] not in ('CO','KHONG','CHUA_RO'):raise BusinessError('Tình trạng bao gói/đã mở không hợp lệ.')
        for kind in ('units','counts'):
            rows=data.get(kind,[])
            if not isinstance(rows,list):raise BusinessError('Chi tiết lượng phải là danh sách.')
            normalized=[];seen=set()
            for row in rows:
                allocation=quantity(row.get('allocation_id'),'Phân bổ',positive=True);type_id=quantity(row.get('type_id'),'Loại thành phần',positive=True) if kind=='counts' else None
                key=(allocation,type_id)
                if key in seen:raise BusinessError('Chi tiết lượng bị trùng.')
                seen.add(key);amount=row.get('amount')
                if amount is not None:
                    quantity(amount,'Số lượng thực tế')
                    if amount>2147483647:raise BusinessError('Số lượng thực tế vượt miền cho phép.')
                normalized.append(dict(allocation_id=allocation,amount=amount,**(dict(type_id=type_id) if kind=='counts' else {})))
            d[kind]=sorted(normalized,key=lambda r:(r['allocation_id'],r.get('type_id',0)))
        return d
    @staticmethod
    def quantities(repo,package,d):
        allocations=repo.allocations(package);units={r['allocation_id']:r['amount'] for r in d['units']};counts={(r['allocation_id'],r['type_id']):r['amount'] for r in d['counts']}
        expected_units={r['PhanBoId']:r['SoLuong'] for r in allocations};expected_counts={(r['PhanBoId'],c['LoaiDungCuId']):c['SoLuong'] for r in allocations for c in r['components']}
        if set(units)-set(expected_units) or set(counts)-set(expected_counts):raise BusinessError('Chi tiết lượng ngoài phân bổ/thành phần gói; không tráo nguồn.')
        d['units']=[dict(allocation_id=i,amount=units.get(i)) for i in expected_units]
        d['counts']=[dict(allocation_id=i,type_id=t,amount=counts.get((i,t))) for i,t in expected_counts]
        issues=[]
        for r in allocations:
            actual=units.get(r['PhanBoId'])
            if actual!=r['SoLuong']:issues.append(f"Phân bổ {r['PhanBoId']}: thực tế {actual if actual is not None else 'chưa kiểm'} / gốc {r['SoLuong']} {r['DonVi']}")
            for c in r['components']:
                actual=counts.get((r['PhanBoId'],c['LoaiDungCuId']))
                if actual!=c['SoLuong']:issues.append(f"Thành phần {c['TenLoaiLucDong']}: thực tế {actual if actual is not None else 'chưa kiểm'} / gốc {c['SoLuong']} chiếc")
        return issues
    def record_actual(self,session,command,receipt,event_id,package,expected,data,*,return_id=None,return_version=None):
        quantity(package,'Mã gói',positive=True);d=self.return_data(data)
        def execute(repo,a,g):
            e=self.event(repo,receipt,event_id,package);p=repo.package(package);version_matches(p['PhienBan'],expected)
            at=datetime.fromisoformat(d['at'])
            if at<e['MocThucTe'] or at>repo.server_now():raise BusinessError('Mốc nhận lại phải từ mốc giao hiệu lực đến hiện tại.')
            old=repo.return_for_event(event_id)
            if return_id and repo.one('SELECT TOP (1) QuyetDinhId FROM dbo.QuyetDinhXuLyLai WHERE NhanLaiId=?',return_id):raise BusinessError('Bản nhận lại đã có quyết định phụ thuộc; ghi hiện trạng mới trong hồ sơ quyết định, không sửa ngầm bản gốc.')
            if return_id:
                if not old or old['NhanLaiId']!=return_id:raise BusinessError('Sai sự kiện nhận lại cần bổ sung.')
                version_matches(old['PhienBan'],return_version);h=old
            else:
                if old:raise BusinessError('Lượt đã nhận lại; bổ sung đúng sự kiện, không ghi lần quay về thứ hai.')
                i=repo.one('INSERT dbo.NhanLaiGoi(LuotGiaoId,GoiId,LanXuLyId,PhieuId,DotId,NguoiGhiId) OUTPUT inserted.NhanLaiId VALUES (?,?,?,?,?,?)',event_id,package,e['LanXuLyId'],receipt,e['DotId'],a['TaiKhoanId'])['NhanLaiId'];h=dict(NhanLaiId=i,GoiId=package,SoBan=None)
            actual_data={**d};self.quantities(repo,package,actual_data)
            number=repo.append_return(h,actual_data,a['TaiKhoanId'])
            return dict(return_id=h['NhanLaiId'],version=number,message='Đã ghi nhận lại thực tế, chờ đối chiếu; nguồn và giấy giao cũ không đổi.')
        return self.command(session,command,receipt,'BO_SUNG' if return_id else 'NHAN_LAI',dict(event=event_id,expected=expected,data=d,id=return_id,version=return_version),execute,package)
    def confirm(self,session,command,receipt,return_id,expected,content_version,basis,*,reconciled=False):
        basis=text(basis,'Căn cứ xác nhận đối chiếu',required=True)
        if reconciled is not True:raise BusinessError('Phải đối chiếu đúng bản thông tin, không tự coi chênh lệch đã giải quyết.')
        # Lấy nhận diện bất biến để khóa cha trước con; kiểm lại trong transaction ghi.
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);self.access(repo,a,g,receipt,RETURN);outline=repo.returned(return_id)
            if not outline or outline['PhieuId']!=receipt:raise BusinessError('Sự kiện nhận lại ngoài phiếu.')
        def execute(repo,a,g):
            h=repo.returned(return_id);version_matches(h['PhienBan'],expected)
            if h['SoBan']!=content_version or h['confirmation']:raise BusinessError('Bản đã đổi hoặc đã xác nhận; tải lại đúng bản.')
            d=h['content'];e=self.event(repo,receipt,h['LuotGiaoId'],h['GoiId'])
            if not d['CanCu'] or not d['ThanhPhan'] or d['DaMo']=='CHUA_RO' or d['BaoGoi']=='CHUA_RO':raise BusinessError('Chưa đủ căn cứ/hiện trạng/thành phần để xác nhận nhận lại.')
            details=dict(units=[dict(allocation_id=r['PhanBoId'],amount=r['SoLuongThucTe']) for r in h['units']],counts=[dict(allocation_id=r['PhanBoId'],type_id=r['LoaiDungCuId'],amount=r['SoLuongThucTe']) for r in h['counts']])
            issues=self.quantities(repo,h['GoiId'],details)
            if issues:raise BusinessError('Lượng/thành phần chưa đối chiếu khớp: '+'; '.join(issues))
            if d['ChenhLech']:raise BusinessError('Còn chênh lệch; bổ sung đúng bản và căn cứ xử lý, không ép khớp hoặc tự tăng nguồn.')
            if d['MocThucTe']<e['MocThucTe'] or d['MocThucTe']>repo.server_now():raise BusinessError('Mốc nhận lại không còn khớp lượt giao hiệu lực.')
            repo.execute('INSERT dbo.XacNhanNhanLai(NhanLaiId,SoBan,CanCu,NguoiGhiId) VALUES (?,?,?,?)',return_id,h['SoBan'],basis,a['TaiKhoanId'])
            repo.execute('UPDATE dbo.NhanLaiGoi SET SoBan=SoBan WHERE NhanLaiId=?',return_id)
            return dict(return_id=return_id,message='Đã xác nhận đối chiếu đúng bản; chưa mở xử lý lại hoặc quyền bàn giao mới.')
        return self.command(session,command,receipt,'XAC_NHAN',dict(id=return_id,expected=expected,version=content_version,basis=basis,reconciled=reconciled),execute,outline['GoiId'])
