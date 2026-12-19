-- Căn cứ đích phải đúng nội dung của chính bản nhận chính thức được đối chiếu.
ALTER TABLE dbo.BanNhanChinhThuc ADD CONSTRAINT UQ_BanNhan_NoiDung_Phieu
 UNIQUE(BanNhanId,NoiDungNhanId,PhieuId);
ALTER TABLE dbo.DoiChieuCanCuPhan ADD CONSTRAINT FK_CanCuPhan_BanNhanNoiDung
 FOREIGN KEY(BanNhanDichId,NoiDungDichId,PhieuId) REFERENCES dbo.BanNhanChinhThuc(BanNhanId,NoiDungNhanId,PhieuId);
