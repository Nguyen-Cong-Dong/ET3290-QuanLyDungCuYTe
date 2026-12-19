ALTER TABLE dbo.Goi ADD LuuGiuHienHanhId int NULL;
CREATE TABLE dbo.LuuGiuGoi (
 LuuGiuId int IDENTITY PRIMARY KEY, GoiId int NOT NULL REFERENCES dbo.Goi(GoiId),
 SoBan int NOT NULL CHECK(SoBan>0), BanTruocId int NULL,
 ViTri nvarchar(300) NOT NULL, TinhTrangViTri varchar(12) NOT NULL CHECK(TinhTrangViTri IN ('KSNK','KHOA','CHUA_RO')),
 BaoGoi varchar(12) NOT NULL CHECK(BaoGoi IN ('NGUYEN_VEN','HONG','CHUA_RO')),
 HanDung datetimeoffset(0) NULL, CanCuHan nvarchar(2000) NOT NULL,
 NguoiThucHien nvarchar(200) NOT NULL, MocThucTe datetimeoffset(0) NULL,
 GhiChu nvarchar(2000) NOT NULL, LyDoSua nvarchar(2000) NOT NULL,
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE(GoiId,SoBan), UNIQUE(LuuGiuId,GoiId),
 FOREIGN KEY(BanTruocId,GoiId) REFERENCES dbo.LuuGiuGoi(LuuGiuId,GoiId)
);
ALTER TABLE dbo.Goi ADD CONSTRAINT FK_Goi_LuuGiu FOREIGN KEY(LuuGiuHienHanhId,GoiId) REFERENCES dbo.LuuGiuGoi(LuuGiuId,GoiId);
ALTER TABLE dbo.DinhDanhLenhXuLy DROP CONSTRAINT CK_DinhDanhLenh_Nhom;
ALTER TABLE dbo.DinhDanhLenhXuLy ADD CONSTRAINT CK_DinhDanhLenh_Nhom CHECK(Nhom IN ('CONG_DOAN','DONG_GOI','ME_XU_LY','CHAT_LUONG','LUU_GIU'));
CREATE TABLE dbo.KetQuaLenhLuuGiu (
 MaLenh uniqueidentifier PRIMARY KEY REFERENCES dbo.DinhDanhLenhXuLy(MaLenh),
 GoiId int NOT NULL REFERENCES dbo.Goi(GoiId),
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 DauNoiDung binary(32) NOT NULL, KetQua nvarchar(2000) NOT NULL,
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET()
);
INSERT dbo.ThaoTacVaiTro VALUES ('N','GHI_LUU_GIU','KHOA');
GRANT SELECT,INSERT ON OBJECT::dbo.LuuGiuGoi TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaLenhLuuGiu TO et3290_runtime;
GRANT UPDATE (LuuGiuHienHanhId) ON OBJECT::dbo.Goi TO et3290_runtime;
