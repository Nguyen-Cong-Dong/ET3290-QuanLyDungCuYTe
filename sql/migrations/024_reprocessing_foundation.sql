-- D1: nền quyết định/công đoạn/đối chiếu; chưa chuyển mã hoặc nới lần xử lý.
CREATE TABLE dbo.QuyetDinhXuLyLai (
 QuyetDinhId int IDENTITY PRIMARY KEY, GoiId int NOT NULL, PhieuId int NOT NULL,
 LanTruocId int NULL, NhanLaiId int NULL, SoBanNhanLai int NULL,
 Nhanh varchar(12) NOT NULL CHECK(Nhanh IN ('GIU_MA','DONG_LAI')), DaMo varchar(10) NOT NULL CHECK(DaMo IN ('CO','KHONG')),
 HienTrang nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(HienTrang)))>0),
 CanCu nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(CanCu)))>0),
 NguoiThucHien nvarchar(200) NOT NULL CHECK(LEN(LTRIM(RTRIM(NguoiThucHien)))>0), MocThucTe datetimeoffset(0) NOT NULL,
 TrangThaiQD varchar(10) NOT NULL DEFAULT 'QD-01' CHECK(TrangThaiQD IN ('QD-01','QD-02')),
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(), PhienBan rowversion,
 UNIQUE(QuyetDinhId,GoiId), UNIQUE(QuyetDinhId,PhieuId),
 FOREIGN KEY(GoiId,PhieuId) REFERENCES dbo.Goi(GoiId,PhieuId),
 FOREIGN KEY(LanTruocId,GoiId) REFERENCES dbo.LanXuLy(LanXuLyId,GoiId),
 FOREIGN KEY(NhanLaiId,GoiId) REFERENCES dbo.NhanLaiGoi(NhanLaiId,GoiId),
 FOREIGN KEY(NhanLaiId,SoBanNhanLai) REFERENCES dbo.XacNhanNhanLai(NhanLaiId,SoBan),
 CHECK((NhanLaiId IS NULL AND SoBanNhanLai IS NULL) OR (NhanLaiId IS NOT NULL AND SoBanNhanLai IS NOT NULL)),
 CHECK((Nhanh='GIU_MA' AND DaMo='KHONG') OR (Nhanh='DONG_LAI' AND DaMo='CO'))
);
CREATE UNIQUE INDEX UX_QuyetDinh_DangThucHien ON dbo.QuyetDinhXuLyLai(GoiId) WHERE TrangThaiQD='QD-01';
CREATE TABLE dbo.CongDoanXuLyLai (
 CongDoanId int IDENTITY PRIMARY KEY, QuyetDinhId int NOT NULL REFERENCES dbo.QuyetDinhXuLyLai(QuyetDinhId),
 LoaiCongDoan varchar(15) NOT NULL CHECK(LoaiCongDoan IN ('LAM_SACH','KHU_KHUAN','LAM_KHO')), SoBan int NOT NULL CHECK(SoBan>0),
 NguoiThucHien nvarchar(200) NOT NULL, BatDauThucTe datetimeoffset(0) NULL, KetThucThucTe datetimeoffset(0) NULL,
 KetQua nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(KetQua)))>0), CanCu nvarchar(2000) NOT NULL, DiemThieu nvarchar(2000) NOT NULL, LyDo nvarchar(2000) NOT NULL,
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE(QuyetDinhId,LoaiCongDoan,SoBan), UNIQUE(CongDoanId,QuyetDinhId),
 CHECK(BatDauThucTe IS NULL OR KetThucThucTe IS NULL OR KetThucThucTe>=BatDauThucTe)
);
CREATE TABLE dbo.DoiChieuCongDoanXuLyLai (
 DoiChieuId int IDENTITY PRIMARY KEY, QuyetDinhId int NOT NULL REFERENCES dbo.QuyetDinhXuLyLai(QuyetDinhId),
 LamSachId int NOT NULL, KhuKhuanId int NOT NULL, LamKhoId int NOT NULL,
 CanCu nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(CanCu)))>0), NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 FOREIGN KEY(LamSachId,QuyetDinhId) REFERENCES dbo.CongDoanXuLyLai(CongDoanId,QuyetDinhId),
 FOREIGN KEY(KhuKhuanId,QuyetDinhId) REFERENCES dbo.CongDoanXuLyLai(CongDoanId,QuyetDinhId),
 FOREIGN KEY(LamKhoId,QuyetDinhId) REFERENCES dbo.CongDoanXuLyLai(CongDoanId,QuyetDinhId)
);
CREATE TABLE dbo.DoiChieuDongLai (
 DoiChieuId int IDENTITY PRIMARY KEY, QuyetDinhId int NOT NULL, GoiId int NOT NULL, SoBan int NOT NULL CHECK(SoBan>0),
 CanCu nvarchar(2000) NOT NULL, LyDo nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(LyDo)))>0),
 NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocThucTe datetimeoffset(0) NOT NULL, MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE(QuyetDinhId,SoBan), UNIQUE(DoiChieuId,GoiId), FOREIGN KEY(QuyetDinhId,GoiId) REFERENCES dbo.QuyetDinhXuLyLai(QuyetDinhId,GoiId)
);
CREATE TABLE dbo.LuongDoiChieuDongLai (
 DoiChieuId int NOT NULL, GoiId int NOT NULL, PhanBoId int NOT NULL, SoLuongThucTe int NULL CHECK(SoLuongThucTe>=0),
 PRIMARY KEY(DoiChieuId,PhanBoId), UNIQUE(DoiChieuId,PhanBoId,GoiId),
 FOREIGN KEY(DoiChieuId,GoiId) REFERENCES dbo.DoiChieuDongLai(DoiChieuId,GoiId), FOREIGN KEY(PhanBoId,GoiId) REFERENCES dbo.PhanBoNguon(PhanBoId,GoiId)
);
CREATE TABLE dbo.ThanhPhanDoiChieuDongLai (
 DoiChieuId int NOT NULL, GoiId int NOT NULL, PhanBoId int NOT NULL, LoaiDungCuId int NOT NULL, SoLuongThucTe int NULL CHECK(SoLuongThucTe>=0),
 PRIMARY KEY(DoiChieuId,PhanBoId,LoaiDungCuId), FOREIGN KEY(DoiChieuId,PhanBoId,GoiId) REFERENCES dbo.LuongDoiChieuDongLai(DoiChieuId,PhanBoId,GoiId),
 FOREIGN KEY(PhanBoId,LoaiDungCuId) REFERENCES dbo.ThanhPhanGoi(PhanBoId,LoaiDungCuId)
);
CREATE TABLE dbo.KetQuaLenhXuLyLai (
 MaLenh uniqueidentifier PRIMARY KEY REFERENCES dbo.DinhDanhLenhXuLy(MaLenh), QuyetDinhId int NOT NULL REFERENCES dbo.QuyetDinhXuLyLai(QuyetDinhId),
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), LoaiLenh varchar(20) NOT NULL, DauNoiDung binary(32) NOT NULL,
 KetQua nvarchar(2000) NOT NULL, MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET()
);
ALTER TABLE dbo.DinhDanhLenhXuLy DROP CONSTRAINT CK_DinhDanhLenh_Nhom;
ALTER TABLE dbo.DinhDanhLenhXuLy ADD CONSTRAINT CK_DinhDanhLenh_Nhom CHECK(Nhom IN
 ('CONG_DOAN','DONG_GOI','ME_XU_LY','CHAT_LUONG','LUU_GIU','BAN_GIAO','TIEP_NHAN','CAN_CU_NGUON','SUA_GIAM_SAT','DINH_CHINH_GIAO','SU_CO_NHAN_LAI','XU_LY_LAI'));
INSERT dbo.ThaoTacVaiTro VALUES ('N','XU_LY_LAI','KHOA');
GRANT SELECT,INSERT ON OBJECT::dbo.QuyetDinhXuLyLai TO et3290_runtime;
GRANT UPDATE(TrangThaiQD) ON OBJECT::dbo.QuyetDinhXuLyLai TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.CongDoanXuLyLai TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.DoiChieuCongDoanXuLyLai TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.DoiChieuDongLai TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.LuongDoiChieuDongLai TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.ThanhPhanDoiChieuDongLai TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaLenhXuLyLai TO et3290_runtime;
