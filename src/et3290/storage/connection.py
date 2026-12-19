from contextlib import contextmanager
import pyodbc

from et3290.domain.errors import DatabasePolicyError
from et3290.storage.config import DatabaseConfig
from et3290.storage.types import configure_types


def connect(config: DatabaseConfig):
    """Tạo/đóng kết nối trên chính luồng gọi; tuyệt đối không dùng chung connection."""
    connection = pyodbc.connect(config.connection_string(),
                                timeout=config.connection_timeout, autocommit=False)
    connection.timeout = config.query_timeout
    configure_types(connection)
    try:
        row = connection.execute("""
            SELECT IS_SRVROLEMEMBER('sysadmin'), IS_MEMBER('db_owner'),
                   HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CONTROL'),
                   ORIGINAL_LOGIN(), DB_NAME(),
                   HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'ALTER'),
                   HAS_PERMS_BY_NAME(NULL, NULL, 'CONTROL SERVER')
        """).fetchone()
        if row is None or any(row[i] is None or row[i] != 0 for i in (0, 1, 2, 5, 6)):
            raise DatabasePolicyError("Tài khoản SQL có quyền quản trị hoặc chưa xác định được quyền; hãy dùng danh tính chạy ứng dụng riêng.")
        connection.rollback()
        return connection
    except BaseException:
        connection.close()
        raise


@contextmanager
def transaction(config: DatabaseConfig):
    """Chỉ trả thành công sau commit; lỗi commit không được diễn giải là đã rollback."""
    connection = connect(config)
    try:
        connection.execute("SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;")
        try:
            yield connection
        except BaseException:
            try:
                connection.rollback()
            except pyodbc.Error:
                # Giữ lỗi gốc; rollback lỗi không phải bằng chứng đã hoàn tác.
                pass
            raise
        # Đặt ngoài except: commit có thể chưa rõ kết quả; bên điều phối phải đối chiếu.
        connection.commit()
    finally:
        connection.close()
