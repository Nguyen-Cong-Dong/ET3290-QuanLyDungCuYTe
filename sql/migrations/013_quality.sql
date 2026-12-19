DECLARE @ck sysname;
SELECT @ck=name FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID('dbo.LanXuLy') AND definition LIKE '%TrangThaiLX%';
EXEC('ALTER TABLE dbo.LanXuLy DROP CONSTRAINT '+@ck);
ALTER TABLE dbo.LanXuLy ADD CONSTRAINT CK_LanXuLy_QualityState CHECK(TrangThaiLX IN ('LX-01','LX-02','LX-03'));
ALTER TABLE dbo.KetQuaGiamSat ADD CONSTRAINT UQ_KetQua_Quality UNIQUE(KetQuaId,NoiDungChuTrinhId,ChuTrinhId);
CREATE TABLE dbo.DanhGiaChatLuong (
 DanhGiaId int IDENTITY PRIMARY KEY,
 LanXuLyId int NOT NULL UNIQUE, ChuTrinhId int NOT NULL, NoiDungChuTrinhId int NOT NULL,
 KetLuan varchar(10) NOT NULL CHECK(KetLuan IN ('CL-02','CL-03')),
 CanCu nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(CanCu)))>0),
 NguoiXacNhanId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocXacNhan datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 FOREIGN KEY(LanXuLyId,ChuTrinhId) REFERENCES dbo.LanXuLy(LanXuLyId,ChuTrinhId),
 FOREIGN KEY(NoiDungChuTrinhId,ChuTrinhId) REFERENCES dbo.NoiDungChuTrinh(NoiDungChuTrinhId,ChuTrinhId),
 UNIQUE(DanhGiaId,NoiDungChuTrinhId,ChuTrinhId)
);
CREATE TABLE dbo.CanCuDanhGia (
 DanhGiaId int NOT NULL, KetQuaId int NOT NULL, NoiDungChuTrinhId int NOT NULL, ChuTrinhId int NOT NULL,
 PRIMARY KEY(DanhGiaId,KetQuaId),
 FOREIGN KEY(DanhGiaId,NoiDungChuTrinhId,ChuTrinhId) REFERENCES dbo.DanhGiaChatLuong(DanhGiaId,NoiDungChuTrinhId,ChuTrinhId),
 FOREIGN KEY(KetQuaId,NoiDungChuTrinhId,ChuTrinhId) REFERENCES dbo.KetQuaGiamSat(KetQuaId,NoiDungChuTrinhId,ChuTrinhId)
);
ALTER TABLE dbo.DinhDanhLenhXuLy DROP CONSTRAINT CK_DinhDanhLenh_Nhom;
ALTER TABLE dbo.DinhDanhLenhXuLy ADD CONSTRAINT CK_DinhDanhLenh_Nhom CHECK(Nhom IN ('CONG_DOAN','DONG_GOI','ME_XU_LY','CHAT_LUONG'));
CREATE TABLE dbo.KetQuaLenhChatLuong (
 MaLenh uniqueidentifier PRIMARY KEY REFERENCES dbo.DinhDanhLenhXuLy(MaLenh),
 ChuTrinhId int NOT NULL REFERENCES dbo.ChuTrinh(ChuTrinhId),
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 DauNoiDung binary(32) NOT NULL, KetQua nvarchar(2000) NOT NULL,
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET()
);
INSERT dbo.ThaoTacVaiTro VALUES ('T','XAC_NHAN_CHAT_LUONG','KHOA');
GRANT SELECT,INSERT ON OBJECT::dbo.DanhGiaChatLuong TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.CanCuDanhGia TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaLenhChatLuong TO et3290_runtime;
