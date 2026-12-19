-- Nhóm A tuần 12: bản đề nghị riêng, căn cứ phần hiệu lực không sửa snapshot cũ.
ALTER TABLE dbo.DinhDanhLenhXuLy DROP CONSTRAINT CK_DinhDanhLenh_Nhom;
ALTER TABLE dbo.DinhDanhLenhXuLy ADD CONSTRAINT CK_DinhDanhLenh_Nhom
 CHECK(Nhom IN ('CONG_DOAN','DONG_GOI','ME_XU_LY','CHAT_LUONG','LUU_GIU','BAN_GIAO','TIEP_NHAN','CAN_CU_NGUON'));
IF EXISTS(SELECT 1 FROM dbo.KetQuaLenhNhan n JOIN dbo.DinhDanhLenhXuLy d ON d.MaLenh=n.MaLenh)
 THROW 51020,N'Mã lệnh tiếp nhận trùng nhóm khác; cần đối chiếu trước migration.',1;
INSERT dbo.DinhDanhLenhXuLy SELECT MaLenh,'TIEP_NHAN' FROM dbo.KetQuaLenhNhan;
ALTER TABLE dbo.KetQuaLenhNhan ADD CONSTRAINT FK_LenhNhan_Registry
 FOREIGN KEY(MaLenh) REFERENCES dbo.DinhDanhLenhXuLy(MaLenh);
CREATE TABLE dbo.KetThucDeNghiNhan (
 DeNghiId int PRIMARY KEY REFERENCES dbo.DeNghiDinhChinhNhan(DeNghiId),
 SoBanDeNghi int NOT NULL, TrangThaiDC varchar(12) NOT NULL CHECK(TrangThaiDC IN ('DC-02','DC-03')),
 LyDo nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(LyDo)))>0),
 NguoiKetThucId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 FOREIGN KEY(DeNghiId,SoBanDeNghi) REFERENCES dbo.BanDeNghiDinhChinhNhan(DeNghiId,SoBanDeNghi)
);
CREATE TABLE dbo.DoiChieuCanCuPhan (
 DoiChieuCanCuId int IDENTITY PRIMARY KEY, PhanXuLyNguonId int NOT NULL, PhieuId int NOT NULL,
 NguonId int NOT NULL, DongId int NOT NULL, NoiDungGocId int NOT NULL, NoiDungDichId int NOT NULL,
 BanNhanDichId int NOT NULL, BanTruocId int NULL, DoiChieuCongDoanId int NULL,
 CanCu nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(CanCu)))>0),
 NguoiDoiChieuId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE(DoiChieuCanCuId,PhanXuLyNguonId),
 FOREIGN KEY(PhanXuLyNguonId,PhieuId) REFERENCES dbo.PhanXuLyNguon(PhanXuLyNguonId,PhieuId),
 FOREIGN KEY(PhanXuLyNguonId,NguonId,NoiDungGocId,DongId) REFERENCES dbo.PhanXuLyNguon(PhanXuLyNguonId,NguonId,NoiDungNhanId,DongId),
 FOREIGN KEY(NguonId,NoiDungDichId) REFERENCES dbo.CanCuNguon(NguonId,NoiDungNhanId),
 FOREIGN KEY(NoiDungDichId,DongId) REFERENCES dbo.KetQuaKiemNhanDong(NoiDungNhanId,DongId),
 FOREIGN KEY(PhieuId,NoiDungDichId) REFERENCES dbo.NoiDungNhan(PhieuId,NoiDungNhanId),
 FOREIGN KEY(PhieuId,BanNhanDichId) REFERENCES dbo.BanNhanChinhThuc(PhieuId,BanNhanId),
 FOREIGN KEY(BanTruocId,PhanXuLyNguonId) REFERENCES dbo.DoiChieuCanCuPhan(DoiChieuCanCuId,PhanXuLyNguonId),
 FOREIGN KEY(DoiChieuCongDoanId,PhanXuLyNguonId) REFERENCES dbo.DoiChieuCongDoanNguon(DoiChieuId,PhanXuLyNguonId)
);
ALTER TABLE dbo.PhanXuLyNguon ADD CanCuHienHanhId int NULL;
ALTER TABLE dbo.PhanXuLyNguon ADD CONSTRAINT FK_Phan_CanCuHienHanh
 FOREIGN KEY(CanCuHienHanhId,PhanXuLyNguonId) REFERENCES dbo.DoiChieuCanCuPhan(DoiChieuCanCuId,PhanXuLyNguonId);
ALTER TABLE dbo.PhanBoNguon ADD DoiChieuCanCuPhanId int NULL;
ALTER TABLE dbo.PhanBoNguon ADD CONSTRAINT FK_PhanBo_CanCuPhan
 FOREIGN KEY(DoiChieuCanCuPhanId,PhanXuLyNguonId) REFERENCES dbo.DoiChieuCanCuPhan(DoiChieuCanCuId,PhanXuLyNguonId);
CREATE TABLE dbo.KetQuaLenhCanCuNguon (
 MaLenh uniqueidentifier PRIMARY KEY REFERENCES dbo.DinhDanhLenhXuLy(MaLenh),
 PhieuId int NOT NULL, PhanXuLyNguonId int NOT NULL,
 NguoiThucHienId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 DauNoiDung binary(32) NOT NULL, KetQua nvarchar(2000) NOT NULL,
 MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 FOREIGN KEY(PhanXuLyNguonId,PhieuId) REFERENCES dbo.PhanXuLyNguon(PhanXuLyNguonId,PhieuId)
);
CREATE INDEX IX_CanCuPhan_Phan ON dbo.DoiChieuCanCuPhan(PhanXuLyNguonId,DoiChieuCanCuId);
INSERT dbo.ThaoTacVaiTro VALUES ('N','DOI_CHIEU_CAN_CU_NGUON','KHOA');
GRANT SELECT,INSERT ON OBJECT::dbo.KetThucDeNghiNhan TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.DoiChieuCanCuPhan TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.KetQuaLenhCanCuNguon TO et3290_runtime;
