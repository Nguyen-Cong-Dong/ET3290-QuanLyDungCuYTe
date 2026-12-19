-- Chỉ nối tiếp migration đã áp dụng; không tạo serial bộ vật lý.
CREATE TABLE dbo.LichSuQuanTri (
 LichSuId int IDENTITY PRIMARY KEY,
 TaiKhoanId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 LoaiThaoTac varchar(50) NOT NULL,
 DoiTuong nvarchar(200) NOT NULL,
 NoiDung nvarchar(2000) NOT NULL,
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET()
);
CREATE TABLE dbo.BoThucKiem (
 NoiDungNhanId int NOT NULL,
 DongId int NOT NULL,
 SoThuTuBo int NOT NULL CHECK (SoThuTuBo>0),
 SaiQuyCach bit NOT NULL,
 GhiChu nvarchar(2000) NULL,
 PRIMARY KEY (NoiDungNhanId,DongId,SoThuTuBo),
 FOREIGN KEY (NoiDungNhanId,DongId) REFERENCES dbo.KetQuaKiemNhanDong(NoiDungNhanId,DongId)
);
CREATE TABLE dbo.ThanhPhanBoThucKiem (
 NoiDungNhanId int NOT NULL,
 DongId int NOT NULL,
 SoThuTuBo int NOT NULL,
 LoaiDungCuId int NOT NULL REFERENCES dbo.LoaiDoiTuongNhan(LoaiId),
 SoLuong int NOT NULL CHECK (SoLuong>=0),
 PRIMARY KEY (NoiDungNhanId,DongId,SoThuTuBo,LoaiDungCuId),
 FOREIGN KEY (NoiDungNhanId,DongId,SoThuTuBo) REFERENCES dbo.BoThucKiem(NoiDungNhanId,DongId,SoThuTuBo)
);
GRANT SELECT, INSERT ON OBJECT::dbo.LichSuQuanTri TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.BoThucKiem TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.ThanhPhanBoThucKiem TO et3290_runtime;
GO
