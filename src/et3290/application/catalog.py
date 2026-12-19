import json
from et3290.application.access import has_permission, principal, require_permission
from et3290.domain.errors import BusinessError, ConflictError
from et3290.domain.receipt import quantity, text


class Catalog:
    def __init__(self, storage, sessions, passwords):
        self.storage, self.sessions, self.passwords = storage, sessions, passwords

    def metadata(self, session):
        with self.storage.read() as repo:
            account, grants = principal(repo, self.sessions, session)
            can_types = any(g["VaiTro"] in ("K", "N", "T") for g in grants)
            return {"account": {k:v for k,v in account.items() if k != "MatKhauHash"},
                    "grants": grants, "departments": repo.departments(),
                    "types": repo.types() if can_types else [],
                    "definitions": [repo.definition(d["DinhMucId"]) for d in repo.definitions()] if can_types else [],
                    "accounts": repo.accounts() if has_permission(account,grants,"QUAN_LY_TAI_KHOAN") else [],
                    "grant_options": repo.grant_options() if has_permission(account,grants,"GAN_QUYEN") else []}

    def account_grants(self, session, target):
        with self.storage.read() as repo:
            account, grants = principal(repo, self.sessions, session)
            require_permission(account, grants, "GAN_QUYEN")
            return repo.grants(target)

    def save_account(self, session, *, identifier=None, version=None, username="", display="", password=None, department=None, active=True):
        display = text(display, "Tên hiển thị", required=True, limit=200)
        username = text(username, "Tên đăng nhập", required=identifier is None, limit=100).casefold()
        # Không băm mật khẩu trong giao dịch dài; chưa có đổi/quên mật khẩu.
        digest = self.passwords.create(password) if identifier is None else None
        with self.storage.write() as repo:
            account, grants = principal(repo, self.sessions, session, writing=True)
            require_permission(account, grants, "QUAN_LY_TAI_KHOAN")
            if department is not None and not any(d["KhoaId"] == department and d["ConSuDung"] for d in repo.departments()):
                raise BusinessError("Khoa công tác không còn sử dụng.")
            if identifier is None:
                if repo.account_by_name(username):
                    raise BusinessError("Tên đăng nhập đã được sử dụng sau chuẩn hóa.")
                identifier = repo.create_account(username, display, digest, department, active)
            else:
                before=repo.account(identifier,lock=True)
                if repo.update_account(identifier,version,display,department,active) != 1:
                    raise ConflictError("Tài khoản đã thay đổi; hãy tải lại.")
            previous={k:before[k] for k in ("TenHienThi","KhoaCongTacId","ConSuDung")} if digest is None and before else None
            repo.audit_admin(account["TaiKhoanId"], "LUU_TAI_KHOAN", identifier,json.dumps({"trước":previous,"sau":{"tên":display,"khoa":department,"còn sử dụng":bool(active)}},ensure_ascii=False))
        return identifier

    def assign(self, session, target, role, action, scope, department, basis):
        basis = text(basis, "Căn cứ phân công", required=True)
        with self.storage.write() as repo:
            account, grants = principal(repo, self.sessions, session, writing=True)
            require_permission(account,grants,"GAN_QUYEN")
            if target == account["TaiKhoanId"] and role in ("K","N","T"):
                raise BusinessError("Không tự cấp quyền chuyên môn cho tài khoản đang thao tác.")
            if not repo.account(target, lock=True):
                raise BusinessError("Tài khoản được phân công không tồn tại.")
            if not any((g["VaiTro"],g["MaThaoTac"],g["LoaiPhamVi"]) == (role,action,scope) for g in repo.grant_options()):
                raise BusinessError("Thao tác/vai trò/phạm vi không thuộc danh mục được phép.")
            if scope == "KHOA":
                if not any(d["KhoaId"] == department and d["ConSuDung"] for d in repo.departments()):
                    raise BusinessError("Cần chọn khoa đang sử dụng.")
                if role == "K" and repo.account(target)["KhoaCongTacId"] != department:
                    raise BusinessError("Quyền K phải khớp khoa công tác của tài khoản.")
            elif department is not None:
                raise BusinessError("Phạm vi hệ thống không được mang khoa.")
            if any((g["VaiTro"],g["MaThaoTac"],g["LoaiPhamVi"],g["KhoaId"]) == (role,action,scope,department) for g in repo.grants(target)):
                raise BusinessError("Cấp quyền này đang còn hiệu lực.")
            repo.assign_grant(target,role,action,scope,department,account["TaiKhoanId"],basis)
            repo.audit_admin(account["TaiKhoanId"], "CAP_QUYEN", target, f"{role}/{action}/{scope}/{department}; {basis}")

    def revoke(self, session, target, grant_id, basis):
        basis = text(basis,"Lý do thu hồi",required=True)
        with self.storage.write() as repo:
            account, grants = principal(repo,self.sessions,session,writing=True)
            require_permission(account,grants,"GAN_QUYEN")
            repo.account(target,lock=True)
            if not any(g["PhanCongId"] == grant_id for g in repo.grants(target)):
                raise ConflictError("Cấp quyền đã thay đổi; hãy tải lại.")
            repo.revoke_grant(grant_id,account["TaiKhoanId"])
            repo.audit_admin(account["TaiKhoanId"],"THU_HOI_QUYEN",target,basis)

    def save_department(self, session, identifier, version, code, name, active):
        code, name = text(code,"Mã khoa",required=True,limit=40), text(name,"Tên khoa",required=True,limit=200)
        with self.storage.write() as repo:
            account, grants = principal(repo,self.sessions,session,writing=True)
            require_permission(account,grants,"QUAN_LY_KHOA")
            result = repo.save_department(identifier,version,code,name,active)
            if identifier is not None and result != 1:
                raise ConflictError("Khoa đã thay đổi; hãy tải lại.")
            repo.audit_admin(account["TaiKhoanId"],"LUU_KHOA",identifier or result,f"{code}: {name}; còn dùng={active}")

    def save_type(self, session, identifier, version, code, name, kind, active):
        code,name = text(code,"Mã loại",required=True,limit=40),text(name,"Tên loại",required=True,limit=200)
        if kind not in ("BO","LE"):
            raise BusinessError("Phân loại phải là bộ hoặc dụng cụ lẻ.")
        with self.storage.write() as repo:
            account,grants = principal(repo,self.sessions,session,writing=True)
            require_permission(account,grants,"QUAN_LY_DUNG_CU_DINH_MUC")
            result=repo.save_type(identifier,version,code,name,kind,"BO" if kind=="BO" else "CHIEC",active)
            if identifier is not None and result != 1:
                raise ConflictError("Loại đã thay đổi hoặc phân loại không khớp; hãy tải lại, tạo loại mới nếu đổi nghĩa.")
            repo.audit_admin(account["TaiKhoanId"],"LUU_LOAI",identifier or result,f"{code}: {name}; loại={kind}; còn dùng={active}")

    def save_definition(self, session, type_id, components, basis):
        basis=text(basis,"Căn cứ định mức",required=True)
        if not components:
            raise BusinessError("Bộ phải có ít nhất một thành phần.")
        for count in components.values():quantity(count,"Định mức",positive=True)
        with self.storage.write() as repo:
            account,grants=principal(repo,self.sessions,session,writing=True)
            require_permission(account,grants,"QUAN_LY_DUNG_CU_DINH_MUC")
            types={t["LoaiId"]:t for t in repo.types()}
            if type_id not in types or types[type_id]["PhanLoai"]!="BO" or not types[type_id]["ConSuDung"]:
                raise BusinessError("Cần chọn loại bộ đang sử dụng.")
            if any(i not in types or types[i]["PhanLoai"]!="LE" or not types[i]["ConSuDung"] for i in components):
                raise BusinessError("Thành phần phải là dụng cụ lẻ đang sử dụng.")
            result=repo.save_definition(type_id,components,account["TaiKhoanId"],basis)
            repo.audit_admin(account["TaiKhoanId"],"THEM_DINH_MUC",result,basis)
            return result

    def definition(self, session, identifier):
        with self.storage.read() as repo:
            _,grants=principal(repo,self.sessions,session)
            if not any(g["VaiTro"] in ("K","N","T") for g in grants):
                raise BusinessError("Bạn không có quyền đọc định mức chuyên môn.")
            return repo.definition(identifier)

    def history(self,session):
        with self.storage.read() as repo:
            account,grants=principal(repo,self.sessions,session)
            actions=[]
            if has_permission(account,grants,"QUAN_LY_TAI_KHOAN"):actions.extend(["LUU_TAI_KHOAN","CAP_QUYEN","THU_HOI_QUYEN","KHOI_TAO_DEMO"])
            if has_permission(account,grants,"QUAN_LY_KHOA"):actions.append("LUU_KHOA")
            if has_permission(account,grants,"QUAN_LY_DUNG_CU_DINH_MUC"):actions.extend(["LUU_LOAI","THEM_DINH_MUC"])
            return repo.admin_history(actions)
