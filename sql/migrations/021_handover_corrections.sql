-- Chứng từ mới không thay sự kiện thực giao cũ.
DECLARE @uq sysname;
SELECT @uq=k.name FROM sys.key_constraints k JOIN sys.index_columns i ON i.object_id=k.parent_object_id AND i.index_id=k.unique_index_id
 JOIN sys.columns c ON c.object_id=i.object_id AND c.column_id=i.column_id
 WHERE k.parent_object_id=OBJECT_ID('dbo.BanGiaoChinhThuc') AND k.type='UQ' AND c.name='DotId'
 AND 1=(SELECT COUNT(*) FROM sys.index_columns x WHERE x.object_id=k.parent_object_id AND x.index_id=k.unique_index_id);
IF @uq IS NULL THROW 51040,N'Không tìm thấy unique đợt chính thức để nâng cấp.',1;
EXEC(N'ALTER TABLE dbo.BanGiaoChinhThuc DROP CONSTRAINT '+@uq);
ALTER TABLE dbo.BanGiaoChinhThuc ADD SoBan int NOT NULL DEFAULT 1, BanTruocId int NULL, DeNghiId int NULL;
ALTER TABLE dbo.BanGiaoChinhThuc ADD CONSTRAINT UQ_BanGiao_SoBan UNIQUE(DotId,SoBan),
 CONSTRAINT FK_BanGiao_Truoc FOREIGN KEY(BanTruocId,DotId) REFERENCES dbo.BanGiaoChinhThuc(BanChinhThucId,DotId),
 CONSTRAINT CK_BanGiao_Chain CHECK((SoBan=1 AND BanTruocId IS NULL AND DeNghiId IS NULL) OR (SoBan>1 AND BanTruocId IS NOT NULL AND BanTruocId<BanChinhThucId AND DeNghiId IS NOT NULL));
CREATE TABLE dbo.DeNghiDinhChinhGiao (
 DeNghiId int IDENTITY PRIMARY KEY, DotId int NOT NULL REFERENCES dbo.DotBanGiao(DotId),
 BanGocId int NOT NULL, SoBan int NULL CHECK(SoBan>0),
 TrangThaiDC varchar(12) NOT NULL DEFAULT 'DC-01' CHECK(TrangThaiDC IN ('DC-01','DC-02','DC-03')),
 NguoiLapId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocLap datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(), PhienBan rowversion,
 UNIQUE(DeNghiId,DotId), FOREIGN KEY(BanGocId,DotId) REFERENCES dbo.BanGiaoChinhThuc(BanChinhThucId,DotId)
);
CREATE UNIQUE INDEX UQ_DinhChinhGiao_Cho ON dbo.DeNghiDinhChinhGiao(DotId) WHERE TrangThaiDC='DC-01';
CREATE TABLE dbo.BanDeNghiDinhChinhGiao (
 DeNghiId int NOT NULL, SoBan int NOT NULL CHECK(SoBan>0), DotId int NOT NULL,
 NoiDungId int NOT NULL, NoiDungThucTeGocId int NOT NULL,
 LyDo nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(LyDo)))>0),
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 PRIMARY KEY(DeNghiId,SoBan), UNIQUE(DeNghiId,SoBan,DotId),
 FOREIGN KEY(DeNghiId,DotId) REFERENCES dbo.DeNghiDinhChinhGiao(DeNghiId,DotId),
 FOREIGN KEY(NoiDungId,DotId) REFERENCES dbo.NoiDungBanGiao(NoiDungBanGiaoId,DotId),
 FOREIGN KEY(NoiDungThucTeGocId,DotId) REFERENCES dbo.NoiDungBanGiao(NoiDungBanGiaoId,DotId)
);
ALTER TABLE dbo.DeNghiDinhChinhGiao ADD FOREIGN KEY(DeNghiId,SoBan) REFERENCES dbo.BanDeNghiDinhChinhGiao(DeNghiId,SoBan);
ALTER TABLE dbo.BanGiaoChinhThuc ADD FOREIGN KEY(DeNghiId,DotId) REFERENCES dbo.DeNghiDinhChinhGiao(DeNghiId,DotId);
CREATE TABLE dbo.PhamViDinhChinhGiao (
 DeNghiId int NOT NULL, SoBan int NOT NULL, DotId int NOT NULL, GoiId int NOT NULL, PhieuId int NOT NULL,
 PRIMARY KEY(DeNghiId,SoBan,GoiId),
 FOREIGN KEY(DeNghiId,SoBan,DotId) REFERENCES dbo.BanDeNghiDinhChinhGiao(DeNghiId,SoBan,DotId),
 FOREIGN KEY(GoiId,PhieuId) REFERENCES dbo.Goi(GoiId,PhieuId), FOREIGN KEY(DotId,PhieuId) REFERENCES dbo.DotBanGiao(DotId,PhieuId)
);
CREATE TABLE dbo.KetThucDeNghiGiao (
 DeNghiId int PRIMARY KEY, SoBan int NOT NULL, TrangThaiDC varchar(12) NOT NULL CHECK(TrangThaiDC IN ('DC-02','DC-03')),
 CanCu nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(CanCu)))>0),
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 FOREIGN KEY(DeNghiId,SoBan) REFERENCES dbo.BanDeNghiDinhChinhGiao(DeNghiId,SoBan)
);
CREATE TABLE dbo.DoiChieuLuotGiao (
 DoiChieuId int IDENTITY PRIMARY KEY, LuotGiaoId int NOT NULL, GoiId int NOT NULL, LanXuLyId int NOT NULL, PhieuId int NOT NULL, DotId int NOT NULL,
 BanChinhThucId int NOT NULL, BanTruocId int NULL,
 NguoiGiao nvarchar(200) NOT NULL CHECK(LEN(LTRIM(RTRIM(NguoiGiao)))>0), NguoiNhan nvarchar(200) NOT NULL CHECK(LEN(LTRIM(RTRIM(NguoiNhan)))>0),
 MocThucTe datetimeoffset(0) NOT NULL, CanCu nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(CanCu)))>0),
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE(DoiChieuId,LuotGiaoId), UNIQUE(LuotGiaoId,BanChinhThucId),
 FOREIGN KEY(LuotGiaoId,GoiId,LanXuLyId,PhieuId,DotId) REFERENCES dbo.LuotGiaoGoi(LuotGiaoId,GoiId,LanXuLyId,PhieuId,DotId),
 FOREIGN KEY(BanChinhThucId,DotId) REFERENCES dbo.BanGiaoChinhThuc(BanChinhThucId,DotId),
 FOREIGN KEY(BanTruocId,LuotGiaoId) REFERENCES dbo.DoiChieuLuotGiao(DoiChieuId,LuotGiaoId),
 CHECK(BanTruocId IS NULL OR BanTruocId<DoiChieuId)
);
CREATE TABLE dbo.KetQuaLenhDinhChinhGiao (
 MaLenh uniqueidentifier PRIMARY KEY REFERENCES dbo.DinhDanhLenhXuLy(MaLenh), DotId int NOT NULL REFERENCES dbo.DotBanGiao(DotId),
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), LoaiLenh varchar(20) NOT NULL,
 DauNoiDung binary(32) NOT NULL, KetQua nvarchar(2000) NOT NULL, MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET()
);
ALTER TABLE dbo.DinhDanhLenhXuLy DROP CONSTRAINT CK_DinhDanhLenh_Nhom;
ALTER TABLE dbo.DinhDanhLenhXuLy ADD CONSTRAINT CK_DinhDanhLenh_Nhom CHECK(Nhom IN
 ('CONG_DOAN','DONG_GOI','ME_XU_LY','CHAT_LUONG','LUU_GIU','BAN_GIAO','TIEP_NHAN','CAN_CU_NGUON','SUA_GIAM_SAT','DINH_CHINH_GIAO'));
INSERT dbo.ThaoTacVaiTro VALUES ('N','LAP_BO_SUNG_RUT_DINH_CHINH_GIAO','KHOA'),('N','XAC_NHAN_DINH_CHINH_GIAO','KHOA');
GRANT SELECT,INSERT,UPDATE ON OBJECT::dbo.DeNghiDinhChinhGiao TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.BanDeNghiDinhChinhGiao TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.PhamViDinhChinhGiao TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetThucDeNghiGiao TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.DoiChieuLuotGiao TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaLenhDinhChinhGiao TO et3290_runtime;
