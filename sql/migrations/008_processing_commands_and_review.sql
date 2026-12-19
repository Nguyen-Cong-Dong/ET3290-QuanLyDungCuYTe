-- Kết quả lệnh công đoạn có chủ thể có kiểu, không dùng ID đa hình.
ALTER TABLE dbo.GhiCongDoanNguon ADD CONSTRAINT UQ_CongDoan_Phan UNIQUE(CongDoanId,PhanXuLyNguonId);
CREATE TABLE dbo.DoiChieuCongDoanNguon (
 DoiChieuId int IDENTITY PRIMARY KEY,
 PhanXuLyNguonId int NOT NULL REFERENCES dbo.PhanXuLyNguon(PhanXuLyNguonId),
 NoiDungNhanId int NOT NULL REFERENCES dbo.NoiDungNhan(NoiDungNhanId),
 LamSachId int NOT NULL,
 KhuKhuanId int NOT NULL,
 LamKhoId int NOT NULL,
 CanCu nvarchar(2000) NOT NULL CHECK (LEN(LTRIM(RTRIM(CanCu)))>0),
 NguoiDoiChieuId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 FOREIGN KEY (LamSachId,PhanXuLyNguonId) REFERENCES dbo.GhiCongDoanNguon(CongDoanId,PhanXuLyNguonId),
 FOREIGN KEY (KhuKhuanId,PhanXuLyNguonId) REFERENCES dbo.GhiCongDoanNguon(CongDoanId,PhanXuLyNguonId),
 FOREIGN KEY (LamKhoId,PhanXuLyNguonId) REFERENCES dbo.GhiCongDoanNguon(CongDoanId,PhanXuLyNguonId)
);
CREATE TABLE dbo.KetQuaLenhCongDoan (
 MaLenh uniqueidentifier PRIMARY KEY,
 PhieuId int NOT NULL REFERENCES dbo.PhieuNhan(PhieuId),
 PhanXuLyNguonId int NOT NULL,
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 LoaiLenh varchar(30) NOT NULL CHECK (LoaiLenh IN ('TAO_PHAN','GHI_CONG_DOAN','DOI_CHIEU')),
 DauNoiDung binary(32) NOT NULL,
 KetQua nvarchar(2000) NOT NULL,
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 FOREIGN KEY (PhanXuLyNguonId,PhieuId) REFERENCES dbo.PhanXuLyNguon(PhanXuLyNguonId,PhieuId)
);
INSERT dbo.ThaoTacVaiTro VALUES ('N','GHI_CONG_DOAN','KHOA');
GRANT SELECT,INSERT ON OBJECT::dbo.DoiChieuCongDoanNguon TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaLenhCongDoan TO et3290_runtime;
