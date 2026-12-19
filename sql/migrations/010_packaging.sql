-- Nhóm B: gói và thành phần thực tế, chưa xác nhận chất lượng.
CREATE TABLE dbo.DinhDanhLenhXuLy (
 MaLenh uniqueidentifier PRIMARY KEY,
 Nhom varchar(20) NOT NULL CHECK (Nhom IN ('CONG_DOAN','DONG_GOI'))
);
INSERT dbo.DinhDanhLenhXuLy SELECT MaLenh,'CONG_DOAN' FROM dbo.KetQuaLenhCongDoan;
ALTER TABLE dbo.KetQuaLenhCongDoan ADD CONSTRAINT FK_LenhCongDoan_DinhDanh
 FOREIGN KEY (MaLenh) REFERENCES dbo.DinhDanhLenhXuLy(MaLenh);
CREATE TABLE dbo.Goi (
 GoiId int IDENTITY PRIMARY KEY,
 MaGoi AS ('GO-'+CONVERT(varchar(20),GoiId)) PERSISTED UNIQUE,
 PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 TrangThaiGO varchar(10) NOT NULL DEFAULT 'GO-01' CHECK (TrangThaiGO IN ('GO-01')),
 NguoiDongGoi nvarchar(200) NOT NULL CHECK (LEN(LTRIM(RTRIM(NguoiDongGoi)))>0),
 MocDongGoi datetimeoffset(0) NOT NULL,
 BaoGoi nvarchar(2000) NOT NULL CHECK (LEN(LTRIM(RTRIM(BaoGoi)))>0),
 CanCu nvarchar(2000) NOT NULL CHECK (LEN(LTRIM(RTRIM(CanCu)))>0),
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 PhienBan rowversion,
 UNIQUE(GoiId,PhieuId)
);
ALTER TABLE dbo.PhanXuLyNguon ADD CONSTRAINT UQ_PhanXuLy_DonVi UNIQUE(PhanXuLyNguonId,DonVi);
ALTER TABLE dbo.DoiChieuCongDoanNguon ADD CONSTRAINT UQ_DoiChieu_Phan UNIQUE(DoiChieuId,PhanXuLyNguonId);
CREATE TABLE dbo.PhanBoNguon (
 PhanBoId int IDENTITY PRIMARY KEY,
 GoiId int NOT NULL,
 PhieuId int NOT NULL,
 PhanXuLyNguonId int NOT NULL,
 NguonId int NOT NULL,
 NoiDungNhanId int NOT NULL,
 DongId int NOT NULL,
 DoiChieuId int NOT NULL,
 SoLuong int NOT NULL CHECK (SoLuong>0),
 DonVi varchar(10) NOT NULL CHECK (DonVi IN ('BO','CHIEC')),
 DinhMucId int NULL REFERENCES dbo.PhienBanDinhMuc(DinhMucId),
 TenLoaiLucDong nvarchar(300) NOT NULL,
 UNIQUE(GoiId,PhanXuLyNguonId),
 FOREIGN KEY (GoiId,PhieuId) REFERENCES dbo.Goi(GoiId,PhieuId),
 FOREIGN KEY (PhanXuLyNguonId,PhieuId) REFERENCES dbo.PhanXuLyNguon(PhanXuLyNguonId,PhieuId),
 FOREIGN KEY (PhanXuLyNguonId,NguonId,NoiDungNhanId,DongId)
  REFERENCES dbo.PhanXuLyNguon(PhanXuLyNguonId,NguonId,NoiDungNhanId,DongId),
 FOREIGN KEY (PhanXuLyNguonId,DonVi) REFERENCES dbo.PhanXuLyNguon(PhanXuLyNguonId,DonVi),
 FOREIGN KEY (DoiChieuId,PhanXuLyNguonId) REFERENCES dbo.DoiChieuCongDoanNguon(DoiChieuId,PhanXuLyNguonId),
 CHECK ((DonVi='BO' AND DinhMucId IS NOT NULL) OR (DonVi='CHIEC' AND DinhMucId IS NULL))
);
CREATE INDEX IX_PhanBo_Phan ON dbo.PhanBoNguon(PhanXuLyNguonId) INCLUDE(SoLuong);
CREATE TABLE dbo.ThanhPhanGoi (
 PhanBoId int NOT NULL REFERENCES dbo.PhanBoNguon(PhanBoId),
 LoaiDungCuId int NOT NULL REFERENCES dbo.LoaiDoiTuongNhan(LoaiId),
 SoLuong bigint NOT NULL CHECK (SoLuong>0),
 TenLoaiLucDong nvarchar(300) NOT NULL,
 DonVi varchar(10) NOT NULL CHECK (DonVi='CHIEC'),
 PRIMARY KEY(PhanBoId,LoaiDungCuId)
);
CREATE TABLE dbo.KetQuaLenhDongGoi (
 MaLenh uniqueidentifier PRIMARY KEY REFERENCES dbo.DinhDanhLenhXuLy(MaLenh),
 GoiId int NOT NULL,
 PhieuId int NOT NULL,
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 DauNoiDung binary(32) NOT NULL,
 KetQua nvarchar(2000) NOT NULL,
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 FOREIGN KEY (GoiId,PhieuId) REFERENCES dbo.Goi(GoiId,PhieuId)
);
INSERT dbo.ThaoTacVaiTro VALUES ('N','DONG_GOI','KHOA');
GRANT SELECT,INSERT ON OBJECT::dbo.DinhDanhLenhXuLy TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.Goi TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.PhanBoNguon TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.ThanhPhanGoi TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaLenhDongGoi TO et3290_runtime;
