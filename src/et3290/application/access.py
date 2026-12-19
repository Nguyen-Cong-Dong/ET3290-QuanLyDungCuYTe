from et3290.domain.errors import AuthenticationError, BusinessError, PermissionDenied


def principal(repo, sessions, session, *, writing=False):
    sessions.require(session)
    account = repo.account(session.account_id, lock=writing)
    if not account or not account["ConSuDung"]:
        raise AuthenticationError("Tài khoản đã ngừng sử dụng; hãy kết thúc phiên.")
    grants = repo.grants(session.account_id)
    return account, grants


def has_permission(account, grants, action, department=None):
    for grant in grants:
        if grant["MaThaoTac"] != action:
            continue
        if grant["LoaiPhamVi"] == "HETHONG":
            return department is None
        if grant["KhoaId"] != department:
            continue
        if grant["VaiTro"] == "K" and account["KhoaCongTacId"] != department:
            continue
        return True
    return False


def require_permission(account, grants, action, department=None):
    if not has_permission(account, grants, action, department):
        raise PermissionDenied(action)


def readable_departments(account, grants):
    return sorted({g["KhoaId"] for g in grants if g["MaThaoTac"] == "XEM_PHIEU"
                   and g["LoaiPhamVi"] == "KHOA"
                   and (g["VaiTro"] != "K" or g["KhoaId"] == account["KhoaCongTacId"])})
