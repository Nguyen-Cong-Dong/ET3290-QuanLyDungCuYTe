-- Nhóm C: máy/mẻ/lần và snapshot kết quả, chưa có kết luận T.
DECLARE @old sysname;
SELECT @old=name FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID('dbo.DinhDanhLenhXuLy');
DECLARE @statement nvarchar(1000)=N'ALTER TABLE dbo.DinhDanhLenhXuLy DROP CONSTRAINT '+QUOTENAME(@old);
EXEC sp_executesql @statement;
ALTER TABLE dbo.DinhDanhLenhXuLy ADD CONSTRAINT CK_DinhDanhLenh_Nhom
 CHECK(Nhom IN ('CONG_DOAN','DONG_GOI','ME_XU_LY'));
CREATE TABLE dbo.May (
 MayId int IDENTITY PRIMARY KEY, MaMay nvarchar(80) NOT NULL UNIQUE,
 BanHienHanhId int NULL, PhienBan rowversion
);
CREATE TABLE dbo.BanTrangThaiMay (
 BanMayId int IDENTITY PRIMARY KEY, MayId int NOT NULL REFERENCES dbo.May(MayId),
 SoBan int NOT NULL CHECK(SoBan>0), BanTruocId int NULL,
 TenMay nvarchar(200) NOT NULL, ThongTin nvarchar(2000) NULL,
 TrangThaiMY varchar(10) NOT NULL CHECK(TrangThaiMY IN ('MY-01','MY-02')),
 CanCu nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(CanCu)))>0),
 NguoiChiuTrachNhiem nvarchar(200) NOT NULL CHECK(LEN(LTRIM(RTRIM(NguoiChiuTrachNhiem)))>0),
 MocThucTe datetimeoffset(0) NULL,
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE(BanMayId,MayId), UNIQUE(MayId,SoBan),
 FOREIGN KEY(BanTruocId,MayId) REFERENCES dbo.BanTrangThaiMay(BanMayId,MayId),
 CHECK((SoBan=1 AND BanTruocId IS NULL) OR (SoBan>1 AND BanTruocId IS NOT NULL AND BanTruocId<BanMayId))
);
ALTER TABLE dbo.May ADD FOREIGN KEY(BanHienHanhId,MayId) REFERENCES dbo.BanTrangThaiMay(BanMayId,MayId);
CREATE TABLE dbo.ChuTrinh (
 ChuTrinhId int IDENTITY PRIMARY KEY,
 MaChuTrinh AS ('ME-'+CONVERT(varchar(20),ChuTrinhId)) PERSISTED UNIQUE,
 MayId int NOT NULL REFERENCES dbo.May(MayId), BanMayLucLapId int NOT NULL,
 NoiDungHienHanhId int NULL, NoiDungDaGuiId int NULL,
 NguoiLapId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocLap datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(), PhienBan rowversion,
 FOREIGN KEY(BanMayLucLapId,MayId) REFERENCES dbo.BanTrangThaiMay(BanMayId,MayId)
);
CREATE TABLE dbo.LanXuLy (
 LanXuLyId int IDENTITY PRIMARY KEY,
 GoiId int NOT NULL UNIQUE REFERENCES dbo.Goi(GoiId),
 SoLan int NOT NULL DEFAULT 1 CHECK(SoLan=1),
 ChuTrinhId int NOT NULL REFERENCES dbo.ChuTrinh(ChuTrinhId),
 TrangThaiLX varchar(10) NOT NULL DEFAULT 'LX-01' CHECK(TrangThaiLX IN ('LX-01','LX-02')),
 PhienBan rowversion,
 UNIQUE(LanXuLyId,ChuTrinhId)
);
CREATE TABLE dbo.NoiDungChuTrinh (
 NoiDungChuTrinhId int IDENTITY PRIMARY KEY, ChuTrinhId int NOT NULL REFERENCES dbo.ChuTrinh(ChuTrinhId),
 SoBan int NOT NULL CHECK(SoBan>0), BanTruocId int NULL,
 BanMayLucGhiId int NOT NULL REFERENCES dbo.BanTrangThaiMay(BanMayId),
 CanDoiChieuMay bit NOT NULL,
 NguoiVanHanh nvarchar(200) NULL, BatDauThucTe datetimeoffset(0) NULL, KetThucThucTe datetimeoffset(0) NULL,
 NhietDo decimal(18,3) NULL, DonViNhietDo nvarchar(30) NULL,
 ThoiGian decimal(18,3) NULL, DonViThoiGian nvarchar(30) NULL,
 BieuDo varchar(10) NOT NULL CHECK(BieuDo IN ('CHUA_RO','CO','KHONG')),
 CanCu nvarchar(2000) NULL, BatThuong nvarchar(2000) NULL, LyDoSua nvarchar(2000) NULL,
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE(NoiDungChuTrinhId,ChuTrinhId), UNIQUE(ChuTrinhId,SoBan),
 FOREIGN KEY(BanTruocId,ChuTrinhId) REFERENCES dbo.NoiDungChuTrinh(NoiDungChuTrinhId,ChuTrinhId),
 CHECK((SoBan=1 AND BanTruocId IS NULL) OR
  (SoBan>1 AND BanTruocId IS NOT NULL AND BanTruocId<NoiDungChuTrinhId AND LyDoSua IS NOT NULL AND LEN(LTRIM(RTRIM(LyDoSua)))>0))
);
ALTER TABLE dbo.ChuTrinh ADD FOREIGN KEY(NoiDungHienHanhId,ChuTrinhId) REFERENCES dbo.NoiDungChuTrinh(NoiDungChuTrinhId,ChuTrinhId);
ALTER TABLE dbo.ChuTrinh ADD FOREIGN KEY(NoiDungDaGuiId,ChuTrinhId) REFERENCES dbo.NoiDungChuTrinh(NoiDungChuTrinhId,ChuTrinhId);
CREATE TABLE dbo.KetQuaGiamSat (
 KetQuaId int IDENTITY PRIMARY KEY, NoiDungChuTrinhId int NOT NULL, ChuTrinhId int NOT NULL,
 LanXuLyId int NULL, Loai varchar(15) NOT NULL CHECK(Loai IN ('CO_HOC','HOA_HOC','SINH_HOC')),
 TrangThaiSH varchar(10) NULL, CanCu nvarchar(2000) NULL, KetQua nvarchar(2000) NULL,
 FOREIGN KEY(NoiDungChuTrinhId,ChuTrinhId) REFERENCES dbo.NoiDungChuTrinh(NoiDungChuTrinhId,ChuTrinhId),
 FOREIGN KEY(LanXuLyId,ChuTrinhId) REFERENCES dbo.LanXuLy(LanXuLyId,ChuTrinhId),
 UNIQUE(NoiDungChuTrinhId,Loai,LanXuLyId),
 CHECK((Loai='SINH_HOC' AND TrangThaiSH IS NOT NULL AND TrangThaiSH IN ('SH-01','SH-02','SH-03','SH-04')) OR (Loai<>'SINH_HOC' AND TrangThaiSH IS NULL)),
 CHECK(TrangThaiSH<>'SH-02' OR (CanCu IS NOT NULL AND LEN(LTRIM(RTRIM(CanCu)))>0 AND KetQua IS NULL)),
 CHECK(TrangThaiSH<>'SH-04' OR (CanCu IS NOT NULL AND LEN(LTRIM(RTRIM(CanCu)))>0 AND KetQua IS NOT NULL AND LEN(LTRIM(RTRIM(KetQua)))>0)),
 CHECK(TrangThaiSH NOT IN ('SH-01','SH-03') OR KetQua IS NULL)
);
CREATE TABLE dbo.KetQuaLenhMeXuLy (
 MaLenh uniqueidentifier PRIMARY KEY REFERENCES dbo.DinhDanhLenhXuLy(MaLenh),
 MayId int NULL REFERENCES dbo.May(MayId), ChuTrinhId int NULL REFERENCES dbo.ChuTrinh(ChuTrinhId),
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 LoaiLenh varchar(30) NOT NULL CHECK(LoaiLenh IN ('GHI_MAY','LAP_ME','GHI_KET_QUA','GUI_DANH_GIA')),
 DauNoiDung binary(32) NOT NULL, KetQua nvarchar(2000) NOT NULL,
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 CHECK((MayId IS NOT NULL AND ChuTrinhId IS NULL AND LoaiLenh='GHI_MAY') OR (MayId IS NULL AND ChuTrinhId IS NOT NULL AND LoaiLenh<>'GHI_MAY'))
);
INSERT dbo.ThaoTacVaiTro VALUES ('N','QUAN_LY_MAY','HETHONG'),('N','GHI_CHU_TRINH','KHOA');
GRANT SELECT,INSERT,UPDATE ON OBJECT::dbo.May TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.BanTrangThaiMay TO et3290_runtime;
GRANT SELECT,INSERT,UPDATE ON OBJECT::dbo.ChuTrinh TO et3290_runtime;
GRANT SELECT,INSERT,UPDATE ON OBJECT::dbo.LanXuLy TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.NoiDungChuTrinh TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaGiamSat TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaLenhMeXuLy TO et3290_runtime;
