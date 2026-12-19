"""Tạo danh mục mô phỏng; không tạo tài khoản có thể đăng nhập."""
import argparse
import secrets
import sys
from pathlib import Path

from argon2 import PasswordHasher
from argon2.profiles import RFC_9106_LOW_MEMORY

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manage_db import admin_connect


def seed(database: str):
    if database not in ("ET3290", "ET3290_Integration"):
        raise ValueError("CSDL không thuộc phạm vi dữ liệu mô phỏng")
    connection = admin_connect(database)
    connection.autocommit = False
    hasher = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)
    try:
        connection.execute("SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;")
        for table in ("Khoa", "TaiKhoan", "LoaiDoiTuongNhan", "PhieuNhan"):
            if connection.execute(f"SELECT COUNT(*) FROM dbo.{table}").fetchval():
                raise RuntimeError("Seed chỉ chạy trên CSDL mới chưa có dữ liệu; không trộn hoặc xóa dữ liệu sẵn có.")
        khoa = []
        for code, name in (("DEMO-A", "Khoa mô phỏng A"), ("DEMO-B", "Khoa mô phỏng B")):
            khoa.append(connection.execute("INSERT dbo.Khoa(MaKhoa,TenKhoa) OUTPUT inserted.KhoaId VALUES (?,?)", code, name).fetchval())
        accounts = {}
        for role in "KNTQ":
            # Bí mật ngẫu nhiên bị bỏ ngay; tài khoản ngừng sử dụng, chưa mở đợt đăng nhập.
            digest = hasher.hash(secrets.token_urlsafe(32))
            accounts[role] = connection.execute("""
              INSERT dbo.TaiKhoan(TenDangNhap,TenHienThi,MatKhauHash,KhoaCongTacId,ConSuDung)
              OUTPUT inserted.TaiKhoanId VALUES (?,?,?,?,0)
            """, f"demo.{role.lower()}", f"Tài khoản mô phỏng {role}", digest, khoa[0] if role == "K" else None).fetchval()
        for role, account in accounts.items():
            for action, scope in connection.execute("SELECT MaThaoTac,LoaiPhamVi FROM dbo.ThaoTacVaiTro WHERE VaiTro=?", role).fetchall():
                connection.execute("""
                  INSERT dbo.PhanCongQuyen(TaiKhoanId,VaiTro,MaThaoTac,LoaiPhamVi,KhoaId,NguoiCapId,CanCuPhanCong)
                  VALUES (?,?,?,?,?,?,?)
                """, account, role, action, scope, khoa[0] if scope == "KHOA" else None,
                    accounts["Q"], "Dữ liệu mô phỏng kỹ thuật; không phải phân công bệnh viện.")
        types = []
        for code, name, kind, unit in (("DEMO-KEO", "Kéo mô phỏng", "LE", "CHIEC"),
                                       ("DEMO-KEP", "Kẹp mô phỏng", "LE", "CHIEC"),
                                       ("DEMO-BO", "Bộ mô phỏng kỹ thuật", "BO", "BO")):
            types.append(connection.execute("""
              INSERT dbo.LoaiDoiTuongNhan(MaLoai,TenLoai,PhanLoai,DonVi)
              OUTPUT inserted.LoaiId VALUES (?,?,?,?)
            """, code, name, kind, unit).fetchval())
        definition = connection.execute("""
          INSERT dbo.PhienBanDinhMuc(LoaiBoId,SoPhienBan,ConHieuLuc,CanCu,NguoiLapId)
          OUTPUT inserted.DinhMucId VALUES (?,1,1,?,?)
        """, types[2], "Bộ mô phỏng gồm 1 kéo và 1 kẹp; không phải định mức chuyên môn.", accounts["N"]).fetchval()
        for item in types[:2]:
            connection.execute("INSERT dbo.ThanhPhanDinhMuc(DinhMucId,LoaiDungCuId,SoLuong,DonVi,TenLoaiLucLap) SELECT ?,LoaiId,1,'CHIEC',TenLoai FROM dbo.LoaiDoiTuongNhan WHERE LoaiId=?", definition, item)
        connection.commit()
        print("Đã tạo 2 khoa, 3 loại, 1 định mức mô phỏng và 4 tài khoản ngừng sử dụng; không có phiếu hoặc mật khẩu đăng nhập được cấp.")
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", choices=["ET3290", "ET3290_Integration"], default="ET3290")
    seed(parser.parse_args().database)
