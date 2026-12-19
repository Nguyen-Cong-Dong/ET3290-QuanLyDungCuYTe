-- Nền nhóm A tuần 10: phần nguồn và sự kiện công đoạn; chưa xác nhận chất lượng.
CREATE TABLE dbo.PhanXuLyNguon (
 PhanXuLyNguonId int IDENTITY PRIMARY KEY,
 NguonId int NOT NULL,
 NoiDungNhanId int NOT NULL,
 DongId int NOT NULL,
 PhieuId int NOT NULL,
 SoPhan int NOT NULL CHECK (SoPhan>0),
 SoLuong int NOT NULL CHECK (SoLuong>0),
 DonVi varchar(10) NOT NULL CHECK (DonVi IN ('BO','CHIEC')),
 NguoiLapId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocLap datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 MocKetThuc datetimeoffset(0) NULL,
 LyDoKetThuc nvarchar(2000) NULL,
 PhienBan rowversion,
 UNIQUE (NguonId,SoPhan),
 UNIQUE (PhanXuLyNguonId,PhieuId),
 UNIQUE (PhanXuLyNguonId,NguonId,NoiDungNhanId,DongId),
 FOREIGN KEY (NguonId,NoiDungNhanId) REFERENCES dbo.CanCuNguon(NguonId,NoiDungNhanId),
 FOREIGN KEY (NguonId,DongId) REFERENCES dbo.NguonNhanHopLe(NguonId,DongId),
 FOREIGN KEY (NoiDungNhanId,DongId) REFERENCES dbo.KetQuaKiemNhanDong(NoiDungNhanId,DongId),
 FOREIGN KEY (PhieuId,NoiDungNhanId) REFERENCES dbo.NoiDungNhan(PhieuId,NoiDungNhanId),
 CHECK ((MocKetThuc IS NULL AND LyDoKetThuc IS NULL) OR
        (MocKetThuc IS NOT NULL AND LEN(LTRIM(RTRIM(LyDoKetThuc)))>0 AND LyDoKetThuc IS NOT NULL))
);
CREATE INDEX IX_PhanXuLyNguon_Nguon ON dbo.PhanXuLyNguon(NguonId,MocKetThuc) INCLUDE(SoLuong,DonVi);

CREATE TABLE dbo.GhiCongDoanNguon (
 CongDoanId int IDENTITY PRIMARY KEY,
 PhanXuLyNguonId int NOT NULL REFERENCES dbo.PhanXuLyNguon(PhanXuLyNguonId),
 LoaiCongDoan varchar(20) NOT NULL CHECK (LoaiCongDoan IN ('LAM_SACH','KHU_KHUAN','LAM_KHO')),
 SoBan int NOT NULL CHECK (SoBan>0),
 BanTruocId int NULL,
 NguoiThucHien nvarchar(200) NULL,
 BatDauThucTe datetimeoffset(0) NULL,
 KetThucThucTe datetimeoffset(0) NULL,
 KetQua nvarchar(2000) NOT NULL CHECK (LEN(LTRIM(RTRIM(KetQua)))>0),
 CanCu nvarchar(2000) NULL,
 DiemThieu nvarchar(2000) NULL,
 LyDoSua nvarchar(2000) NULL,
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE (PhanXuLyNguonId,LoaiCongDoan,SoBan),
 UNIQUE (CongDoanId,PhanXuLyNguonId,LoaiCongDoan),
 FOREIGN KEY (BanTruocId,PhanXuLyNguonId,LoaiCongDoan)
   REFERENCES dbo.GhiCongDoanNguon(CongDoanId,PhanXuLyNguonId,LoaiCongDoan),
 CHECK ((SoBan=1 AND BanTruocId IS NULL) OR
        (SoBan>1 AND BanTruocId IS NOT NULL AND LyDoSua IS NOT NULL AND LEN(LTRIM(RTRIM(LyDoSua)))>0)),
 CHECK (BanTruocId IS NULL OR BanTruocId<CongDoanId)
);
-- Mốc thực tế đảo hoặc thiếu phải được giữ như bất thường, không tự sửa/cho bước tiếp.
-- Tổng phần lượng, đúng đơn vị nguồn, quyền và điều kiện bước tiếp kiểm trong dịch vụ có khóa.
GRANT SELECT,INSERT,UPDATE ON OBJECT::dbo.PhanXuLyNguon TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.GhiCongDoanNguon TO et3290_runtime;
