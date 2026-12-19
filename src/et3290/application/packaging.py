"""Đóng gói: cân lượng và đối chiếu lại căn cứ trong một giao dịch."""
import json
from datetime import datetime
from uuid import UUID
from et3290.application.access import principal,require_permission
from et3290.application.receiving import version_matches
from et3290.application.processing import Processing,STAGES
from et3290.domain.receipt import text,quantity,instant,content_fingerprint
from et3290.domain.errors import BusinessError,CommitIndeterminate,CommitUnknown


class Packaging:
    def __init__(self,storage,sessions):
        self.storage,self.sessions=storage,sessions
        self.processing=Processing(storage,sessions)

    def header(self,repo,session,receipt_id,*,write=False):
        account,grants=principal(repo,self.sessions,session,writing=write)
        h=repo.receipt(receipt_id,lock=write)
        if not h:raise BusinessError('Không tìm thấy phiếu được phép.')
        require_permission(account,grants,'DONG_GOI',h['KhoaId'])
        return account,h

    def readiness(self,repo,h,p):
        reasons=self.processing.blockers(repo,h,p)
        events=self.processing.latest(repo.events(p['PhanXuLyNguonId']))
        reviews=repo.reviews(p['PhanXuLyNguonId']);review=reviews[-1] if reviews else None
        if not review or any(kind not in events or review[column]!=events[kind]['CongDoanId']
          for column,kind in zip(('LamSachId','KhuKhuanId','LamKhoId'),STAGES)):
            reasons.append('Chưa đối chiếu đúng tập công đoạn hiện hành của phần nguồn.')
        return reasons,review

    def get(self,session,receipt_id):
        with self.storage.read() as repo:
            _,h=self.header(repo,session,receipt_id)
            parts=repo.parts(receipt_id)
            for p in parts:
                p['remaining']=p['SoLuong']-repo.allocated(p['PhanXuLyNguonId'])
                p['blockers'],_=self.readiness(repo,h,p)
                p['line'],p['components']=repo.source_components(p)
            packages=repo.packages(receipt_id)
            for package in packages:
                package['allocations']=repo.allocations(package['GoiId'])
                package['blockers']=[]
                for a in package['allocations']:
                    p=next(p for p in parts if p['PhanXuLyNguonId']==a['PhanXuLyNguonId'])
                    reasons,review=self.readiness(repo,h,p)
                    package['blockers'].extend(reasons)
                    if not review or any(a['review'][column]!=review[column]
                      for column in ('LamSachId','KhuKhuanId','LamKhoId')):
                        package['blockers'].append('Căn cứ công đoạn của gói cần đối chiếu lại.')
            return dict(header=h,parts=parts,packages=packages)

    def create(self,session,command_id,receipt_id,expected,allocations,*,person,at,wrapping,basis,confirmed):
        try:command_id=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        if confirmed is not True:raise BusinessError('Cần đối chiếu thành phần thực tế trước khi tạo gói.')
        data={k:text(v,k,required=True,limit=200 if k=='person' else 2000) for k,v in dict(person=person,wrapping=wrapping,basis=basis).items()}
        data['at']=instant(at)
        if not data['at']:raise BusinessError('Cần mốc đóng gói thực tế; không tự lấy giờ lưu.')
        if not isinstance(allocations,list) or not allocations:raise BusinessError('Gói cần ít nhất một phần nguồn.')
        identifiers=[]
        for a in allocations:
            quantity(a['part_id'],'Mã phần',positive=True);quantity(a['amount'],'Lượng phân bổ',positive=True)
            if not isinstance(a.get('components'),dict):raise BusinessError('Cần thành phần thực tế theo phần nguồn.')
            for k,v in a['components'].items():
                quantity(k,'Mã thành phần',positive=True);quantity(v,'Lượng thành phần')
            identifiers.append(a['part_id'])
        if len(set(identifiers))!=len(identifiers):raise BusinessError('Một phần nguồn chỉ có một dòng trong yêu cầu gói.')
        digest=content_fingerprint(dict(receipt=receipt_id,expected=expected,allocations=allocations,data=data))
        try:
            with self.storage.write() as repo:
                actor,h=self.header(repo,session,receipt_id,write=True)
                if repo.command_group(command_id) not in (None,'DONG_GOI'):
                    raise BusinessError('Mã thao tác đã dùng cho nhóm chức năng khác.')
                saved=repo.packaging_command(command_id)
                if saved:
                    if saved['PhieuId']!=receipt_id or saved['NguoiThucHienId']!=actor['TaiKhoanId'] or bytes(saved['DauNoiDung'])!=digest:
                        raise BusinessError('Mã thao tác đã dùng cho người hoặc nội dung khác.')
                    return json.loads(saved['KetQua'])
                version_matches(h['PhienBan'],expected)
                checked=[];source_amounts={}
                for a in sorted(allocations,key=lambda a:a['part_id']):
                    p=repo.part(a['part_id'])
                    if not p or p['PhieuId']!=receipt_id:raise BusinessError('Phần nguồn không thuộc cùng phiếu được phép.')
                    version_matches(p['PhienBan'],a['version'])
                    reasons,review=self.readiness(repo,h,p)
                    if reasons:raise BusinessError('Phần nguồn chưa đủ căn cứ đóng gói:\n'+'\n'.join(reasons))
                    last=self.processing.latest(repo.events(p['PhanXuLyNguonId']))['LAM_KHO']
                    if datetime.fromisoformat(data['at'])<last['KetThucThucTe']:
                        raise BusinessError('Mốc đóng gói trước kết thúc làm khô; cần đối chiếu thực tế.')
                    if repo.allocated(p['PhanXuLyNguonId'])+a['amount']>p['SoLuong']:
                        raise BusinessError('Lượng phân bổ vượt lượng còn lại của phần nguồn.')
                    source=repo.source(p['NguonId'],h['NoiDungNhanHienHanhId'])
                    used=repo.one('''SELECT ISNULL(SUM(CONVERT(bigint,a.SoLuong)),0) n FROM dbo.PhanBoNguon a JOIN dbo.Goi g ON g.GoiId=a.GoiId WHERE g.TrangThaiGO='GO-01' AND a.NguonId=?''',p['NguonId'])['n']
                    source_amounts[p['NguonId']]=source_amounts.get(p['NguonId'],0)+a['amount']
                    if not source or used+source_amounts[p['NguonId']]>source['SoHopLe']:raise BusinessError('Phân bổ vượt nguồn nhận hợp lệ.')
                    line,components=repo.source_components(p)
                    actual={c['type_id']:c['amount']*a['amount'] for c in components}
                    if not actual or actual!=a['components']:
                        raise BusinessError('Thành phần thực tế chưa khớp căn cứ; bộ phải nguyên đơn vị, không tách hoặc gộp bù.')
                    checked.append((a,p,review,line,[dict(c,amount=actual[c['type_id']]) for c in components]))
                package=repo.insert_package(receipt_id,data,actor['TaiKhoanId'])
                for a,p,review,line,components in checked:
                    repo.add_allocation(package['GoiId'],p,review,line,a['amount'],components)
                result=dict(package_id=package['GoiId'],code=package['MaGoi'],receipt_id=receipt_id,message='Đã tạo gói; chưa lập mẻ hoặc xác nhận chất lượng.')
                repo.touch(receipt_id);repo.save_packaging_command(command_id,receipt_id,actor['TaiKhoanId'],digest,result)
                return result
        except CommitIndeterminate:raise CommitUnknown(command_id) from None

    def resolve(self,session,command_id):
        try:command_id=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        with self.storage.read() as repo:
            account,_=principal(repo,self.sessions,session)
            saved=repo.packaging_command(command_id)
            if not saved:return None
            self.header(repo,session,saved['PhieuId'])
            if saved['NguoiThucHienId']!=account['TaiKhoanId']:raise BusinessError('Không được đối chiếu lệnh của người khác.')
            return json.loads(saved['KetQua'])
