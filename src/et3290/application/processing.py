"""Ca sử dụng công đoạn; không chứa Qt hoặc câu SQL."""
import json
from uuid import UUID
from et3290.application.access import principal,require_permission
from et3290.application.receiving import version_matches
from et3290.domain.errors import BusinessError,CommitIndeterminate,CommitUnknown
from et3290.domain.receipt import quantity,text,instant,content_fingerprint

STAGES=('LAM_SACH','KHU_KHUAN','LAM_KHO')
STAGE_NAMES={'LAM_SACH':'Làm sạch','KHU_KHUAN':'Khử khuẩn','LAM_KHO':'Làm khô'}


class Processing:
    def __init__(self,storage,sessions):self.storage,self.sessions=storage,sessions

    def header(self,repo,session,receipt_id,*,write=False):
        account,grants=principal(repo,self.sessions,session,writing=write)
        h=repo.receipt(receipt_id,lock=write)
        if not h:raise BusinessError('Không tìm thấy phiếu trong phạm vi được cấp.')
        require_permission(account,grants,'GHI_CONG_DOAN',h['KhoaId'])
        return account,h

    def get(self,session,receipt_id):
        with self.storage.read() as repo:
            _,h=self.header(repo,session,receipt_id)
            parts=repo.parts(receipt_id)
            for p in parts:
                p['events']=repo.events(p['PhanXuLyNguonId']);p['reviews']=repo.reviews(p['PhanXuLyNguonId']);p['closure']=repo.closure(p['PhanXuLyNguonId'])
                p['blockers']=self.blockers(repo,h,p)
                latest=self.latest(p['events']);review=p['reviews'][-1] if p['reviews'] else None
                p['review_current']=bool(not p['blockers'] and review and all(
                    review[column]==latest[kind]['CongDoanId'] for column,kind in
                    [('LamSachId','LAM_SACH'),('KhuKhuanId','KHU_KHUAN'),('LamKhoId','LAM_KHO')]))
            return {'header':h,'sources':repo.sources(receipt_id,h['NoiDungNhanHienHanhId']) if h['NoiDungNhanHienHanhId'] else [],'parts':parts}

    @staticmethod
    def latest(events):return {r['LoaiCongDoan']:r for r in events}

    def blockers(self,repo,h,p):
        reasons=[]
        if not repo.source_basis_current(h,p):
            reasons.append('Chưa có bản nhận chính thức khớp căn cứ của phần xử lý.')
        if p['MocKetThuc'] is not None:reasons.append('Phần xử lý đã kết thúc.')
        if repo.affected(h['PhieuId'],p['DongId']):reasons.append('Dòng nguồn có đề nghị đính chính cần đối chiếu.')
        content=repo.inspection(repo.effective_content_id(p))
        if not content or content['SoBoDoiChieu']!='DA_LAM':reasons.append('Chưa đủ đối chiếu đầu vào sơ bộ tại khoa.')
        latest=self.latest(repo.events(p['PhanXuLyNguonId']));previous_end=None
        for kind in STAGES:
            r=latest.get(kind)
            if not r:reasons.append('Chưa ghi công đoạn '+STAGE_NAMES[kind]);continue
            if not r['NguoiThucHien'] or not r['CanCu'] or r['DiemThieu'] or r['BatDauThucTe'] is None or r['KetThucThucTe'] is None:
                reasons.append('Thiếu căn cứ/người/mốc hoặc có điểm thiếu: '+STAGE_NAMES[kind])
            start,end=r['BatDauThucTe'],r['KetThucThucTe']
            if start and end:
                if end<start or (previous_end and start<previous_end):reasons.append('Mốc thực tế cần đối chiếu: '+STAGE_NAMES[kind])
                previous_end=end
        return reasons

    def command(self,session,command_id,receipt_id,expected,part_id,part_version,action,payload,execute):
        try:command_id=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        digest=content_fingerprint({'receipt':receipt_id,'expected':expected,'part':part_id,'version':part_version,'action':action,'data':payload})
        try:
            with self.storage.write() as repo:
                account,h=self.header(repo,session,receipt_id,write=True)
                if repo.command_group(command_id) not in (None,'CONG_DOAN'):
                    raise BusinessError('Mã thao tác đã dùng cho nhóm chức năng khác.')
                saved=repo.processing_command(command_id)
                if saved:
                    if saved['PhieuId']!=receipt_id or saved['NguoiThucHienId']!=account['TaiKhoanId'] or saved['LoaiLenh']!=action or bytes(saved['DauNoiDung'])!=digest:
                        raise BusinessError('Mã thao tác đã dùng cho nội dung hoặc người khác.')
                    return json.loads(saved['KetQua'])
                version_matches(h['PhienBan'],expected)
                part=None
                if part_id is not None:
                    part=repo.part(part_id)
                    if not part or part['PhieuId']!=receipt_id:raise BusinessError('Phần nguồn không thuộc phiếu được phép.')
                    version_matches(part['PhienBan'],part_version)
                    if part['MocKetThuc']:raise BusinessError('Phần xử lý đã kết thúc.')
                    if action!='KET_THUC_PHAN' and repo.effective_content_id(part)!=h['NoiDungNhanHienHanhId'] and not repo.source_basis_current(h,part):raise BusinessError('Căn cứ nhận đã đổi; cần đối chiếu phần nguồn trước khi tiếp tục.')
                result=execute(repo,account,h,part)
                repo.touch(receipt_id)
                repo.save_processing_command(command_id,receipt_id,result['part_id'],account['TaiKhoanId'],action,digest,result)
                return result
        except CommitIndeterminate:raise CommitUnknown(command_id) from None

    def create_part(self,session,command_id,receipt_id,expected,source_id,amount):
        quantity(amount,'Số lượng phần',positive=True)
        def execute(repo,a,h,p):
            if h['TrangThaiPN'] not in ('PN-03','PN-04','PN-05'):raise BusinessError('Phiếu chưa có kết quả nhận để ghi công đoạn.')
            s=repo.source(source_id,h['NoiDungNhanHienHanhId'])
            if not s or s['PhieuId']!=receipt_id or not s['SoHopLe']:raise BusinessError('Không có phần nhận hợp lệ trong phiếu được phép.')
            if repo.allocated_parts(source_id)+amount>s['SoHopLe']:raise BusinessError('Tổng các phần vượt số lượng nhận hợp lệ đang được theo dõi.')
            part=repo.create_part(h,s,amount,a['TaiKhoanId'])
            return {'part_id':part,'receipt_id':receipt_id,'message':'Đã tạo phần xử lý, không tạo nguồn nhận mới.'}
        return self.command(session,command_id,receipt_id,expected,None,None,'TAO_PHAN',{'source':source_id,'amount':amount},execute)

    def record(self,session,command_id,receipt_id,expected,part_id,part_version,kind,*,person='',start=None,end=None,result='',basis='',missing='',reason=''):
        if kind not in STAGES:raise BusinessError('Loại công đoạn không hợp lệ.')
        data={k:text(v,k,required=k=='result',limit=200 if k=='person' else 2000) for k,v in dict(person=person,result=result,basis=basis,missing=missing,reason=reason).items()}
        data.update(start=instant(start),end=instant(end))
        def execute(repo,a,h,p):
            rows=repo.events(part_id)
            if any(r['LoaiCongDoan']==kind for r in rows):text(data['reason'],'Lý do bổ sung/sửa',required=True)
            repo.add_event(p,kind,data,a['TaiKhoanId']);repo.touch_part(part_id)
            return {'receipt_id':receipt_id,'part_id':part_id,'message':'Đã ghi thực tế và giữ lịch sử; chưa tự đủ bước tiếp.'}
        return self.command(session,command_id,receipt_id,expected,part_id,part_version,'GHI_CONG_DOAN',{'kind':kind,**data},execute)

    def review(self,session,command_id,receipt_id,expected,part_id,part_version,basis):
        basis=text(basis,'Căn cứ đối chiếu',required=True)
        def execute(repo,a,h,p):
            reasons=self.blockers(repo,h,p)
            if reasons:raise BusinessError('\n'.join(reasons))
            events=self.latest(repo.events(part_id));repo.add_review(p,events,basis,a['TaiKhoanId']);repo.touch_part(part_id)
            return {'receipt_id':receipt_id,'part_id':part_id,'message':'Đã lưu đối chiếu đúng phần và căn cứ; chưa tạo gói hoặc xác nhận chất lượng.'}
        return self.command(session,command_id,receipt_id,expected,part_id,part_version,'DOI_CHIEU',{'basis':basis},execute)

    def close_part(self,session,command_id,receipt_id,expected,part_id,part_version,reason):
        reason=text(reason,'Lý do kết thúc phần',required=True)
        def execute(repo,a,h,p):
            if repo.has_part_dependencies(part_id):raise BusinessError('Phần nguồn đã có phân bổ/gói phụ thuộc; không được kết thúc.')
            repo.close_part(p,reason,a['TaiKhoanId'])
            return {'receipt_id':receipt_id,'part_id':part_id,'message':'Đã kết thúc phần chưa có gói; giữ lịch sử và tính lại lượng phần đang hoạt động.'}
        return self.command(session,command_id,receipt_id,expected,part_id,part_version,'KET_THUC_PHAN',{'reason':reason},execute)

    def resolve(self,session,command_id):
        try:command_id=str(UUID(str(command_id)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        with self.storage.read() as repo:
            account,_=principal(repo,self.sessions,session)
            saved=repo.processing_command(command_id)
            if not saved:return None
            self.header(repo,session,saved['PhieuId'])
            if account['TaiKhoanId']!=saved['NguoiThucHienId']:raise BusinessError('Không được đối chiếu thao tác của người khác.')
            return json.loads(saved['KetQua'])
