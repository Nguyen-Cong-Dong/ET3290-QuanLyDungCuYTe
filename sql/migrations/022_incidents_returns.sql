-- C: sự cố và nhận lại; không mở vòng xử lý/giao mới.
CREATE TABLE dbo.HoSoSuCo (
 SuCoId int IDENTITY PRIMARY KEY, PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 LuotGiaoId int NULL, GoiId int NULL, LanXuLyId int NULL, DotId int NULL,
 NguoiLapId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(), PhienBan rowversion,
 SoBan int NOT NULL DEFAULT 0 CHECK(SoBan>=0), UNIQUE(SuCoId,PhieuId),
 FOREIGN KEY(LuotGiaoId,GoiId,LanXuLyId,PhieuId,DotId) REFERENCES dbo.LuotGiaoGoi(LuotGiaoId,GoiId,LanXuLyId,PhieuId,DotId),
 CHECK((LuotGiaoId IS NULL AND GoiId IS NULL AND LanXuLyId IS NULL AND DotId IS NULL) OR
       (LuotGiaoId IS NOT NULL AND GoiId IS NOT NULL AND LanXuLyId IS NOT NULL AND DotId IS NOT NULL))
);
CREATE TABLE dbo.NoiDungSuCo (
 SuCoId int NOT NULL REFERENCES dbo.HoSoSuCo(SuCoId), Phan varchar(10) NOT NULL CHECK(Phan IN ('K','N')), SoBan int NOT NULL CHECK(SoBan>0),
 NoiDung nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(NoiDung)))>0), CanCu nvarchar(2000) NOT NULL, LyDo nvarchar(2000) NOT NULL,
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocThucTe datetimeoffset(0) NULL,
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(), PRIMARY KEY(SuCoId,Phan,SoBan)
);
CREATE TABLE dbo.NhanLaiGoi (
 NhanLaiId int IDENTITY PRIMARY KEY, LuotGiaoId int NOT NULL UNIQUE, GoiId int NOT NULL, LanXuLyId int NOT NULL, PhieuId int NOT NULL, DotId int NOT NULL,
 SoBan int NULL, NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(), PhienBan rowversion,
 UNIQUE(NhanLaiId,PhieuId), UNIQUE(NhanLaiId,GoiId),
 FOREIGN KEY(LuotGiaoId,GoiId,LanXuLyId,PhieuId,DotId) REFERENCES dbo.LuotGiaoGoi(LuotGiaoId,GoiId,LanXuLyId,PhieuId,DotId)
);
CREATE TABLE dbo.BanThongTinNhanLai (
 NhanLaiId int NOT NULL REFERENCES dbo.NhanLaiGoi(NhanLaiId), SoBan int NOT NULL CHECK(SoBan>0),
 NguoiGiao nvarchar(200) NOT NULL CHECK(LEN(LTRIM(RTRIM(NguoiGiao)))>0), NguoiNhan nvarchar(200) NOT NULL CHECK(LEN(LTRIM(RTRIM(NguoiNhan)))>0),
 MocThucTe datetimeoffset(0) NOT NULL,
 BaoGoi varchar(12) NOT NULL CHECK(BaoGoi IN ('NGUYEN_VEN','HONG','CHUA_RO')),
 DaMo varchar(12) NOT NULL CHECK(DaMo IN ('CO','KHONG','CHUA_RO')),
 ViTri nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(ViTri)))>0),
 ThanhPhan nvarchar(2000) NOT NULL, ChenhLech nvarchar(2000) NOT NULL, CanCu nvarchar(2000) NOT NULL,
 LyDo nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(LyDo)))>0),
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 PRIMARY KEY(NhanLaiId,SoBan)
);
ALTER TABLE dbo.NhanLaiGoi ADD FOREIGN KEY(NhanLaiId,SoBan) REFERENCES dbo.BanThongTinNhanLai(NhanLaiId,SoBan);
CREATE TABLE dbo.XacNhanNhanLai (
 NhanLaiId int NOT NULL, SoBan int NOT NULL, CanCu nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(CanCu)))>0),
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 PRIMARY KEY(NhanLaiId,SoBan), FOREIGN KEY(NhanLaiId,SoBan) REFERENCES dbo.BanThongTinNhanLai(NhanLaiId,SoBan)
);
CREATE TABLE dbo.KetQuaLenhSuCoNhanLai (
 MaLenh uniqueidentifier PRIMARY KEY REFERENCES dbo.DinhDanhLenhXuLy(MaLenh), PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 SuCoId int NULL, NhanLaiId int NULL, LoaiLenh varchar(20) NOT NULL,
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), DauNoiDung binary(32) NOT NULL, KetQua nvarchar(2000) NOT NULL,
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 FOREIGN KEY(SuCoId,PhieuId) REFERENCES dbo.HoSoSuCo(SuCoId,PhieuId), FOREIGN KEY(NhanLaiId,PhieuId) REFERENCES dbo.NhanLaiGoi(NhanLaiId,PhieuId),
 CHECK((SuCoId IS NULL AND NhanLaiId IS NOT NULL) OR (SuCoId IS NOT NULL AND NhanLaiId IS NULL))
);
ALTER TABLE dbo.DinhDanhLenhXuLy DROP CONSTRAINT CK_DinhDanhLenh_Nhom;
ALTER TABLE dbo.DinhDanhLenhXuLy ADD CONSTRAINT CK_DinhDanhLenh_Nhom CHECK(Nhom IN
 ('CONG_DOAN','DONG_GOI','ME_XU_LY','CHAT_LUONG','LUU_GIU','BAN_GIAO','TIEP_NHAN','CAN_CU_NGUON','SUA_GIAM_SAT','DINH_CHINH_GIAO','SU_CO_NHAN_LAI'));
INSERT dbo.ThaoTacVaiTro VALUES ('K','PHAN_ANH_SU_CO','KHOA'),('N','DOI_CHIEU_SU_CO','KHOA'),('N','GHI_NHAN_LAI','KHOA');
GRANT SELECT,INSERT ON OBJECT::dbo.HoSoSuCo TO et3290_runtime;
GRANT UPDATE(SoBan) ON OBJECT::dbo.HoSoSuCo TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.NoiDungSuCo TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.NhanLaiGoi TO et3290_runtime;
GRANT UPDATE(SoBan) ON OBJECT::dbo.NhanLaiGoi TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.BanThongTinNhanLai TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.XacNhanNhanLai TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaLenhSuCoNhanLai TO et3290_runtime;
