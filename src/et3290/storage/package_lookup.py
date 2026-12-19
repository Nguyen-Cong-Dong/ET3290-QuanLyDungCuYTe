from contextlib import contextmanager

from et3290.storage.keeping import KeepingRepository


class PackageLookupRepository(KeepingRepository):
    def visible_package(self, code, departments):
        if not departments:
            return None
        marks = ",".join("?" for _ in departments)
        return self.one(f"""
            SELECT g.GoiId,g.MaGoi,g.PhieuId,g.TrangThaiGO,g.MocDongGoi,g.LuuGiuHienHanhId,
                   p.MaPhieu,p.KhoaId,p.TenKhoaLucLap
            FROM dbo.Goi g JOIN dbo.PhieuNhan p ON p.PhieuId=g.PhieuId
            WHERE g.MaGoi=? AND p.KhoaId IN ({marks})
        """, code, *departments)

    def runs(self, package):
        return self.all("""
            SELECT l.SoLan,c.MaChuTrinh,l.TrangThaiLX,d.KetLuan,d.MocXacNhan,
                   t.TenHienThi AS NguoiXacNhan,
                   CASE WHEN d.DanhGiaId=q.DanhGiaId THEN 1 ELSE 0 END AS HieuLuc
            FROM dbo.LanXuLy l JOIN dbo.ChuTrinh c ON c.ChuTrinhId=l.ChuTrinhId
            LEFT JOIN dbo.CanCuChatLuongHienHanh q ON q.LanXuLyId=l.LanXuLyId
            LEFT JOIN dbo.DanhGiaChatLuong d ON d.LanXuLyId=l.LanXuLyId
            LEFT JOIN dbo.TaiKhoan t ON t.TaiKhoanId=d.NguoiXacNhanId
            WHERE l.GoiId=? ORDER BY l.SoLan,d.DanhGiaId
        """, package)

    def deliveries(self, package):
        return self.all("""
            SELECT l.SoLan,b.MaDot,g.MocThucTe AS MocGiaoGoc,
                   COALESCE(c.MocThucTe,g.MocThucTe) AS MocGiao,n.MocThucTe AS MocNhanLai,
                   COALESCE(c.NguoiGiao,g.NguoiGiao) AS NguoiGiao,
                   COALESCE(c.NguoiNhan,g.NguoiNhan) AS NguoiNhan,
                   n.NguoiGiao AS NguoiTra,n.NguoiNhan AS NguoiNhanLai
            FROM dbo.LuotGiaoGoi g JOIN dbo.DotBanGiao b ON b.DotId=g.DotId
            JOIN dbo.LanXuLy l ON l.LanXuLyId=g.LanXuLyId AND l.GoiId=g.GoiId
            OUTER APPLY (SELECT TOP (1) d.MocThucTe,d.NguoiGiao,d.NguoiNhan FROM dbo.DoiChieuLuotGiao d
                         WHERE d.LuotGiaoId=g.LuotGiaoId ORDER BY d.DoiChieuId DESC) c
            LEFT JOIN dbo.NhanLaiGoi r ON r.LuotGiaoId=g.LuotGiaoId
            LEFT JOIN dbo.BanThongTinNhanLai n ON n.NhanLaiId=r.NhanLaiId AND n.SoBan=r.SoBan
            WHERE g.GoiId=? ORDER BY g.LuotGiaoId
        """, package)


class PackageLookupStorage:
    def __init__(self, storage):
        self.storage = storage

    @contextmanager
    def read(self):
        with self.storage.read() as repo:
            yield PackageLookupRepository(repo.connection)
