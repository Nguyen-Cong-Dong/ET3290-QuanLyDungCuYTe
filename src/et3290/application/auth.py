from et3290.domain.errors import AuthenticationError, ConflictError
from et3290.domain.receipt import text


class Authenticate:
    def __init__(self, storage, passwords, sessions):
        self.storage = storage
        self.passwords = passwords
        self.sessions = sessions

    def login(self, username, password):
        normalized = text(username, "Tên đăng nhập", required=True, limit=100).casefold()
        with self.storage.read() as repo:
            account = repo.account_by_name(normalized)
        # Verify ngoài giao dịch; cùng thông báo tên không tồn tại/sai mật khẩu.
        valid = self.passwords.verify(account["MatKhauHash"] if account else None, password)
        if not account or not valid or not account["ConSuDung"]:
            raise AuthenticationError("Tên đăng nhập hoặc mật khẩu không hợp lệ.")
        new_hash = self.passwords.create(password) if self.passwords.needs_rehash(account["MatKhauHash"]) else None
        with self.storage.write() as repo:
            latest = repo.account(account["TaiKhoanId"], lock=True)
            if not latest or not latest["ConSuDung"] or bytes(latest["PhienBan"]) != bytes(account["PhienBan"]):
                raise ConflictError("Thông tin tài khoản đã thay đổi khi xác thực. Hãy đăng nhập lại.")
            if new_hash and repo.rehash(latest["TaiKhoanId"], latest["PhienBan"], new_hash) != 1:
                raise ConflictError("Thông tin xác thực đã thay đổi; hãy đăng nhập lại.")
        return self.sessions.create(latest["TaiKhoanId"], latest["TenHienThi"])
