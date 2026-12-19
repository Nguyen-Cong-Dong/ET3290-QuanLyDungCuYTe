"""Cấp mật khẩu ban đầu cho tài khoản mô phỏng chưa hoạt động, không reset tài khoản đã dùng."""
from getpass import getpass
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from manage_db import admin_connect
from et3290.storage.passwords import Passwords


def main():
    if hasattr(sys.stdout,"reconfigure"):sys.stdout.reconfigure(encoding="utf-8")
    connection=admin_connect("ET3290")
    try:
        if connection.execute("SELECT COUNT(*) FROM dbo.TaiKhoan WHERE ConSuDung=1").fetchval():
            raise RuntimeError("Đã có tài khoản hoạt động; công cụ khởi tạo không đặt lại mật khẩu.")
        targets=connection.execute("SELECT TaiKhoanId,TenDangNhap FROM dbo.TaiKhoan WHERE TenDangNhap IN ('demo.k','demo.n','demo.t','demo.q') AND ConSuDung=0 ORDER BY TenDangNhap").fetchall()
        if len(targets)!=4:
            raise RuntimeError("Không có đủ bốn tài khoản mô phỏng chưa dùng.")
        security=Passwords()
        hashes=[]
        print("Đặt mật khẩu ứng dụng cho bốn tài khoản mô phỏng. Đây không phải mật khẩu Windows ET3290App.")
        for identifier,name in targets:
            password=getpass(f"Mật khẩu ban đầu cho {name}: ")
            if password!=getpass("Nhập lại để xác nhận: "):
                raise RuntimeError("Mật khẩu xác nhận không khớp; chưa lưu tài khoản nào.")
            hashes.append((identifier,security.create(password)))
            password=None
        connection.autocommit=False
        connection.execute("SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;")
        if connection.execute("SELECT COUNT(*) FROM dbo.TaiKhoan WITH (UPDLOCK,HOLDLOCK) WHERE ConSuDung=1").fetchval():
            raise RuntimeError("Tài khoản đã được khởi tạo ở lần khác; không ghi đè.")
        for identifier,digest in hashes:
            if connection.execute("UPDATE dbo.TaiKhoan SET MatKhauHash=?,ConSuDung=1 WHERE TaiKhoanId=? AND ConSuDung=0",digest,identifier).rowcount!=1:
                raise RuntimeError("Tài khoản đã thay đổi; không ghi đè.")
        connection.execute("INSERT dbo.LichSuQuanTri(TaiKhoanId,LoaiThaoTac,DoiTuong,NoiDung) SELECT TaiKhoanId,'KHOI_TAO_DEMO',N'Tài khoản mô phỏng',N'Cấp mật khẩu ban đầu trên máy; không ghi mật khẩu/hash vào lịch sử.' FROM dbo.TaiKhoan WHERE TenDangNhap='demo.q'")
        connection.commit()
        print("Đã khởi tạo demo.k / demo.n / demo.t / demo.q. Không có mật khẩu hoặc hash trong log kết quả.")
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__=="__main__":main()
