-- Tập quyền cố định, không chỉnh qua form thông thường.
INSERT dbo.ThaoTacVaiTro(VaiTro,MaThaoTac,LoaiPhamVi) VALUES
 ('K','XEM_PHIEU','KHOA'),
 ('K','XEM_LICH_SU_NHAN','KHOA'),
 ('N','XEM_PHIEU','KHOA'),
 ('N','XEM_LICH_SU_NHAN','KHOA'),
 ('T','XEM_PHIEU','KHOA'),
 ('T','XEM_LICH_SU_NHAN','KHOA'),
 ('K','LAP_SUA_NHAP','KHOA'),
 ('K','GUI_KIEM_NHAN','KHOA'),
 ('N','GHI_KIEM_NHAN','KHOA'),
 ('N','GHI_CAN_CU_KY','KHOA'),
 ('N','CHOT_NHAN','KHOA'),
 ('N','KET_THUC_TRA_TOAN_BO','KHOA'),
 ('N','LAP_BO_SUNG_RUT_DINH_CHINH_NHAN','KHOA'),
 ('N','XAC_NHAN_DINH_CHINH_NHAN','KHOA'),
 ('N','GHI_BIEN_BAN_NHAN','KHOA'),
 ('Q','QUAN_LY_TAI_KHOAN','HETHONG'),
 ('Q','GAN_QUYEN','HETHONG'),
 ('Q','QUAN_LY_KHOA','HETHONG'),
 ('N','QUAN_LY_DUNG_CU_DINH_MUC','HETHONG');
GO
CREATE ROLE et3290_runtime AUTHORIZATION dbo;
GO
GRANT SELECT, INSERT, UPDATE ON OBJECT::dbo.Khoa TO et3290_runtime;
GRANT SELECT, INSERT, UPDATE ON OBJECT::dbo.TaiKhoan TO et3290_runtime;
GRANT SELECT, INSERT, UPDATE ON OBJECT::dbo.PhanCongQuyen TO et3290_runtime;
GRANT SELECT, INSERT, UPDATE ON OBJECT::dbo.LoaiDoiTuongNhan TO et3290_runtime;
GRANT SELECT, INSERT, UPDATE ON OBJECT::dbo.PhienBanDinhMuc TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.ThanhPhanDinhMuc TO et3290_runtime;
GRANT SELECT, INSERT, UPDATE ON OBJECT::dbo.PhieuNhan TO et3290_runtime;
GRANT SELECT, INSERT, UPDATE ON OBJECT::dbo.DongPhieuNhan TO et3290_runtime;
GRANT SELECT, INSERT, UPDATE ON OBJECT::dbo.BanKeKhai TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.DongKeKhai TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.NoiDungNhan TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.KetQuaKiemNhanDong TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.ThanhPhanThucKiem TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.NguonNhanHopLe TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.CanCuNguon TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.BanNhanChinhThuc TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.CanCuKyNhan TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.DoiChieuKyNhan TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.CanCuDaDoiChieuNhan TO et3290_runtime;
GRANT SELECT, INSERT, UPDATE ON OBJECT::dbo.DeNghiDinhChinhNhan TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.BanDeNghiDinhChinhNhan TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.DongAnhHuongDinhChinhNhan TO et3290_runtime;
GRANT SELECT, INSERT, UPDATE ON OBJECT::dbo.BienBanSaiLechNhan TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.BanNoiDungBienBan TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.DongBienBanNhan TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.CanCuKyBienBan TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.ThamChieuGiaoLai TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.KetQuaLenhNhan TO et3290_runtime;
GRANT SELECT, INSERT ON OBJECT::dbo.LichSuThaoTacNhan TO et3290_runtime;
GRANT SELECT ON OBJECT::dbo.ThaoTacVaiTro TO et3290_runtime;
GRANT SELECT ON OBJECT::dbo.SchemaMigration TO et3290_runtime;
GRANT CONNECT TO et3290_runtime;
-- Không cấp DELETE, ALTER, CONTROL, db_owner, db_datareader/db_datawriter hoặc quyền máy chủ.
