class ConfigurationError(ValueError):
    """Cấu hình không hợp lệ; không chứa dữ liệu bí mật trong thông báo."""


class DatabasePolicyError(RuntimeError):
    """Danh tính kết nối không đáp ứng chính sách chạy ứng dụng."""


class BusinessError(ValueError):
    """Từ chối có thể giải thích cho người dùng, không ghi dở dang."""


class AuthenticationError(BusinessError):
    pass


class ConflictError(BusinessError):
    pass


class PermissionDenied(BusinessError):
    def __init__(self,action):
        self.action=action
        super().__init__("Bạn không có quyền thực hiện thao tác trong phạm vi này.")


class CommitUnknown(RuntimeError):
    def __init__(self, command_id: str):
        self.command_id = command_id
        super().__init__("Chưa xác định kết quả lưu. Hãy đối chiếu; không tự gửi lại thao tác.")


class CommitIndeterminate(RuntimeError):
    """Adapter không xác nhận được commit, không hàm ý rollback đã hoàn tất."""
