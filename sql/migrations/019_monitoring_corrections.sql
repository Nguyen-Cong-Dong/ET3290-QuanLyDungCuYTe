-- N đề nghị; T quyết định riêng từng lần, giữ bản mẻ và đánh giá cũ.
DECLARE @uq sysname;
SELECT @uq=k.name FROM sys.key_constraints k
 JOIN sys.index_columns i ON i.object_id=k.parent_object_id AND i.index_id=k.unique_index_id
 JOIN sys.columns c ON c.object_id=i.object_id AND c.column_id=i.column_id
 WHERE k.parent_object_id=OBJECT_ID('dbo.DanhGiaChatLuong') AND k.type='UQ'
 AND c.name='LanXuLyId'
 AND 1=(SELECT COUNT(*) FROM sys.index_columns x WHERE x.object_id=k.parent_object_id AND x.index_id=k.unique_index_id);
IF @uq IS NULL THROW 51030,N'Không tìm thấy unique lịch sử đánh giá để nâng cấp an toàn.',1;
EXEC(N'ALTER TABLE dbo.DanhGiaChatLuong DROP CONSTRAINT '+@uq);
ALTER TABLE dbo.DanhGiaChatLuong ADD
 DanhGiaTruocId int NULL,
 CONSTRAINT UQ_DanhGia_RunContent UNIQUE(LanXuLyId,NoiDungChuTrinhId),
 CONSTRAINT UQ_DanhGia_Owner UNIQUE(DanhGiaId,LanXuLyId,NoiDungChuTrinhId,ChuTrinhId),
 CONSTRAINT UQ_DanhGia_Run UNIQUE(DanhGiaId,LanXuLyId),
 CONSTRAINT FK_DanhGia_Previous FOREIGN KEY(DanhGiaTruocId,LanXuLyId) REFERENCES dbo.DanhGiaChatLuong(DanhGiaId,LanXuLyId),
 CONSTRAINT CK_DanhGia_Previous CHECK(DanhGiaTruocId IS NULL OR DanhGiaTruocId<DanhGiaId);
CREATE TABLE dbo.CanCuChatLuongHienHanh (
 LanXuLyId int PRIMARY KEY, DanhGiaId int NOT NULL,
 NoiDungChuTrinhId int NOT NULL, ChuTrinhId int NOT NULL,
 FOREIGN KEY(DanhGiaId,LanXuLyId,NoiDungChuTrinhId,ChuTrinhId)
  REFERENCES dbo.DanhGiaChatLuong(DanhGiaId,LanXuLyId,NoiDungChuTrinhId,ChuTrinhId)
);
INSERT dbo.CanCuChatLuongHienHanh SELECT LanXuLyId,DanhGiaId,NoiDungChuTrinhId,ChuTrinhId FROM dbo.DanhGiaChatLuong;
ALTER TABLE dbo.LuotGiaoGoi ADD CONSTRAINT UQ_LuotGiao_RunBasis UNIQUE(LuotGiaoId,LanXuLyId);
CREATE TABLE dbo.CanCuChatLuongLucGiao (
 LuotGiaoId int PRIMARY KEY, LanXuLyId int NOT NULL, DanhGiaId int NOT NULL,
 FOREIGN KEY(LuotGiaoId,LanXuLyId) REFERENCES dbo.LuotGiaoGoi(LuotGiaoId,LanXuLyId),
 FOREIGN KEY(DanhGiaId,LanXuLyId) REFERENCES dbo.DanhGiaChatLuong(DanhGiaId,LanXuLyId)
);
INSERT dbo.CanCuChatLuongLucGiao SELECT l.LuotGiaoId,l.LanXuLyId,d.DanhGiaId
 FROM dbo.LuotGiaoGoi l JOIN dbo.DanhGiaChatLuong d ON d.LanXuLyId=l.LanXuLyId;
CREATE TABLE dbo.DeNghiSuaGiamSat (
 DeNghiId int IDENTITY PRIMARY KEY, ChuTrinhId int NOT NULL REFERENCES dbo.ChuTrinh(ChuTrinhId),
 SoBan int NULL CHECK(SoBan>0),
 NguoiLapId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocLap datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(), PhienBan rowversion,
 UNIQUE(DeNghiId,ChuTrinhId)
);
CREATE TABLE dbo.BanDeNghiSuaGiamSat (
 DeNghiId int NOT NULL, SoBan int NOT NULL CHECK(SoBan>0), ChuTrinhId int NOT NULL,
 NoiDungGocId int NOT NULL, NoiDungUngVienId int NOT NULL,
 LyDo nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(LyDo)))>0),
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 PRIMARY KEY(DeNghiId,SoBan), UNIQUE(DeNghiId,SoBan,ChuTrinhId),
 FOREIGN KEY(DeNghiId,ChuTrinhId) REFERENCES dbo.DeNghiSuaGiamSat(DeNghiId,ChuTrinhId),
 FOREIGN KEY(NoiDungGocId,ChuTrinhId) REFERENCES dbo.NoiDungChuTrinh(NoiDungChuTrinhId,ChuTrinhId),
 FOREIGN KEY(NoiDungUngVienId,ChuTrinhId) REFERENCES dbo.NoiDungChuTrinh(NoiDungChuTrinhId,ChuTrinhId),
 CHECK(NoiDungGocId<NoiDungUngVienId)
);
ALTER TABLE dbo.DeNghiSuaGiamSat ADD FOREIGN KEY(DeNghiId,SoBan) REFERENCES dbo.BanDeNghiSuaGiamSat(DeNghiId,SoBan);
-- Đầu SoBan chỉ được gắn sau khi bản nội dung và phạm vi đã được thêm trong cùng giao dịch.
CREATE TABLE dbo.PhamViSuaGiamSat (
 DeNghiId int NOT NULL, SoBan int NOT NULL, ChuTrinhId int NOT NULL, LanXuLyId int NOT NULL,
 DanhGiaGocId int NULL,
 PRIMARY KEY(DeNghiId,SoBan,LanXuLyId),
 FOREIGN KEY(DeNghiId,SoBan,ChuTrinhId) REFERENCES dbo.BanDeNghiSuaGiamSat(DeNghiId,SoBan,ChuTrinhId),
 FOREIGN KEY(LanXuLyId,ChuTrinhId) REFERENCES dbo.LanXuLy(LanXuLyId,ChuTrinhId),
 FOREIGN KEY(DanhGiaGocId,LanXuLyId) REFERENCES dbo.DanhGiaChatLuong(DanhGiaId,LanXuLyId)
);
CREATE TABLE dbo.QuyetDinhSuaGiamSat (
 DeNghiId int NOT NULL, SoBan int NOT NULL, LanXuLyId int NOT NULL,
 DanhGiaMoiId int NULL, Loai varchar(12) NOT NULL CHECK(Loai IN ('DANH_GIA','KHONG_AP_DUNG')),
 CanCu nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(CanCu)))>0),
 NguoiQuyetDinhId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocQuyetDinh datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 PRIMARY KEY(DeNghiId,SoBan,LanXuLyId),
 FOREIGN KEY(DeNghiId,SoBan,LanXuLyId) REFERENCES dbo.PhamViSuaGiamSat(DeNghiId,SoBan,LanXuLyId),
 FOREIGN KEY(DanhGiaMoiId,LanXuLyId) REFERENCES dbo.DanhGiaChatLuong(DanhGiaId,LanXuLyId),
 CHECK((Loai='DANH_GIA' AND DanhGiaMoiId IS NOT NULL) OR (Loai='KHONG_AP_DUNG' AND DanhGiaMoiId IS NULL))
);
CREATE TABLE dbo.KetQuaLenhSuaGiamSat (
 MaLenh uniqueidentifier PRIMARY KEY REFERENCES dbo.DinhDanhLenhXuLy(MaLenh),
 ChuTrinhId int NOT NULL REFERENCES dbo.ChuTrinh(ChuTrinhId),
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 LoaiLenh varchar(20) NOT NULL CHECK(LoaiLenh IN ('DE_NGHI','DANH_GIA','KHONG_AP_DUNG')),
 DauNoiDung binary(32) NOT NULL, KetQua nvarchar(2000) NOT NULL,
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET()
);
ALTER TABLE dbo.DinhDanhLenhXuLy DROP CONSTRAINT CK_DinhDanhLenh_Nhom;
ALTER TABLE dbo.DinhDanhLenhXuLy ADD CONSTRAINT CK_DinhDanhLenh_Nhom CHECK(Nhom IN
 ('CONG_DOAN','DONG_GOI','ME_XU_LY','CHAT_LUONG','LUU_GIU','BAN_GIAO','TIEP_NHAN','CAN_CU_NGUON','SUA_GIAM_SAT'));
INSERT dbo.ThaoTacVaiTro VALUES ('N','DE_NGHI_SUA_GIAM_SAT','KHOA');
GRANT SELECT,INSERT,UPDATE ON OBJECT::dbo.CanCuChatLuongHienHanh TO et3290_runtime;
GRANT SELECT,INSERT,UPDATE ON OBJECT::dbo.DeNghiSuaGiamSat TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.BanDeNghiSuaGiamSat TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.PhamViSuaGiamSat TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.QuyetDinhSuaGiamSat TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaLenhSuaGiamSat TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.CanCuChatLuongLucGiao TO et3290_runtime;
