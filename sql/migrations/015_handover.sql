-- Bàn giao nhiều đợt; sự kiện thực nhận độc lập chứng từ.
ALTER TABLE dbo.LanXuLy ADD CONSTRAINT UQ_LanXuLy_Goi UNIQUE(LanXuLyId,GoiId);
CREATE TABLE dbo.DotBanGiao (
 DotId int IDENTITY PRIMARY KEY, MaDot AS ('BG-'+CONVERT(varchar(20),DotId)) PERSISTED UNIQUE,
 PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId), NoiDungHienHanhId int NULL, BanChinhThucId int NULL,
 NguoiLapId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocLap datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 PhienBan rowversion, UNIQUE(DotId,PhieuId)
);
CREATE TABLE dbo.NoiDungBanGiao (
 NoiDungBanGiaoId int IDENTITY PRIMARY KEY, DotId int NOT NULL REFERENCES dbo.DotBanGiao(DotId),
 SoBan int NOT NULL CHECK(SoBan>0), BanTruocId int NULL, GhiChu nvarchar(2000) NOT NULL, LyDoSua nvarchar(2000) NOT NULL,
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE(NoiDungBanGiaoId,DotId), UNIQUE(DotId,SoBan),
 FOREIGN KEY(BanTruocId,DotId) REFERENCES dbo.NoiDungBanGiao(NoiDungBanGiaoId,DotId),
 CHECK((SoBan=1 AND BanTruocId IS NULL) OR (SoBan>1 AND BanTruocId IS NOT NULL AND LEN(LTRIM(RTRIM(LyDoSua)))>0))
);
ALTER TABLE dbo.DotBanGiao ADD FOREIGN KEY(NoiDungHienHanhId,DotId) REFERENCES dbo.NoiDungBanGiao(NoiDungBanGiaoId,DotId);
CREATE TABLE dbo.LuotGiaoGoi (
 LuotGiaoId int IDENTITY PRIMARY KEY, GoiId int NOT NULL, LanXuLyId int NOT NULL, PhieuId int NOT NULL, DotId int NOT NULL,
 NguoiGiao nvarchar(200) NOT NULL, NguoiNhan nvarchar(200) NOT NULL, MocThucTe datetimeoffset(0) NOT NULL,
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 -- Một lượt nhận đầu tiên trong phạm vi tuần 11; tuần 12 mở vòng nhận lại có migration riêng.
 UNIQUE(GoiId), UNIQUE(LuotGiaoId,GoiId,LanXuLyId,PhieuId,DotId),
 FOREIGN KEY(GoiId,PhieuId) REFERENCES dbo.Goi(GoiId,PhieuId),
 FOREIGN KEY(LanXuLyId,GoiId) REFERENCES dbo.LanXuLy(LanXuLyId,GoiId),
 FOREIGN KEY(DotId,PhieuId) REFERENCES dbo.DotBanGiao(DotId,PhieuId),
 CHECK(LEN(LTRIM(RTRIM(NguoiGiao)))>0 AND LEN(LTRIM(RTRIM(NguoiNhan)))>0)
);
CREATE TABLE dbo.KetQuaGiao (
 KetQuaGiaoId int IDENTITY PRIMARY KEY, NoiDungBanGiaoId int NOT NULL, DotId int NOT NULL, PhieuId int NOT NULL,
 GoiId int NOT NULL, LanXuLyId int NOT NULL, LuotGiaoId int NULL,
 TrangThaiBG varchar(10) NOT NULL CHECK(TrangThaiBG IN ('BG-01','BG-02','BG-04')),
 NguoiGiao nvarchar(200) NOT NULL, NguoiNhan nvarchar(200) NOT NULL, MocThucTe datetimeoffset(0) NULL, LyDo nvarchar(2000) NOT NULL,
 UNIQUE(NoiDungBanGiaoId,GoiId),
 FOREIGN KEY(NoiDungBanGiaoId,DotId) REFERENCES dbo.NoiDungBanGiao(NoiDungBanGiaoId,DotId),
 FOREIGN KEY(DotId,PhieuId) REFERENCES dbo.DotBanGiao(DotId,PhieuId),
 FOREIGN KEY(GoiId,PhieuId) REFERENCES dbo.Goi(GoiId,PhieuId),
 FOREIGN KEY(LanXuLyId,GoiId) REFERENCES dbo.LanXuLy(LanXuLyId,GoiId),
 FOREIGN KEY(LuotGiaoId,GoiId,LanXuLyId,PhieuId,DotId) REFERENCES dbo.LuotGiaoGoi(LuotGiaoId,GoiId,LanXuLyId,PhieuId,DotId),
 CHECK((TrangThaiBG='BG-02' AND LuotGiaoId IS NOT NULL AND MocThucTe IS NOT NULL AND LEN(LTRIM(RTRIM(NguoiGiao)))>0 AND LEN(LTRIM(RTRIM(NguoiNhan)))>0) OR (TrangThaiBG<>'BG-02' AND LuotGiaoId IS NULL)),
 CHECK(TrangThaiBG<>'BG-04' OR LEN(LTRIM(RTRIM(LyDo)))>0)
);
CREATE TABLE dbo.CanCuKyBanGiao (
 CanCuKyId int IDENTITY PRIMARY KEY, NoiDungBanGiaoId int NOT NULL, DotId int NOT NULL,
 BenKy varchar(15) NOT NULL CHECK(BenKy IN ('GIAO_KSNK','NHAN_KHOA')),
 NguoiKy nvarchar(200) NOT NULL, ThamChieuGiay nvarchar(2000) NOT NULL, MocKyThucTe datetimeoffset(0) NULL,
 CanCuTruocId int NULL, LyDoSua nvarchar(2000) NOT NULL, NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE(CanCuKyId,NoiDungBanGiaoId,DotId),
 FOREIGN KEY(NoiDungBanGiaoId,DotId) REFERENCES dbo.NoiDungBanGiao(NoiDungBanGiaoId,DotId),
 FOREIGN KEY(CanCuTruocId,NoiDungBanGiaoId,DotId) REFERENCES dbo.CanCuKyBanGiao(CanCuKyId,NoiDungBanGiaoId,DotId),
 CHECK(LEN(LTRIM(RTRIM(NguoiKy)))>0 AND LEN(LTRIM(RTRIM(ThamChieuGiay)))>0),
 CHECK(CanCuTruocId IS NULL OR LEN(LTRIM(RTRIM(LyDoSua)))>0)
);
CREATE TABLE dbo.BanGiaoChinhThuc (
 BanChinhThucId int IDENTITY PRIMARY KEY, DotId int NOT NULL UNIQUE, NoiDungBanGiaoId int NOT NULL,
 KyGiaoId int NOT NULL, KyNhanId int NOT NULL, NguoiXacNhanId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocXacNhan datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(), UNIQUE(BanChinhThucId,DotId),
 FOREIGN KEY(NoiDungBanGiaoId,DotId) REFERENCES dbo.NoiDungBanGiao(NoiDungBanGiaoId,DotId),
 FOREIGN KEY(KyGiaoId,NoiDungBanGiaoId,DotId) REFERENCES dbo.CanCuKyBanGiao(CanCuKyId,NoiDungBanGiaoId,DotId),
 FOREIGN KEY(KyNhanId,NoiDungBanGiaoId,DotId) REFERENCES dbo.CanCuKyBanGiao(CanCuKyId,NoiDungBanGiaoId,DotId), CHECK(KyGiaoId<>KyNhanId)
);
ALTER TABLE dbo.DotBanGiao ADD FOREIGN KEY(BanChinhThucId,DotId) REFERENCES dbo.BanGiaoChinhThuc(BanChinhThucId,DotId);
ALTER TABLE dbo.DinhDanhLenhXuLy DROP CONSTRAINT CK_DinhDanhLenh_Nhom;
ALTER TABLE dbo.DinhDanhLenhXuLy ADD CONSTRAINT CK_DinhDanhLenh_Nhom CHECK(Nhom IN ('CONG_DOAN','DONG_GOI','ME_XU_LY','CHAT_LUONG','LUU_GIU','BAN_GIAO'));
CREATE TABLE dbo.KetQuaLenhBanGiao (
 MaLenh uniqueidentifier PRIMARY KEY REFERENCES dbo.DinhDanhLenhXuLy(MaLenh), DotId int NOT NULL REFERENCES dbo.DotBanGiao(DotId),
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), LoaiLenh varchar(30) NOT NULL,
 DauNoiDung binary(32) NOT NULL, KetQua nvarchar(2000) NOT NULL, MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET()
);
CREATE INDEX IX_DotBanGiao_Phieu ON dbo.DotBanGiao(PhieuId);
CREATE INDEX IX_KetQuaGiao_Dot ON dbo.KetQuaGiao(DotId,NoiDungBanGiaoId);
INSERT dbo.ThaoTacVaiTro VALUES ('N','BAN_GIAO','KHOA');
GRANT SELECT,INSERT ON OBJECT::dbo.DotBanGiao TO et3290_runtime;
GRANT UPDATE(NoiDungHienHanhId,BanChinhThucId) ON OBJECT::dbo.DotBanGiao TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.NoiDungBanGiao TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaGiao TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.LuotGiaoGoi TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.CanCuKyBanGiao TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.BanGiaoChinhThuc TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaLenhBanGiao TO et3290_runtime;
