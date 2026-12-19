from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from argon2.profiles import RFC_9106_LOW_MEMORY

from et3290.domain.errors import AuthenticationError


class Passwords:
    def __init__(self):
        self.hasher = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)
        self._dummy = self.hasher.hash("ET3290-dummy-not-an-account")

    def verify(self, digest, password):
        try:
            return self.hasher.verify(digest or self._dummy, password)
        except VerifyMismatchError:
            return False
        except (InvalidHashError, VerificationError):
            raise AuthenticationError("Không xác thực được tài khoản do dữ liệu xác thực lỗi.") from None

    def create(self, password):
        if not isinstance(password, str) or not password:
            raise AuthenticationError("Cần nhập mật khẩu ban đầu; không tự cắt hoặc chuẩn hóa mật khẩu.")
        digest = self.hasher.hash(password)
        if len(digest) > 512:
            raise AuthenticationError("Chuỗi băm vượt giới hạn lưu trữ.")
        return digest

    def needs_rehash(self, digest):
        return self.hasher.check_needs_rehash(digest)
