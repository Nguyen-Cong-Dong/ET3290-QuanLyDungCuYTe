from dataclasses import asdict
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from uuid import UUID

from et3290.application.access import has_permission,principal, readable_departments, require_permission
from et3290.domain.errors import BusinessError, CommitIndeterminate, CommitUnknown, ConflictError
from et3290.domain.receipt import DraftLine, InspectionLine, SetInspection, content_fingerprint, instant, quantity, text, validate_inspection


def version_matches(actual, expected):
    if expected is None or bytes(actual) != bytes(expected):
        raise ConflictError("Dữ liệu đã thay đổi. Hãy đối chiếu bản mới; bản đang nhập được giữ lại.")


def local_iso(value):
    if not value:
        return None
    if isinstance(value,str):
        value=datetime.fromisoformat(value.replace("Z","+00:00"))
    return value.astimezone(timezone(timedelta(hours=7))).isoformat(timespec="seconds")


class Receiving:
    def __init__(self, storage, sessions):
        self.storage, self.sessions = storage, sessions

    def list(self, session, code="", state="", start=None, end=None):
        with self.storage.read() as repo:
            account, grants = principal(repo,self.sessions,session)
            return repo.list_receipts(readable_departments(account,grants),text(code,"Mã phiếu",limit=40),state,instant(start),instant(end))

    def _read_header(self, repo, session, receipt_id, action="XEM_PHIEU", *, writing=False):
        account, grants = principal(repo,self.sessions,session,writing=writing)
        header=repo.receipt(receipt_id,lock=writing)
        if not header:
            raise BusinessError("Không tìm thấy phiếu trong phạm vi truy cập.")
        require_permission(account,grants,action,header["KhoaId"])
        if action in ("LAP_SUA_NHAP","GUI_KIEM_NHAN") and header["NguoiLapId"] != account["TaiKhoanId"]:
            raise BusinessError("Chỉ người lập được sửa hoặc gửi bản nháp này.")
        return account,grants,header

    def get(self, session, receipt_id):
        with self.storage.read() as repo:
            account,grants,header=self._read_header(repo,session,receipt_id)
            declaration=repo.declaration(header["BanKeKhaiGuiId"] or header["BanKeKhaiHienHanhId"]) if header["BanKeKhaiGuiId"] or header["BanKeKhaiHienHanhId"] else None
            content=repo.inspection(header["NoiDungNhanHienHanhId"]) if header["NoiDungNhanHienHanhId"] else None
            official=repo.official(header["BanNhanChinhThucId"]) if header["BanNhanChinhThucId"] else None
            official_content=repo.inspection(official["NoiDungNhanId"]) if official else None
            return {"header":header,"declaration":declaration,"content":content,"official":official_content,
                    "signatures":repo.signatures(header["NoiDungNhanHienHanhId"]) if content else [],
                    "reports":repo.reports(receipt_id),"history":repo.history(receipt_id) if has_permission(account,grants,"XEM_LICH_SU_NHAN",header["KhoaId"]) else [],"pending":repo.pending(receipt_id),
                    "grants":grants,"account_id":account["TaiKhoanId"]}

    def snapshot(self,session,receipt_id,content_id):
        with self.storage.read() as repo:
            self._read_header(repo,session,receipt_id,"XEM_LICH_SU_NHAN")
            result=repo.inspection(content_id)
            if not result or result["PhieuId"]!=receipt_id:
                raise BusinessError("Bản nội dung không thuộc phiếu được phép xem.")
            return result

    def _command(self, session, command_id, action, receipt_id, expected, payload, execute):
        try:
            command_id=str(UUID(str(command_id)))
        except (TypeError,ValueError):
            raise BusinessError("Mã thao tác không hợp lệ.") from None
        digest=content_fingerprint({"format":1,"action":action,"receipt":receipt_id,"expected":expected,"payload":payload})
        try:
            with self.storage.write() as repo:
                account,grants=principal(repo,self.sessions,session,writing=True)
                if repo.command_group(command_id) not in (None,'TIEP_NHAN'):
                    raise BusinessError('Mã thao tác thuộc nhóm chức năng khác.')
                saved=repo.command(command_id)
                if saved:
                    self._read_header(repo,session,saved["PhieuId"],action,writing=True)
                    if saved["NguoiThucHienId"]!=account["TaiKhoanId"] or saved["LoaiLenh"]!=action or bytes(saved["DauNoiDung"])!=digest:
                        raise BusinessError("Mã thao tác đã dùng cho nội dung hoặc người thực hiện khác.")
                    return json.loads(saved["KetQua"])
                header=None
                if receipt_id is not None:
                    account,grants,header=self._read_header(repo,session,receipt_id,action,writing=True)
                    version_matches(header["PhienBan"],expected)
                result=execute(repo,account,grants,header)
                repo.save_command(command_id,result["receipt_id"],account["TaiKhoanId"],action,digest,expected,result)
            return result
        except CommitIndeterminate:
            raise CommitUnknown(command_id) from None

    def resolve(self, session, command_id):
        try:command_id=str(UUID(str(command_id)))
        except ValueError:raise BusinessError("Mã thao tác không hợp lệ.") from None
        with self.storage.read() as repo:
            account,_=principal(repo,self.sessions,session)
            saved=repo.command(command_id)
            if not saved:
                return None  # Không khẳng định rollback hoặc cho phép tự gửi lại.
            if saved["NguoiThucHienId"]!=account["TaiKhoanId"]:
                raise BusinessError("Không được đối chiếu thao tác của người khác.")
            self._read_header(repo,session,saved["PhieuId"])
            return json.loads(saved["KetQua"])

    def save_draft(self, session, command_id, receipt_id, expected, lines, preliminary="CHUA_KHAI", note="",preliminary_person="",preliminary_at=None):
        lines=[DraftLine(**asdict(line)) for line in lines]
        note=text(note,"Ghi chú")
        preliminary_person=text(preliminary_person,"Người thực hiện sơ bộ",limit=200)
        preliminary_at=instant(preliminary_at)
        if preliminary not in ("CHUA_KHAI","DA_LAM","CHUA_LAM","KHONG_RO"):
            raise BusinessError("Khai báo sơ bộ không hợp lệ.")
        def execute(repo,account,grants,header):
            if header is None:
                department=account["KhoaCongTacId"]
                require_permission(account,grants,"LAP_SUA_NHAP",department)
                department_row=next((d for d in repo.departments() if d["KhoaId"]==department and d["ConSuDung"]),None)
                if department_row is None:raise BusinessError("Khoa công tác đã ngừng sử dụng.")
                header=repo.receipt(repo.create_receipt(department,department_row["TenKhoa"],account["TaiKhoanId"]),lock=True)
            if header["TrangThaiPN"]!="PN-01":
                raise BusinessError("Bản kê khai đã gửi chỉ được xem; không sửa trực tiếp.")
            old=repo.declaration(header["BanKeKhaiHienHanhId"]) if header["BanKeKhaiHienHanhId"] else None
            old_ids={d["DongId"] for d in old["lines"]} if old else set()
            seen=set()
            types={t["LoaiId"]:t for t in repo.types()}
            for line in lines:
                if line.line_id is not None:
                    if line.line_id not in old_ids or line.line_id in seen:
                        raise BusinessError("Định danh dòng không thuộc bản nháp hiện tại hoặc bị lặp.")
                    seen.add(line.line_id)
                quantity(line.amount,"Số lượng",optional=True)
                line.note=text(line.note,"Ghi chú dòng")
                if line.type_id is not None and (line.type_id not in types or not types[line.type_id]["ConSuDung"]):
                    raise BusinessError("Loại dụng cụ đã ngừng sử dụng hoặc không tồn tại.")
            canonical=lambda items:[(i.line_id,i.type_id,i.amount,i.note) for i in items]
            previous=[DraftLine(d["LoaiId"],d["SoLuong"],d["DongId"],d["GhiChu"] or "") for d in old["lines"]] if old else []
            if old and canonical(lines)==canonical(previous) and old["SoBoKhaiBao"]==preliminary and (old["GhiChu"] or "")==note and (old["NguoiLamSoBo"] or "")==preliminary_person and local_iso(old["MocLamSoBo"])==local_iso(preliminary_at):
                return {"receipt_id":header["PhieuId"],"message":"Nội dung không đổi; không tạo bản mới."}
            identifier=repo.save_declaration(header,lines,account["TaiKhoanId"],preliminary,note,preliminary_person=preliminary_person or None,preliminary_at=preliminary_at)
            repo.audit(header["PhieuId"],account["TaiKhoanId"],"LUU_NHAP","",declaration=identifier)
            return {"receipt_id":header["PhieuId"],"message":"Đã lưu nháp. Chưa gửi kiểm nhận."}
        return self._command(session,command_id,"LAP_SUA_NHAP",receipt_id,expected,{"lines":lines,"preliminary":preliminary,"note":note,"preliminary_person":preliminary_person,"preliminary_at":preliminary_at},execute)

    def send(self, session, command_id, receipt_id, expected):
        def execute(repo,account,grants,header):
            if header["TrangThaiPN"]!="PN-01":raise BusinessError("Phiếu không còn là bản nháp.")
            old=repo.declaration(header["BanKeKhaiHienHanhId"])
            if not old or not old["lines"]:raise BusinessError("Cần lưu ít nhất một dòng đủ thông tin trước khi gửi.")
            types={t["LoaiId"]:t for t in repo.types()}
            lines=[]
            for row in old["lines"]:
                item=types.get(row["LoaiId"])
                if not item or not item["ConSuDung"]:raise BusinessError("Dòng gửi phải thuộc danh mục đang dùng.")
                quantity(row["SoLuong"],"Lượng gửi",positive=True)
                if item["PhanLoai"]=="BO":
                    definition=repo.current_definition(item["LoaiId"])
                    if not definition or not definition["components"]:raise BusinessError("Bộ chưa có định mức hiệu lực đủ thành phần.")
                lines.append(DraftLine(row["LoaiId"],row["SoLuong"],row["DongId"],row["GhiChu"] or ""))
            identifier=repo.save_declaration(header,lines,account["TaiKhoanId"],old["SoBoKhaiBao"],old["GhiChu"] or "",sending=True,preliminary_person=old["NguoiLamSoBo"],preliminary_at=local_iso(old["MocLamSoBo"]))
            repo.audit(receipt_id,account["TaiKhoanId"],"GUI_KIEM_NHAN","",declaration=identifier)
            return {"receipt_id":receipt_id,"message":"Đã gửi kiểm nhận. Chưa xác lập số nhận hoặc chữ ký."}
        return self._command(session,command_id,"GUI_KIEM_NHAN",receipt_id,expected,{},execute)

    @staticmethod
    def inspection_lines(content):
        if not content:return []
        return [InspectionLine(r["DongId"],r["SoDem"],r["SoHopLe"],r["SoTra"],r["LyDoTra"] or "",r["TinhTrang"] or "",
                local_iso(r["ReceivedAt"]),r["NguoiGiaoThucTe"] or "",r["NguoiNhanThucTe"] or "",
                [SetInspection(b["SoThuTuBo"],{c["LoaiDungCuId"]:c["SoLuong"] for c in b["components"]},bool(b["SaiQuyCach"]),b["GhiChu"] or "") for b in r["sets"]],
                r["DinhMucApDungId"],r["CanCuDoiDinhMuc"] or "") for r in content["lines"]]

    def save_inspection(self, session, command_id, receipt_id, expected, lines, reason="", preliminary="CHUA_DOI_CHIEU", note=""):
        lines=deepcopy(lines)
        reason,note=text(reason,"Lý do sửa"),text(note,"Ghi chú")
        if preliminary not in ("CHUA_DOI_CHIEU","DA_LAM","CHUA_LAM","KHONG_RO"):
            raise BusinessError("Tình trạng đối chiếu sơ bộ không hợp lệ.")
        def execute(repo,account,grants,header):
            if header["TrangThaiPN"] not in ("PN-02","PN-03","PN-04"):
                raise BusinessError("Phiếu chưa gửi hoặc đã kết thúc. Sửa bản đã chốt phải dùng đề nghị đính chính ở vòng sau.")
            declaration=repo.declaration(header["BanKeKhaiGuiId"])
            declared={d["DongId"]:d for d in declaration["lines"]}
            if len(lines)!=len(declared) or {l.line_id for l in lines}!=set(declared):
                raise BusinessError("Phải giữ đầy đủ các dòng của bản gửi; không thêm, bỏ hoặc trộn dòng phiếu khác.")
            states=[]
            for line in lines:
                original=declared[line.line_id]
                if original["DonVi"]=="BO":
                    if line.definition_id is None:line.definition_id=original["DinhMucLucGuiId"]
                    definition=repo.definition(line.definition_id)
                    if not definition or definition["LoaiBoId"]!=original["LoaiId"]:
                        raise BusinessError("Định mức áp dụng không thuộc loại bộ của dòng này.")
                    if line.definition_id!=original["DinhMucLucGuiId"]:
                        text(line.definition_reason,"Căn cứ đổi định mức",required=True)
                    components={c["LoaiDungCuId"]:c["SoLuong"] for c in definition["components"]}
                else:
                    if line.definition_id is not None:raise BusinessError("Dòng lẻ không gắn định mức bộ.")
                    components={}
                line.received_at=instant(line.received_at)
                states.append(validate_inspection(line,original["DonVi"],components))
            old=repo.inspection(header["NoiDungNhanHienHanhId"]) if header["NoiDungNhanHienHanhId"] else None
            previous=self.inspection_lines(old)
            def canonical(items):
                values=[]
                for item in items:
                    row=asdict(item)
                    if row["received_at"]:
                        row["received_at"]=datetime.fromisoformat(instant(row["received_at"])).astimezone(timezone.utc).isoformat()
                    row["sets"]=sorted(row["sets"],key=lambda x:x["number"])
                    values.append(row)
                return content_fingerprint(sorted(values,key=lambda x:x["line_id"]))
            if old and canonical(lines)==canonical(previous) and preliminary==old["SoBoDoiChieu"] and note==(old["GhiChu"] or ""):
                return {"receipt_id":receipt_id,"message":"Nội dung không đổi; không tạo bản mới."}
            if old:text(reason,"Lý do sửa kết quả",required=True)
            identifier=repo.save_inspection(header,lines,states,account["TaiKhoanId"],reason,preliminary,note)
            repo.audit(receipt_id,account["TaiKhoanId"],"GHI_KIEM_NHAN",reason,before=header["NoiDungNhanHienHanhId"],after=identifier)
            return {"receipt_id":receipt_id,"message":"Đã lưu kết quả. Chưa chốt; chữ ký cũ vẫn thuộc đúng bản cũ."}
        return self._command(session,command_id,"GHI_KIEM_NHAN",receipt_id,expected,{"lines":lines,"reason":reason,"preliminary":preliminary,"note":note},execute)

    def sign(self, session, command_id, receipt_id, expected, content_id, side, name, paper, signed_at=None, actually_signed=False,previous_signature_id=None,reason=""):
        name,paper=text(name,"Người ký thực tế",required=True,limit=200),text(paper,"Tham chiếu giấy",required=True)
        signed_at=instant(signed_at)
        reason=text(reason,"Lý do sửa căn cứ",required=previous_signature_id is not None)
        if side not in ("GIAO_KHOA","NHAN_KSNK") or actually_signed is not True:
            raise BusinessError("Chỉ ghi căn cứ khi đã đối chiếu việc ký giấy thực tế của bên tương ứng.")
        def execute(repo,account,grants,header):
            if header["TrangThaiPN"] not in ("PN-03","PN-04","PN-06") or header["NoiDungNhanHienHanhId"]!=content_id:
                raise ConflictError("Nội dung ký không còn là bản đang xét; không dùng chữ ký bản cũ cho bản mới.")
            if previous_signature_id is not None and not any(s["CanCuKyId"]==previous_signature_id and s["BenKy"]==side for s in repo.signatures(content_id)):
                raise ConflictError("Căn cứ được sửa không còn hiện hành hoặc khác bên ký/nội dung.")
            repo.add_signature(content_id,side,name,paper,signed_at,account["TaiKhoanId"],previous_signature_id,reason or None)
            signatures=repo.signatures(content_id)
            complete={s["BenKy"] for s in signatures}=={"GIAO_KHOA","NHAN_KSNK"}
            repo.review_signatures(content_id,account["TaiKhoanId"],[s["CanCuKyId"] for s in signatures],complete)
            repo.touch(receipt_id)
            repo.audit(receipt_id,account["TaiKhoanId"],"GHI_CAN_CU_KY",reason or "Đã ghi nhận căn cứ giấy thực tế.",after=content_id)
            return {"receipt_id":receipt_id,"message":"Đã ghi căn cứ ký giấy cho đúng bản nội dung. Chưa tự chốt."}
        return self._command(session,command_id,"GHI_CAN_CU_KY",receipt_id,expected,{"content":content_id,"side":side,"name":name,"paper":paper,"signed_at":signed_at,"previous":previous_signature_id,"reason":reason},execute)

    def finalize(self, session, command_id, receipt_id, expected, content_id):
        def execute(repo,account,grants,header):
            if header["TrangThaiPN"]!="PN-04" or header["NoiDungNhanHienHanhId"]!=content_id:
                raise BusinessError("Cần kiểm nhận đầy đủ và đối chiếu đúng bản hiện hành trước chốt.")
            content=repo.inspection(content_id)
            if not content["lines"] or any(r["TrangThaiDK"]=="DK-01" for r in content["lines"]) or not any(r["SoHopLe"] for r in content["lines"]):
                raise BusinessError("Chưa kiểm đủ dòng hoặc không có phần hợp lệ. Trả toàn bộ là thao tác riêng.")
            signatures=repo.signatures(content_id)
            if {s["BenKy"] for s in signatures}!={"GIAO_KHOA","NHAN_KSNK"}:
                raise BusinessError("Chưa đủ căn cứ ký giấy hai bên đúng bản nội dung đang chốt.")
            if repo.pending(receipt_id):raise BusinessError("Còn đề nghị đang chờ cần đối chiếu; chưa chốt.")
            repo.review_signatures(content_id,account["TaiKhoanId"],[s["CanCuKyId"] for s in signatures],True)
            official=repo.finalize(header,account["TaiKhoanId"])
            repo.audit(receipt_id,account["TaiKhoanId"],"CHOT_NHAN","Đủ căn cứ ký đúng nội dung.",after=content_id,official=official)
            return {"receipt_id":receipt_id,"message":"Đã chốt nhận và xác lập số nhận chính thức."}
        return self._command(session,command_id,"CHOT_NHAN",receipt_id,expected,{"content":content_id},execute)

    def finish_return(self, session, command_id, receipt_id, expected):
        def execute(repo,account,grants,header):
            if header["TrangThaiPN"] not in ("PN-03","PN-04") or not header["NoiDungNhanHienHanhId"]:
                raise BusinessError("Phiếu chưa ở giai đoạn kết thúc kiểm nhận.")
            content=repo.inspection(header["NoiDungNhanHienHanhId"])
            if not content["lines"] or any(r["TrangThaiDK"]!="DK-04" or r["SoHopLe"]!=0 for r in content["lines"]):
                raise BusinessError("Chỉ kết thúc trả toàn bộ khi đã kiểm mọi dòng và không có phần hợp lệ.")
            # Vòng I1 chưa có công đoạn/đóng gói; không xóa định danh nguồn cũ hoặc căn cứ lịch sử.
            repo.finish_return(receipt_id)
            repo.audit(receipt_id,account["TaiKhoanId"],"TRA_TOAN_BO","Giữ nguyên tình trạng giấy và lịch sử.",after=content["NoiDungNhanId"])
            return {"receipt_id":receipt_id,"message":"Đã kết thúc kiểm nhận — trả toàn bộ. Không tạo nguồn mới."}
        return self._command(session,command_id,"KET_THUC_TRA_TOAN_BO",receipt_id,expected,{},execute)

    def report(self,session,command_id,receipt_id,expected,data):
        data=dict(data)
        for key,label in (("place","Địa điểm"),("description","Nội dung sai lệch")):
            data[key]=text(data.get(key,""),label,required=True)
        if data.get("nature") not in ("THIEU_THUC_TE","SAI_QUY_CACH"):
            raise BusinessError("Biên bản dành cho thiếu thực tế/sai quy cách; không tự tạo biên bản vì nhập nhầm.")
        data["stage"]="Tiếp nhận"
        data["description"]=text(data["nature"]+": "+data["description"],"Nội dung biên bản",required=True)
        data["detected_at"]=instant(data.get("detected_at"))
        data["transferred_at"]=instant(data.get("transferred_at"))
        data["signatures"]=data.get("signatures",[])
        for s in data["signatures"]:
            for k in ("side","name","paper"):s[k]=text(s.get(k,""),"Căn cứ ký biên bản",required=True,limit=200 if k!="paper" else 2000)
            s["witness"]=bool(s.get("witness",False))
        def execute(repo,account,grants,header):
            content=repo.inspection(header["NoiDungNhanHienHanhId"]) if header["NoiDungNhanHienHanhId"] else None
            if not content or not data.get("line_ids") or not set(data["line_ids"])<={r["DongId"] for r in content["lines"]}:
                raise BusinessError("Cần chọn dòng kết quả kiểm nhận làm căn cứ biên bản.")
            identifier=repo.save_report(header,account["TaiKhoanId"],data)
            repo.touch(receipt_id)
            repo.audit(receipt_id,account["TaiKhoanId"],"GHI_BIEN_BAN",f"Biên bản {identifier}; {data['nature']}",after=content["NoiDungNhanId"])
            return {"receipt_id":receipt_id,"message":"Đã ghi hồ sơ biên bản; tình trạng ký/chuyển giữ đúng dữ liệu đã nhập."}
        return self._command(session,command_id,"GHI_BIEN_BAN_NHAN",receipt_id,expected,data,execute)
