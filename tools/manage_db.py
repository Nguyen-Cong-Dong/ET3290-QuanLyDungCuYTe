"""Công cụ quản trị cục bộ; ứng dụng không gọi công cụ này."""
import argparse
import hashlib
from pathlib import Path
import re
import sys

import pyodbc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from et3290.storage.types import configure_types


def quote_identifier(value: str) -> str:
    if not value or len(value) > 128 or any(c in value for c in "\r\n\x00"):
        raise ValueError("Định danh SQL không hợp lệ")
    return "[" + value.replace("]", "]]") + "]"


def batches(text: str):
    # Chỉ hỗ trợ GO trên một dòng; không chạy sqlcmd substitution hoặc GO n.
    return [part.strip() for part in re.split(r"(?im)^\s*GO\s*$", text) if part.strip()]


def admin_connect(database="master"):
    # Bootstrap chỉ trên SQL cục bộ. Bypass chứng chỉ được giới hạn ở công cụ
    # quản trị này để cấu hình ban đầu; runtime luôn TrustServerCertificate=no.
    connection = pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};SERVER=localhost;"
        "DATABASE={" + database.replace("}", "}}") + "};Trusted_Connection=yes;"
        "Encrypt=yes;TrustServerCertificate=yes;APP=ET3290-Setup;",
        timeout=5, autocommit=True,
    )
    connection.timeout = 30
    configure_types(connection)
    return connection


def create_database(name: str):
    if name not in ("ET3290", "ET3290_Integration"):
        raise ValueError("Chỉ tạo ET3290 hoặc ET3290_Integration")
    connection = admin_connect()
    try:
        if connection.execute("SELECT DB_ID(?)", name).fetchval() is not None:
            raise RuntimeError("CSDL đã có; không ghi đè. Dùng migrate nếu đúng CSDL của đồ án.")
        connection.execute(f"CREATE DATABASE {quote_identifier(name)}")
    finally:
        connection.close()


def migrate(name: str):
    connection = admin_connect(name)
    connection.autocommit = False
    try:
        connection.execute("SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;")
        # Khóa phiên cho toàn bộ lần cập nhật; không cho hai trình migrate tranh nhau.
        result = connection.execute("""
          DECLARE @r int;
          EXEC @r=sys.sp_getapplock @Resource=N'ET3290:migrate',
            @LockMode='Exclusive', @LockOwner='Session', @LockTimeout=10000;
          SELECT @r;
        """).fetchval()
        if result < 0:
            raise RuntimeError("Không lấy được khóa migration")
        connection.execute("""
          IF OBJECT_ID(N'dbo.SchemaMigration',N'U') IS NULL
          CREATE TABLE dbo.SchemaMigration (
            Ten nvarchar(200) PRIMARY KEY,
            Sha256 char(64) NOT NULL,
            MocApDung datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET()
          );
        """)
        connection.commit()
        for path in sorted((ROOT / "sql/migrations").glob("*.sql")):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            previous = connection.execute("SELECT Sha256 FROM dbo.SchemaMigration WHERE Ten=?", path.name).fetchval()
            if previous is not None:
                connection.rollback()
                if previous != digest:
                    raise RuntimeError(f"Migration đã áp dụng bị sửa: {path.name}; cần tạo migration mới.")
                print(f"Giữ nguyên {path.name}")
                continue
            try:
                for batch in batches(path.read_text(encoding="utf-8-sig")):
                    connection.execute(batch)
                connection.execute("INSERT dbo.SchemaMigration(Ten,Sha256) VALUES (?,?)", path.name, digest)
                connection.commit()
                print(f"Đã áp dụng {path.name}")
            except BaseException:
                connection.rollback()
                raise
    finally:
        connection.close()


def grant_runtime(name: str, windows_login: str):
    identifier = quote_identifier(windows_login)
    connection = admin_connect()
    try:
        existing = connection.execute("SELECT type FROM sys.server_principals WHERE name=?", windows_login).fetchval()
        if existing is None:
            connection.execute(f"CREATE LOGIN {identifier} FROM WINDOWS")
        elif existing != "U":
            raise RuntimeError("Danh tính phải là tài khoản Windows riêng")
    finally:
        connection.close()
    connection = admin_connect(name)
    try:
        if connection.execute("SELECT USER_ID(?)", windows_login).fetchval() is None:
            connection.execute(f"CREATE USER {identifier} FOR LOGIN {identifier}")
        connection.execute(f"ALTER ROLE et3290_runtime ADD MEMBER {identifier}")
        print("Đã gán vai CSDL et3290_runtime; cần chạy kiểm thực tế bằng tài khoản Windows đó.")
    finally:
        connection.close()


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["create", "migrate", "grant-runtime"])
    parser.add_argument("--database", choices=["ET3290", "ET3290_Integration"], default="ET3290")
    parser.add_argument("--windows-login")
    args = parser.parse_args()
    if args.command == "create":
        create_database(args.database)
    elif args.command == "migrate":
        migrate(args.database)
    elif not args.windows_login:
        parser.error("grant-runtime cần --windows-login")
    else:
        grant_runtime(args.database, args.windows_login)


if __name__ == "__main__":
    main()
