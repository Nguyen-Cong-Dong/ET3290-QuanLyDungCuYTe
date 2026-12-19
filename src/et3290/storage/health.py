from et3290.application.health import DatabaseHealth
from et3290.domain.errors import DatabasePolicyError
from et3290.storage.config import DatabaseConfig
from et3290.storage.connection import connect


class SqlHealthReader:
    def __init__(self, config: DatabaseConfig):
        self.config = config

    def check(self) -> DatabaseHealth:
        connection = connect(self.config)
        try:
            row = connection.execute("""
                SELECT DB_NAME(), (SELECT COUNT(*) FROM dbo.SchemaMigration),
                  CONVERT(varchar(10), CONNECTIONPROPERTY('net_transport'))
            """).fetchone()
            # TCP bắt buộc để kiểm TLS theo cấu hình ứng dụng.
            if row[2] != 'TCP':
                raise DatabasePolicyError("Kết nối phải qua TCP với xác minh chứng chỉ.")
            return DatabaseHealth(row[0], row[1], True)
        finally:
            connection.close()
