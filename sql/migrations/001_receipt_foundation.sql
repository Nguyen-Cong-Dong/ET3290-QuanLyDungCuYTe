-- Nền dữ liệu vòng tiếp nhận. Chạy bằng tools/manage_db.py, một migration một giao dịch.
-- FK/CK không thay kiểm quyền, điều kiện chốt và bảo toàn ảnh chụp trong nghiệp vụ.
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO
CREATE TABLE dbo.Khoa (
KhoaId int IDENTITY PRIMARY KEY,
 MaKhoa nvarchar(40) NOT NULL UNIQUE,
 TenKhoa nvarchar(200) NOT NULL,
 ConSuDung bit NOT NULL DEFAULT 1,
 PhienBan rowversion NOT NULL
);
GO

CREATE TABLE dbo.TaiKhoan (
TaiKhoanId int IDENTITY PRIMARY KEY,
 TenDangNhap nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL UNIQUE,
 TenHienThi nvarchar(200) NOT NULL,
 MatKhauHash varchar(512) NOT NULL,
 KhoaCongTacId int NULL REFERENCES dbo.Khoa(KhoaId),
 ConSuDung bit NOT NULL DEFAULT 1,
 PhienBan rowversion NOT NULL,
 CONSTRAINT CK_TaiKhoan_Hash CHECK (MatKhauHash LIKE '$argon2id$%')
);
GO

CREATE TABLE dbo.ThaoTacVaiTro (
VaiTro varchar(1) NOT NULL CHECK (VaiTro IN ('K','N','T','Q')),
 MaThaoTac varchar(50) NOT NULL,
 LoaiPhamVi varchar(10) NOT NULL CHECK (LoaiPhamVi IN ('KHOA','HETHONG')),
 PRIMARY KEY (VaiTro, MaThaoTac, LoaiPhamVi)
);
GO

CREATE TABLE dbo.PhanCongQuyen (
PhanCongId int IDENTITY PRIMARY KEY,
 TaiKhoanId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 VaiTro varchar(1) NOT NULL,
 MaThaoTac varchar(50) NOT NULL,
 LoaiPhamVi varchar(10) NOT NULL,
 KhoaId int NULL REFERENCES dbo.Khoa(KhoaId),
 MocCap datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 MocThuHoi datetimeoffset(3) NULL,
 NguoiCapId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 NguoiThuHoiId int NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 CanCuPhanCong nvarchar(2000) NOT NULL,
 PhienBan rowversion NOT NULL,
 FOREIGN KEY (VaiTro,MaThaoTac,LoaiPhamVi) REFERENCES dbo.ThaoTacVaiTro(VaiTro,MaThaoTac,LoaiPhamVi),
 CHECK ((LoaiPhamVi='KHOA' AND KhoaId IS NOT NULL) OR (LoaiPhamVi='HETHONG' AND KhoaId IS NULL)),
 CHECK ((MocThuHoi IS NULL AND NguoiThuHoiId IS NULL) OR (MocThuHoi >= MocCap AND NguoiThuHoiId IS NOT NULL))
);
GO

CREATE UNIQUE INDEX UX_PhanCongQuyen_Khoa ON dbo.PhanCongQuyen(TaiKhoanId,VaiTro,MaThaoTac,KhoaId) WHERE MocThuHoi IS NULL AND KhoaId IS NOT NULL;
CREATE UNIQUE INDEX UX_PhanCongQuyen_HeThong ON dbo.PhanCongQuyen(TaiKhoanId,VaiTro,MaThaoTac) WHERE MocThuHoi IS NULL AND KhoaId IS NULL;
GO

CREATE TABLE dbo.LoaiDoiTuongNhan (
LoaiId int IDENTITY PRIMARY KEY,
 MaLoai nvarchar(40) NOT NULL UNIQUE,
 TenLoai nvarchar(200) NOT NULL,
 PhanLoai varchar(12) NOT NULL,
 DonVi varchar(12) NOT NULL,
 ConSuDung bit NOT NULL DEFAULT 1,
 PhienBan rowversion NOT NULL,
 CHECK ((PhanLoai='BO' AND DonVi='BO') OR (PhanLoai='LE' AND DonVi='CHIEC'))
);
GO

CREATE TABLE dbo.PhienBanDinhMuc (
DinhMucId int IDENTITY PRIMARY KEY,
 LoaiBoId int NOT NULL REFERENCES dbo.LoaiDoiTuongNhan(LoaiId),
 SoPhienBan int NOT NULL CHECK (SoPhienBan>0),
 ConHieuLuc bit NOT NULL DEFAULT 0,
 CanCu nvarchar(2000) NOT NULL,
 NguoiLapId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocLap datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE (LoaiBoId,SoPhienBan),
 UNIQUE (DinhMucId,LoaiBoId)
);
GO

CREATE TABLE dbo.ThanhPhanDinhMuc (
DinhMucId int NOT NULL REFERENCES dbo.PhienBanDinhMuc(DinhMucId),
 LoaiDungCuId int NOT NULL REFERENCES dbo.LoaiDoiTuongNhan(LoaiId),
 SoLuong int NOT NULL CHECK (SoLuong>0),
 DonVi varchar(12) NOT NULL CHECK (DonVi='CHIEC'),
 PRIMARY KEY (DinhMucId,LoaiDungCuId)
);
GO

CREATE TABLE dbo.PhieuNhan (
PhieuId int IDENTITY PRIMARY KEY,
 MaPhieu AS (CONVERT(nvarchar(40),N'PN-'+CONVERT(nvarchar(20),PhieuId))) PERSISTED,
 KhoaId int NOT NULL REFERENCES dbo.Khoa(KhoaId),
 TenKhoaLucLap nvarchar(200) NOT NULL,
 NguoiLapId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 TrangThaiPN varchar(12) NOT NULL DEFAULT 'PN-01' CHECK (TrangThaiPN IN ('PN-01','PN-02','PN-03','PN-04','PN-05','PN-06')),
 MocTao datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 MocGui datetimeoffset(3) NULL,
 BanKeKhaiHienHanhId int NULL,
 BanKeKhaiGuiId int NULL,
 NoiDungNhanHienHanhId int NULL,
 BanNhanChinhThucId int NULL,
 PhienBan rowversion NOT NULL,
 UNIQUE (MaPhieu),
 CHECK (TrangThaiPN='PN-01' OR (BanKeKhaiGuiId IS NOT NULL AND MocGui IS NOT NULL)),
 CHECK (TrangThaiPN<>'PN-05' OR BanNhanChinhThucId IS NOT NULL)
);
GO

CREATE TABLE dbo.DongPhieuNhan (
DongId int IDENTITY PRIMARY KEY,
 PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 ThuTu int NOT NULL CHECK (ThuTu>0),
 ConSuDung bit NOT NULL DEFAULT 1,
 UNIQUE (PhieuId,DongId),
 UNIQUE (PhieuId,ThuTu)
);
GO

CREATE TABLE dbo.BanKeKhai (
BanKeKhaiId int IDENTITY PRIMARY KEY,
 PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 SoBan int NOT NULL CHECK (SoBan>0),
 BanTruocId int NULL,
 NguoiLuuId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocLuu datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 SoBoKhaiBao varchar(20) NOT NULL CHECK (SoBoKhaiBao IN ('CHUA_KHAI','DA_LAM','CHUA_LAM','KHONG_RO')),
 NguoiLamSoBo nvarchar(200) NULL,
 MocLamSoBo datetimeoffset(0) NULL,
 GhiChu nvarchar(2000) NULL,
 MocGui datetimeoffset(3) NULL,
 UNIQUE (PhieuId,BanKeKhaiId),
 UNIQUE (PhieuId,SoBan),
 FOREIGN KEY (PhieuId,BanTruocId) REFERENCES dbo.BanKeKhai(PhieuId,BanKeKhaiId),
 CHECK (BanTruocId IS NULL OR BanTruocId<>BanKeKhaiId)
);
GO

CREATE TABLE dbo.DongKeKhai (
BanKeKhaiId int NOT NULL,
 DongId int NOT NULL,
 PhieuId int NOT NULL,
 LoaiId int NULL REFERENCES dbo.LoaiDoiTuongNhan(LoaiId),
 TenLoaiLucKhai nvarchar(200) NULL,
 DonVi varchar(12) NULL CHECK (DonVi IN ('BO','CHIEC')),
 SoLuong int NULL CHECK (SoLuong>=0),
 DinhMucLucGuiId int NULL,
 GhiChu nvarchar(2000) NULL,
 PRIMARY KEY (BanKeKhaiId,DongId),
 FOREIGN KEY (PhieuId,BanKeKhaiId) REFERENCES dbo.BanKeKhai(PhieuId,BanKeKhaiId),
 FOREIGN KEY (PhieuId,DongId) REFERENCES dbo.DongPhieuNhan(PhieuId,DongId),
 FOREIGN KEY (DinhMucLucGuiId,LoaiId) REFERENCES dbo.PhienBanDinhMuc(DinhMucId,LoaiBoId),
 CHECK (DinhMucLucGuiId IS NULL OR (LoaiId IS NOT NULL AND DonVi='BO'))
);
GO

CREATE TABLE dbo.NoiDungNhan (
NoiDungNhanId int IDENTITY PRIMARY KEY,
 PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 SoBan int NOT NULL CHECK (SoBan>0),
 BanTruocId int NULL,
 BanKeKhaiGuiId int NOT NULL,
 NguoiLuuId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocLuu datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 LyDoSua nvarchar(2000) NULL,
 SoBoDoiChieu varchar(20) NOT NULL DEFAULT 'CHUA_DOI_CHIEU' CHECK (SoBoDoiChieu IN ('CHUA_DOI_CHIEU','DA_LAM','CHUA_LAM','KHONG_RO')),
 GhiChu nvarchar(2000) NULL,
 UNIQUE (PhieuId,NoiDungNhanId),
 UNIQUE (PhieuId,SoBan),
 FOREIGN KEY (PhieuId,BanKeKhaiGuiId) REFERENCES dbo.BanKeKhai(PhieuId,BanKeKhaiId),
 FOREIGN KEY (PhieuId,BanTruocId) REFERENCES dbo.NoiDungNhan(PhieuId,NoiDungNhanId),
 CHECK (BanTruocId IS NULL OR (BanTruocId<>NoiDungNhanId AND LEN(LTRIM(RTRIM(LyDoSua)))>0 AND LyDoSua IS NOT NULL))
);
GO

CREATE TABLE dbo.KetQuaKiemNhanDong (
NoiDungNhanId int NOT NULL,
 DongId int NOT NULL,
 PhieuId int NOT NULL,
 TrangThaiDK varchar(12) NOT NULL CHECK (TrangThaiDK IN ('DK-01','DK-02','DK-03','DK-04')),
 SoDem int NULL CHECK (SoDem>=0),
 SoHopLe int NULL CHECK (SoHopLe>=0),
 SoTra int NULL CHECK (SoTra>=0),
 DonVi varchar(12) NULL CHECK (DonVi IN ('BO','CHIEC')),
 TenLoaiLucNhan nvarchar(200) NULL,
 DinhMucApDungId int NULL REFERENCES dbo.PhienBanDinhMuc(DinhMucId),
 CanCuDoiDinhMuc nvarchar(2000) NULL,
 TinhTrang nvarchar(2000) NULL,
 LyDoTra nvarchar(2000) NULL,
 MocThucNhan datetimeoffset(0) NULL,
 NguoiGiaoThucTe nvarchar(200) NULL,
 NguoiNhanThucTe nvarchar(200) NULL,
 PRIMARY KEY (NoiDungNhanId,DongId),
 FOREIGN KEY (PhieuId,NoiDungNhanId) REFERENCES dbo.NoiDungNhan(PhieuId,NoiDungNhanId),
 FOREIGN KEY (PhieuId,DongId) REFERENCES dbo.DongPhieuNhan(PhieuId,DongId),
 CHECK (
   (TrangThaiDK='DK-01' AND SoDem IS NULL AND SoHopLe IS NULL AND SoTra IS NULL)
   OR (TrangThaiDK IN ('DK-02','DK-03','DK-04') AND SoDem IS NOT NULL AND SoHopLe IS NOT NULL AND SoTra IS NOT NULL AND DonVi IS NOT NULL)),
 CHECK (TrangThaiDK<>'DK-02' OR (SoHopLe>0 AND SoTra=0)),
 CHECK (TrangThaiDK<>'DK-03' OR (SoHopLe>0 AND SoTra>0)),
 CHECK (TrangThaiDK<>'DK-04' OR SoHopLe=0),
 CHECK (SoTra IS NULL OR SoTra=0 OR (LyDoTra IS NOT NULL AND LEN(LTRIM(RTRIM(LyDoTra)))>0))
);
GO

CREATE TABLE dbo.ThanhPhanThucKiem (
NoiDungNhanId int NOT NULL,
 DongId int NOT NULL,
 LoaiDungCuId int NOT NULL REFERENCES dbo.LoaiDoiTuongNhan(LoaiId),
 SoLuongThucKiem int NULL CHECK (SoLuongThucKiem>=0),
 DonVi varchar(12) NOT NULL CHECK (DonVi='CHIEC'),
 GhiChu nvarchar(2000) NULL,
 PRIMARY KEY (NoiDungNhanId,DongId,LoaiDungCuId),
 FOREIGN KEY (NoiDungNhanId,DongId) REFERENCES dbo.KetQuaKiemNhanDong(NoiDungNhanId,DongId)
);
GO

CREATE TABLE dbo.NguonNhanHopLe (
NguonId int IDENTITY PRIMARY KEY,
 DongId int NOT NULL UNIQUE REFERENCES dbo.DongPhieuNhan(DongId),
 UNIQUE (NguonId,DongId)
);
GO

CREATE TABLE dbo.CanCuNguon (
NguonId int NOT NULL,
 NoiDungNhanId int NOT NULL,
 DongId int NOT NULL,
 PRIMARY KEY (NguonId,NoiDungNhanId),
 UNIQUE (NoiDungNhanId,DongId),
 FOREIGN KEY (NguonId,DongId) REFERENCES dbo.NguonNhanHopLe(NguonId,DongId),
 FOREIGN KEY (NoiDungNhanId,DongId) REFERENCES dbo.KetQuaKiemNhanDong(NoiDungNhanId,DongId)
);
GO

CREATE TABLE dbo.BanNhanChinhThuc (
BanNhanId int IDENTITY PRIMARY KEY,
 PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 NoiDungNhanId int NOT NULL UNIQUE,
 SoBan int NOT NULL CHECK (SoBan>0),
 BanTruocId int NULL,
 DeNghiId int NULL,
 NguoiXacNhanId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocXacNhan datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE (PhieuId,BanNhanId),
 UNIQUE (PhieuId,SoBan),
 FOREIGN KEY (PhieuId,NoiDungNhanId) REFERENCES dbo.NoiDungNhan(PhieuId,NoiDungNhanId),
 FOREIGN KEY (PhieuId,BanTruocId) REFERENCES dbo.BanNhanChinhThuc(PhieuId,BanNhanId),
 CHECK (BanTruocId IS NULL OR BanTruocId<>BanNhanId)
);
GO

CREATE TABLE dbo.CanCuKyNhan (
CanCuKyId int IDENTITY PRIMARY KEY,
 NoiDungNhanId int NOT NULL REFERENCES dbo.NoiDungNhan(NoiDungNhanId),
 BenKy varchar(12) NOT NULL CHECK (BenKy IN ('GIAO_KHOA','NHAN_KSNK')),
 TenNguoiKy nvarchar(200) NOT NULL CHECK (LEN(LTRIM(RTRIM(TenNguoiKy)))>0),
 ThamChieuGiay nvarchar(2000) NOT NULL CHECK (LEN(LTRIM(RTRIM(ThamChieuGiay)))>0),
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 MocKyThucTe datetimeoffset(0) NULL,
 CanCuTruocId int NULL,
 LyDoSua nvarchar(2000) NULL,
 UNIQUE (CanCuKyId,NoiDungNhanId),
 UNIQUE (CanCuKyId,NoiDungNhanId,BenKy),
 FOREIGN KEY (CanCuTruocId,NoiDungNhanId,BenKy) REFERENCES dbo.CanCuKyNhan(CanCuKyId,NoiDungNhanId,BenKy),
 CHECK (CanCuTruocId IS NULL OR (CanCuTruocId<>CanCuKyId AND LyDoSua IS NOT NULL AND LEN(LTRIM(RTRIM(LyDoSua)))>0))
);
GO

CREATE TABLE dbo.DoiChieuKyNhan (
DoiChieuId int IDENTITY PRIMARY KEY,
 NoiDungNhanId int NOT NULL REFERENCES dbo.NoiDungNhan(NoiDungNhanId),
 TrangThaiCK varchar(12) NOT NULL CHECK (TrangThaiCK IN ('CK-01','CK-02','CK-03')),
 NguoiDoiChieuId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocDoiChieu datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 GhiChu nvarchar(2000) NULL,
 UNIQUE (DoiChieuId,NoiDungNhanId)
);
GO

CREATE TABLE dbo.CanCuDaDoiChieuNhan (
DoiChieuId int NOT NULL,
 CanCuKyId int NOT NULL,
 NoiDungNhanId int NOT NULL,
 PRIMARY KEY (DoiChieuId,CanCuKyId),
 FOREIGN KEY (DoiChieuId,NoiDungNhanId) REFERENCES dbo.DoiChieuKyNhan(DoiChieuId,NoiDungNhanId),
 FOREIGN KEY (CanCuKyId,NoiDungNhanId) REFERENCES dbo.CanCuKyNhan(CanCuKyId,NoiDungNhanId)
);
GO

CREATE TABLE dbo.DeNghiDinhChinhNhan (
DeNghiId int IDENTITY PRIMARY KEY,
 PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 BanGocId int NOT NULL,
 TrangThaiDC varchar(12) NOT NULL CHECK (TrangThaiDC IN ('DC-01','DC-02','DC-03')),
 SoBanDeNghiHienHanh int NULL,
 NguoiLapId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocLap datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 NguoiKetThucId int NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocKetThuc datetimeoffset(3) NULL,
 LyDoKetThuc nvarchar(2000) NULL,
 PhienBan rowversion NOT NULL,
 UNIQUE (PhieuId,DeNghiId),
 FOREIGN KEY (PhieuId,BanGocId) REFERENCES dbo.BanNhanChinhThuc(PhieuId,BanNhanId),
 CHECK ((TrangThaiDC='DC-01' AND MocKetThuc IS NULL AND NguoiKetThucId IS NULL) OR (TrangThaiDC<>'DC-01' AND MocKetThuc IS NOT NULL AND NguoiKetThucId IS NOT NULL AND LyDoKetThuc IS NOT NULL))
);
GO

CREATE UNIQUE INDEX UX_DeNghiNhan_MotBanCho ON dbo.DeNghiDinhChinhNhan(PhieuId) WHERE TrangThaiDC='DC-01';
GO

CREATE TABLE dbo.BanDeNghiDinhChinhNhan (
DeNghiId int NOT NULL,
 SoBanDeNghi int NOT NULL CHECK (SoBanDeNghi>0),
 PhieuId int NOT NULL,
 NoiDungNhanId int NOT NULL,
 NguoiLuuId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocLuu datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 LyDoSua nvarchar(2000) NOT NULL,
 PRIMARY KEY (DeNghiId,SoBanDeNghi),
 UNIQUE (PhieuId,DeNghiId,SoBanDeNghi),
 FOREIGN KEY (PhieuId,DeNghiId) REFERENCES dbo.DeNghiDinhChinhNhan(PhieuId,DeNghiId),
 FOREIGN KEY (PhieuId,NoiDungNhanId) REFERENCES dbo.NoiDungNhan(PhieuId,NoiDungNhanId)
);
GO

CREATE TABLE dbo.DongAnhHuongDinhChinhNhan (
DeNghiId int NOT NULL,
 SoBanDeNghi int NOT NULL,
 DongId int NOT NULL,
 PhieuId int NOT NULL,
 CanCuDoiChieu nvarchar(2000) NOT NULL,
 PRIMARY KEY (DeNghiId,SoBanDeNghi,DongId),
 FOREIGN KEY (PhieuId,DeNghiId,SoBanDeNghi) REFERENCES dbo.BanDeNghiDinhChinhNhan(PhieuId,DeNghiId,SoBanDeNghi),
 FOREIGN KEY (PhieuId,DongId) REFERENCES dbo.DongPhieuNhan(PhieuId,DongId)
);
GO

CREATE TABLE dbo.BienBanSaiLechNhan (
BienBanId int IDENTITY PRIMARY KEY,
 PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 GiaiDoan nvarchar(200) NOT NULL,
 DiaDiem nvarchar(200) NOT NULL,
 MocPhatHien datetimeoffset(0) NULL,
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 DaChuyenDieuDuongTruong bit NOT NULL DEFAULT 0,
 MocChuyenThucTe datetimeoffset(0) NULL,
 BanHienHanhId int NULL,
 UNIQUE (PhieuId,BienBanId),
 CHECK (DaChuyenDieuDuongTruong=0 OR MocChuyenThucTe IS NOT NULL)
);
GO

CREATE TABLE dbo.BanNoiDungBienBan (
BanNoiDungBienBanId int IDENTITY PRIMARY KEY,
 BienBanId int NOT NULL,
 PhieuId int NOT NULL,
 SoBan int NOT NULL CHECK (SoBan>0),
 BanTruocId int NULL,
 NoiDung nvarchar(2000) NOT NULL,
 NguoiLuuId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocLuu datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 LyDoSua nvarchar(2000) NULL,
 UNIQUE (BienBanId,SoBan),
 UNIQUE (BienBanId,BanNoiDungBienBanId),
 UNIQUE (PhieuId,BanNoiDungBienBanId),
 FOREIGN KEY (PhieuId,BienBanId) REFERENCES dbo.BienBanSaiLechNhan(PhieuId,BienBanId),
 FOREIGN KEY (BienBanId,BanTruocId) REFERENCES dbo.BanNoiDungBienBan(BienBanId,BanNoiDungBienBanId),
 CHECK (BanTruocId IS NULL OR (BanTruocId<>BanNoiDungBienBanId AND LyDoSua IS NOT NULL))
);
GO

CREATE TABLE dbo.DongBienBanNhan (
BanNoiDungBienBanId int NOT NULL,
 DongId int NOT NULL,
 PhieuId int NOT NULL,
 NoiDungNhanId int NOT NULL,
 NoiDungSaiLech nvarchar(2000) NOT NULL,
 SoLuong int NULL CHECK (SoLuong>=0),
 DonVi varchar(12) NOT NULL CHECK (DonVi IN ('BO','CHIEC')),
 PRIMARY KEY (BanNoiDungBienBanId,DongId),
 FOREIGN KEY (PhieuId,BanNoiDungBienBanId) REFERENCES dbo.BanNoiDungBienBan(PhieuId,BanNoiDungBienBanId),
 FOREIGN KEY (PhieuId,DongId) REFERENCES dbo.DongPhieuNhan(PhieuId,DongId),
 FOREIGN KEY (PhieuId,NoiDungNhanId) REFERENCES dbo.NoiDungNhan(PhieuId,NoiDungNhanId),
 FOREIGN KEY (NoiDungNhanId,DongId) REFERENCES dbo.KetQuaKiemNhanDong(NoiDungNhanId,DongId)
);
GO

CREATE TABLE dbo.CanCuKyBienBan (
CanCuId int IDENTITY PRIMARY KEY,
 BienBanId int NOT NULL,
 BanNoiDungBienBanId int NOT NULL,
 BenKy nvarchar(200) NOT NULL,
 TenNguoiKy nvarchar(200) NOT NULL,
 LaNguoiChungKien bit NOT NULL DEFAULT 0,
 ThamChieuGiay nvarchar(2000) NOT NULL,
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 MocKyThucTe datetimeoffset(0) NULL,
 FOREIGN KEY (BienBanId,BanNoiDungBienBanId) REFERENCES dbo.BanNoiDungBienBan(BienBanId,BanNoiDungBienBanId)
);
GO

CREATE TABLE dbo.ThamChieuGiaoLai (
ThamChieuId int IDENTITY PRIMARY KEY,
 DongMoiId int NOT NULL REFERENCES dbo.DongPhieuNhan(DongId),
 NoiDungNhanCuId int NOT NULL,
 DongCuId int NOT NULL,
 SoLuong int NULL CHECK (SoLuong>0),
 DonVi varchar(12) NOT NULL CHECK (DonVi IN ('BO','CHIEC')),
 FOREIGN KEY (NoiDungNhanCuId,DongCuId) REFERENCES dbo.KetQuaKiemNhanDong(NoiDungNhanId,DongId),
 CHECK (DongMoiId<>DongCuId)
);
GO

CREATE TABLE dbo.KetQuaLenhNhan (
MaLenh uniqueidentifier PRIMARY KEY,
 PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 LoaiLenh varchar(50) NOT NULL,
 PhienBanDinhDang int NOT NULL CHECK (PhienBanDinhDang>0),
 DauNoiDung binary(32) NOT NULL,
 PhienBanKyVong binary(8) NULL,
 PhienBanDaLuu binary(8) NOT NULL,
 KetQua nvarchar(2000) NOT NULL,
 MocLuu datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET()
);
GO

CREATE TABLE dbo.LichSuThaoTacNhan (
ThaoTacId int IDENTITY PRIMARY KEY,
 PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 TaiKhoanId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 LoaiThaoTac varchar(50) NOT NULL,
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 NoiDungTruocId int NULL,
 NoiDungSauId int NULL,
 BanKeKhaiId int NULL,
 DeNghiId int NULL,
 BanNhanId int NULL,
 BienBanId int NULL,
 LyDo nvarchar(2000) NULL,
 FOREIGN KEY (PhieuId,NoiDungTruocId) REFERENCES dbo.NoiDungNhan(PhieuId,NoiDungNhanId),
 FOREIGN KEY (PhieuId,NoiDungSauId) REFERENCES dbo.NoiDungNhan(PhieuId,NoiDungNhanId),
 FOREIGN KEY (PhieuId,BanKeKhaiId) REFERENCES dbo.BanKeKhai(PhieuId,BanKeKhaiId),
 FOREIGN KEY (PhieuId,DeNghiId) REFERENCES dbo.DeNghiDinhChinhNhan(PhieuId,DeNghiId),
 FOREIGN KEY (PhieuId,BanNhanId) REFERENCES dbo.BanNhanChinhThuc(PhieuId,BanNhanId),
 FOREIGN KEY (PhieuId,BienBanId) REFERENCES dbo.BienBanSaiLechNhan(PhieuId,BienBanId)
);
GO


ALTER TABLE dbo.PhieuNhan ADD
 CONSTRAINT FK_Phieu_BanNhap FOREIGN KEY (PhieuId,BanKeKhaiHienHanhId) REFERENCES dbo.BanKeKhai(PhieuId,BanKeKhaiId),
 CONSTRAINT FK_Phieu_BanGui FOREIGN KEY (PhieuId,BanKeKhaiGuiId) REFERENCES dbo.BanKeKhai(PhieuId,BanKeKhaiId),
 CONSTRAINT FK_Phieu_Nhan FOREIGN KEY (PhieuId,NoiDungNhanHienHanhId) REFERENCES dbo.NoiDungNhan(PhieuId,NoiDungNhanId),
 CONSTRAINT FK_Phieu_ChinhThuc FOREIGN KEY (PhieuId,BanNhanChinhThucId) REFERENCES dbo.BanNhanChinhThuc(PhieuId,BanNhanId);
ALTER TABLE dbo.BanNhanChinhThuc ADD CONSTRAINT FK_ChinhThuc_DeNghi FOREIGN KEY (PhieuId,DeNghiId) REFERENCES dbo.DeNghiDinhChinhNhan(PhieuId,DeNghiId);
ALTER TABLE dbo.DeNghiDinhChinhNhan ADD CONSTRAINT FK_DeNghi_HienHanh FOREIGN KEY (DeNghiId,SoBanDeNghiHienHanh) REFERENCES dbo.BanDeNghiDinhChinhNhan(DeNghiId,SoBanDeNghi);
ALTER TABLE dbo.BienBanSaiLechNhan ADD CONSTRAINT FK_BienBan_HienHanh FOREIGN KEY (BienBanId,BanHienHanhId) REFERENCES dbo.BanNoiDungBienBan(BienBanId,BanNoiDungBienBanId);
CREATE INDEX IX_Phieu_Khoa ON dbo.PhieuNhan(KhoaId,PhieuId);
CREATE INDEX IX_PhanCong_TaiKhoan ON dbo.PhanCongQuyen(TaiKhoanId,MocThuHoi,KhoaId);
CREATE INDEX IX_NoiDung_BanGui ON dbo.NoiDungNhan(PhieuId,BanKeKhaiGuiId);
CREATE INDEX IX_KetQua_Dong ON dbo.KetQuaKiemNhanDong(PhieuId,DongId);
CREATE INDEX IX_LichSu_Phieu ON dbo.LichSuThaoTacNhan(PhieuId,ThaoTacId);
GO
