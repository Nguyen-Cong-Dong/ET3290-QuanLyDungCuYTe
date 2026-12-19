from contextlib import contextmanager

from et3290.storage.connection import connect
from et3290.domain.errors import CommitIndeterminate


class Repository:
    def __init__(self, connection):
        self.connection = connection

    @staticmethod
    def _dict(cursor, row):
        return dict(zip((c[0] for c in cursor.description), row)) if row is not None else None

    def one(self, sql, *params):
        cursor = self.connection.execute(sql, *params)
        return self._dict(cursor, cursor.fetchone())

    def all(self, sql, *params):
        cursor = self.connection.execute(sql, *params)
        return [self._dict(cursor, row) for row in cursor.fetchall()]

    def execute(self, sql, *params):
        return self.connection.execute(sql, *params).rowcount


class SqlStorage:
    def __init__(self, config, connection_factory=None):
        self.config = config
        self.connection_factory = connection_factory or (lambda: connect(config))

    @staticmethod
    def _close(connection):
        try:
            connection.close()
        except Exception:
            # Không đổi commit đã xác nhận thành lỗi lưu hoặc che lỗi gốc bằng lỗi dọn kết nối.
            pass

    @contextmanager
    def read(self):
        connection = self.connection_factory()
        try:
            from et3290.storage.receipts import ReceiptRepository
            yield ReceiptRepository(connection)
        finally:
            self._close(connection)

    @contextmanager
    def write(self):
        connection = self.connection_factory()
        try:
            connection.execute("SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;")
            try:
                from et3290.storage.receipts import ReceiptRepository
                yield ReceiptRepository(connection)
            except BaseException:
                try:
                    connection.rollback()
                except Exception:
                    pass
                raise
            try:
                connection.commit()
            except Exception as exc:
                raise CommitIndeterminate("Chưa xác nhận kết quả commit.") from exc
        finally:
            self._close(connection)
