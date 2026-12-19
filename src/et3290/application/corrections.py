"""Đính chính nhận sau chốt và đối chiếu căn cứ phần; không chứa Qt hoặc SQL."""
from copy import deepcopy
from datetime import datetime
import json
from uuid import UUID
from et3290.application.receiving import Receiving,version_matches
from et3290.application.access import principal,require_permission,has_permission
from et3290.application.processing import Processing,STAGES
from et3290.domain.errors import BusinessError,CommitIndeterminate,CommitUnknown
from et3290.domain.receipt import content_fingerprint,text,instant,validate_inspection
from et3290.domain.source_basis import line_key

EDIT='LAP_BO_SUNG_RUT_DINH_CHINH_NHAN'
CONFIRM='XAC_NHAN_DINH_CHINH_NHAN'
BIND='DOI_CHIEU_CAN_CU_NGUON'


class ReceiptCorrections:
    def __init__(self,storage,sessions):
        self.storage,self.sessions=storage,sessions;self.receiving=Receiving(storage,sessions)

    def get(self,session,receipt):
        with self.storage.read() as repo:
            a,g,h=self.receiving._read_header(repo,session,receipt)
            if not h['BanNhanChinhThucId']:raise BusinessError('Phiếu chưa có bản nhận chính thức.')
            official=repo.official(h['BanNhanChinhThucId']);content=repo.inspection(official['NoiDungNhanId'])
            pending=repo.pending(receipt);p=repo.proposal(pending[0]['DeNghiId']) if pending else None
            affected=[r['DongId'] for r in p['affected']] if p else []
            return dict(header=h,official=content,proposal=p,history=repo.proposals(receipt),declaration=repo.declaration(h['BanKeKhaiGuiId']),definitions=repo.definitions(),
              conflicts=repo.conflicts(h,p['content']) if p else [],packages=repo.impact_packages(receipt,affected),
              signatures=repo.signatures(p['content']['NoiDungNhanId']) if p else [],can_edit=has_permission(a,g,EDIT,h['KhoaId']),can_confirm=has_permission(a,g,CONFIRM,h['KhoaId']))

    def _command(self,session,command,receipt,expected,permission,operation,payload,execute):
        def run(repo,a,g,h):
            if h['TrangThaiPN']!='PN-05' or not h['BanNhanChinhThucId']:raise BusinessError('Chỉ đính chính phiếu đã chốt nhận.')
            result=execute(repo,a,h);repo.touch(receipt)
            return dict(receipt_id=receipt,**result)
        return self.receiving._command(session,command,permission,receipt,expected,dict(operation=operation,**payload),run)

    @staticmethod
    def selected(repo,h,proposal,version):
        p=repo.proposal(proposal)
        if not p or p['PhieuId']!=h['PhieuId'] or p['TrangThaiDC']!='DC-01':raise BusinessError('Đề nghị không còn chờ hoặc ngoài phiếu.')
        version_matches(p['PhienBan'],version)
        if p['BanGocId']!=h['BanNhanChinhThucId']:raise BusinessError('Bản chính thức gốc đã thay đổi.')
        return p

    def propose(self,session,command,receipt,expected,lines,reason,*,proposal_id=None,proposal_version=None,preliminary='DA_LAM',note=''):
        lines=deepcopy(lines);reason=text(reason,'Lý do đề nghị/bổ sung',required=True);note=text(note,'Ghi chú')
        if preliminary not in ('DA_LAM','CHUA_LAM','KHONG_RO','CHUA_DOI_CHIEU'):raise BusinessError('Tình trạng sơ bộ không hợp lệ.')
        def execute(repo,a,h):
            p=self.selected(repo,h,proposal_id,proposal_version) if proposal_id is not None else None
            if p is None and repo.pending(receipt):raise BusinessError('Đã có đề nghị đang chờ; bổ sung đúng bản hiện hành.')
            declared={d['DongId']:d for d in repo.declaration(h['BanKeKhaiGuiId'])['lines']}
            if len(lines)!=len(declared) or {l.line_id for l in lines}!=set(declared):raise BusinessError('Giữ đầy đủ các dòng của đúng phiếu; không thêm/bỏ/trộn dòng.')
            states=[]
            for line in lines:
                original=declared[line.line_id];components={}
                if original['DonVi']=='BO':
                    line.definition_id=line.definition_id or original['DinhMucLucGuiId'];d=repo.definition(line.definition_id)
                    if not d or d['LoaiBoId']!=original['LoaiId']:raise BusinessError('Định mức không thuộc loại bộ.')
                    if line.definition_id!=original['DinhMucLucGuiId']:text(line.definition_reason,'Căn cứ đổi định mức',required=True)
                    components={c['LoaiDungCuId']:c['SoLuong'] for c in d['components']}
                elif line.definition_id is not None:raise BusinessError('Dòng lẻ không gắn định mức bộ.')
                line.received_at=instant(line.received_at);states.append(validate_inspection(line,original['DonVi'],components))
            if 'DK-01' in states:raise BusinessError('Đề nghị phải kiểm đầy đủ các dòng; không tự xóa kết quả cũ.')
            base=repo.inspection(repo.official(h['BanNhanChinhThucId'])['NoiDungNhanId'])
            shadow=dict(h,NoiDungNhanHienHanhId=p['content']['NoiDungNhanId'] if p else base['NoiDungNhanId'])
            content=repo.save_inspection(shadow,lines,states,a['TaiKhoanId'],reason,preliminary,note,promote=False)
            candidate=repo.inspection(content);affected=[i for i in declared if line_key(base,i)!=line_key(candidate,i)]
            if not affected and base['GhiChu']==note:raise BusinessError('Nội dung đề nghị không đổi so với bản chính thức.')
            if p is None:p=repo.proposal(repo.new_proposal(h,a['TaiKhoanId']))
            repo.add_proposal_version(h,p,content,affected,reason,a['TaiKhoanId'])
            repo.audit(receipt,a['TaiKhoanId'],'DE_NGHI_DINH_CHINH_NHAN',reason,before=base['NoiDungNhanId'],after=content)
            return dict(proposal_id=p['DeNghiId'],content_id=content,message='Đã lưu bản đề nghị riêng; chưa thay số nhận chính thức.')
        return self._command(session,command,receipt,expected,EDIT,'PROPOSE',dict(lines=lines,reason=reason,proposal=proposal_id,version=proposal_version,preliminary=preliminary,note=note),execute)

    def record_signature(self,session,command,receipt,expected,proposal_id,proposal_version,content_id,side,name,paper,*,actually_signed=False,at=None,previous=None,reason=''):
        name=text(name,'Người ký',required=True,limit=200);paper=text(paper,'Tham chiếu giấy',required=True);at=instant(at)
        reason=text(reason,'Lý do sửa căn cứ',required=previous is not None)
        if actually_signed is not True or side not in ('GIAO_KHOA','NHAN_KSNK'):raise BusinessError('Cần đối chiếu giấy đã ký đúng phía và bản nội dung.')
        def execute(repo,a,h):
            p=self.selected(repo,h,proposal_id,proposal_version)
            if p['content']['NoiDungNhanId']!=content_id:raise BusinessError('Chữ ký phải đúng bản đề nghị hiện hành.')
            signatures=repo.signatures(content_id)
            if previous is not None and not any(s['CanCuKyId']==previous and s['BenKy']==side for s in signatures):raise BusinessError('Căn cứ cũ không còn hiện hành hoặc khác phía.')
            if previous is None and any(s['BenKy']==side for s in signatures):raise BusinessError('Phía ký đã có căn cứ; chọn sửa có lý do.')
            if at and datetime.fromisoformat(at)>repo.server_now():raise BusinessError('Giờ ký không được ở tương lai.')
            identifier=repo.add_signature(content_id,side,name,paper,at,a['TaiKhoanId'],previous,reason)
            return dict(signature_id=identifier,message='Đã ghi căn cứ đúng bản đề nghị; chưa xác nhận đính chính.')
        return self._command(session,command,receipt,expected,EDIT,'SIGN',dict(proposal=proposal_id,version=proposal_version,content=content_id,side=side,name=name,paper=paper,at=at,previous=previous,reason=reason),execute)

    def confirm(self,session,command,receipt,expected,proposal_id,proposal_version,content_id):
        def execute(repo,a,h):
            p=self.selected(repo,h,proposal_id,proposal_version)
            if p['content']['NoiDungNhanId']!=content_id:raise BusinessError('Bản nội dung đề nghị đã thay đổi.')
            issues=repo.conflicts(h,p['content'])
            if issues:raise BusinessError('\n'.join(issues))
            signatures=repo.signatures(content_id)
            if {s['BenKy'] for s in signatures}!={'GIAO_KHOA','NHAN_KSNK'}:raise BusinessError('Chưa đủ căn cứ ký giấy hai bên đúng bản đề nghị.')
            repo.review_signatures(content_id,a['TaiKhoanId'],[s['CanCuKyId'] for s in signatures],True)
            identifier=repo.confirm_proposal(h,p,a['TaiKhoanId'])
            repo.audit(receipt,a['TaiKhoanId'],'XAC_NHAN_DINH_CHINH_NHAN','Đủ căn cứ và đã đối chiếu phụ thuộc.',before=h['NoiDungNhanHienHanhId'],after=content_id,official=identifier)
            return dict(official_id=identifier,message='Đã xác nhận bản nhận mới; phần nguồn thay đổi cần đối chiếu căn cứ riêng.')
        return self._command(session,command,receipt,expected,CONFIRM,'CONFIRM',dict(proposal=proposal_id,version=proposal_version,content=content_id),execute)

    def end_pending(self,session,command,receipt,expected,proposal_id,proposal_version,reason):
        reason=text(reason,'Lý do kết thúc đề nghị',required=True)
        def execute(repo,a,h):
            p=self.selected(repo,h,proposal_id,proposal_version);repo.close_proposal(p,'DC-03',reason,a['TaiKhoanId'])
            repo.audit(receipt,a['TaiKhoanId'],'RUT_DINH_CHINH_NHAN',reason,after=p['content']['NoiDungNhanId'])
            return dict(proposal_id=proposal_id,message='Đã kết thúc đề nghị chờ, giữ toàn bộ lịch sử và bản chính thức.')
        return self._command(session,command,receipt,expected,EDIT,'END',dict(proposal=proposal_id,version=proposal_version,reason=reason),execute)

    def resolve(self,session,command):
        try:command=str(UUID(str(command)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);saved=repo.command(command)
            if not saved:return None
            h=repo.receipt(saved['PhieuId']);require_permission(a,g,saved['LoaiLenh'],h['KhoaId'])
            if saved['NguoiThucHienId']!=a['TaiKhoanId']:raise BusinessError('Không đối chiếu lệnh người khác.')
            return json.loads(saved['KetQua'])


class SourceReconciliation:
    def __init__(self,storage,sessions):self.storage,self.sessions=storage,sessions

    def get(self,session,receipt):
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);h=repo.receipt(receipt)
            if not h:raise BusinessError('Không tìm thấy phiếu được phép.')
            require_permission(a,g,BIND,h['KhoaId'])
            parts=repo.parts(receipt)
            for p in parts:p['bindings']=repo.binding_history(p['PhanXuLyNguonId'])
            return dict(header=h,parts=parts,official=repo.official(h['BanNhanChinhThucId']) if h['BanNhanChinhThucId'] else None)

    def rebind(self,session,command,receipt,expected,part_id,part_version,target_official,basis):
        try:command=str(UUID(str(command)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        basis=text(basis,'Căn cứ đối chiếu',required=True)
        digest=content_fingerprint(dict(receipt=receipt,expected=expected,part=part_id,version=part_version,target=target_official,basis=basis))
        try:
            with self.storage.write() as repo:
                a,g=principal(repo,self.sessions,session,writing=True);h=repo.receipt(receipt,lock=True)
                if not h:raise BusinessError('Không tìm thấy phiếu được phép.')
                require_permission(a,g,BIND,h['KhoaId'])
                if repo.command_group(command) not in (None,'CAN_CU_NGUON'):raise BusinessError('Mã thao tác thuộc nhóm khác.')
                saved=repo.binding_command(command)
                if saved:
                    if saved['PhieuId']!=receipt or saved['NguoiThucHienId']!=a['TaiKhoanId'] or bytes(saved['DauNoiDung'])!=digest:raise BusinessError('Mã thao tác khác người/nội dung.')
                    return json.loads(saved['KetQua'])
                version_matches(h['PhienBan'],expected);parts=repo.dependent_parts(receipt)
                p=next((p for p in parts if p['PhanXuLyNguonId']==part_id),None)
                if not p:raise BusinessError('Phần không thuộc đúng phiếu.')
                version_matches(p['PhienBan'],part_version)
                if p['MocKetThuc']:raise BusinessError('Phần đã kết thúc.')
                target=repo.official(target_official)
                if not target or h['BanNhanChinhThucId']!=target_official or target['PhieuId']!=receipt or h['NoiDungNhanHienHanhId']!=target['NoiDungNhanId']:raise BusinessError('Đích phải là bản nhận chính thức hiện hành cùng phiếu.')
                if repo.affected(receipt,p['DongId']):raise BusinessError('Dòng đang có đề nghị chờ cần đối chiếu.')
                content=repo.inspection(target['NoiDungNhanId']);issues=repo.conflicts(h,content)
                line=next((r for r in content['lines'] if r['DongId']==p['DongId']),None)
                if not line or line['DonVi']!=p['DonVi'] or not line['SoHopLe'] or content['SoBoDoiChieu']!='DA_LAM':issues.append('Căn cứ nguồn/đơn vị/sơ bộ chưa hợp lệ.')
                reviews=repo.reviews(part_id);review=reviews[-1] if reviews else None
                latest=Processing.latest(repo.events(part_id))
                start=latest.get('LAM_SACH',{}).get('BatDauThucTe')
                if line and line['MocThucNhan'] and start and start<line['MocThucNhan']:issues.append('Mốc nhận mới sau mốc làm sạch; cần đối chiếu thực tế.')
                allocations=repo.part_allocations(part_id)
                for package in sorted({r['GoiId'] for r in allocations}):repo.package(package,lock=True)
                if allocations:
                    # Không sửa thành phần/căn cứ công đoạn của các gói đã tạo.
                    proxy=dict(p,NoiDungNhanId=target['NoiDungNhanId'],CanCuHienHanhId=None);_,components=repo.source_components(proxy)
                    expected_components={c['type_id']:c['amount'] for c in components}
                    events=Processing.latest(repo.events(part_id))
                    for allocation in allocations:
                        if not review or any(k not in events or review[col]!=events[k]['CongDoanId'] for k,col in zip(STAGES,('LamSachId','KhuKhuanId','LamKhoId'))):issues.append('Công đoạn gói cần đối chiếu lại trước tái gắn.')
                        if {c['LoaiDungCuId']:c['SoLuong'] for c in allocation['components']}!={k:v*allocation['SoLuong'] for k,v in expected_components.items()}:issues.append('Thành phần gói chưa khớp căn cứ mới.')
                if issues:raise BusinessError('\n'.join(dict.fromkeys(issues)))
                identifier=repo.add_binding(h,p,target,review['DoiChieuId'] if review else None,basis,a['TaiKhoanId']);repo.touch(receipt)
                result=dict(receipt_id=receipt,part_id=part_id,binding_id=identifier,message='Đã đối chiếu căn cứ mới; giữ snapshot cũ, không tự xác nhận công đoạn/chất lượng.')
                repo.save_binding_command(command,receipt,part_id,a['TaiKhoanId'],digest,result);return result
        except CommitIndeterminate:raise CommitUnknown(command) from None

    def resolve(self,session,command):
        try:command=str(UUID(str(command)))
        except (ValueError,TypeError):raise BusinessError('Mã thao tác không hợp lệ.') from None
        with self.storage.read() as repo:
            a,g=principal(repo,self.sessions,session);s=repo.binding_command(command)
            if not s:return None
            h=repo.receipt(s['PhieuId']);require_permission(a,g,BIND,h['KhoaId'])
            if s['NguoiThucHienId']!=a['TaiKhoanId']:raise BusinessError('Không đối chiếu lệnh người khác.')
            return json.loads(s['KetQua'])
