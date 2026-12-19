"""Chạy bằng tài khoản Windows thường để kiểm TLS và quyền thật; không ghi dữ liệu nghiệp vụ."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from et3290.application.health import CheckDatabase
from et3290.storage.config import load_config
from et3290.storage.connection import connect
from et3290.storage.health import SqlHealthReader


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "config.local.toml")
    parser.add_argument("--report", type=Path, default=ROOT / "output/handshake/HS-20261104-01/runtime-check.json")
    args = parser.parse_args()
    report = {"passed": False, "business_functions_tested": False,
              "checked_at": datetime.now(timezone.utc).isoformat()}
    try:
        config = load_config(args.config)
        health = CheckDatabase(SqlHealthReader(config)).execute()
        connection = connect(config)
        try:
            permissions = connection.execute("""
              SELECT IS_SRVROLEMEMBER('sysadmin'), IS_MEMBER('db_owner'),
                HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','ALTER'),
                HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','CONTROL'),
                HAS_PERMS_BY_NAME('dbo.PhieuNhan','OBJECT','SELECT'),
                HAS_PERMS_BY_NAME('dbo.PhieuNhan','OBJECT','INSERT'),
                HAS_PERMS_BY_NAME('dbo.PhieuNhan','OBJECT','UPDATE'),
                HAS_PERMS_BY_NAME('dbo.PhieuNhan','OBJECT','DELETE'),
                HAS_PERMS_BY_NAME('dbo.NoiDungNhan','OBJECT','UPDATE'),
                HAS_PERMS_BY_NAME('dbo.SchemaMigration','OBJECT','INSERT')
            """).fetchone()
            expected = (0,0,0,0,1,1,1,0,0,0)
            report.update(database=health.database, migrations=health.migration_count,
                          tls_validated=health.encrypted, permissions_match=tuple(permissions) == expected)
            report["passed"] = report["permissions_match"] and health.encrypted and health.migration_count >= 3
        finally:
            connection.close()
    except Exception as exc:
        # Chỉ lưu loại lỗi/SQLSTATE; không ghi chuỗi kết nối, mật khẩu hoặc traceback.
        report["error_type"] = type(exc).__name__
        if getattr(exc, "args", None) and isinstance(exc.args[0], str) and len(exc.args[0]) == 5:
            report["sqlstate"] = exc.args[0]
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
