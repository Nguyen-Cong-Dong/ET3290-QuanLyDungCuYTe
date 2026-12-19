-- Bổ sung cùng căn cứ nhận cho đối chiếu phần nguồn; không sửa migration đã áp dụng.
ALTER TABLE dbo.PhanXuLyNguon ADD CONSTRAINT UQ_PhanXuLy_NoiDung UNIQUE(PhanXuLyNguonId,NoiDungNhanId);
ALTER TABLE dbo.DoiChieuCongDoanNguon ADD CONSTRAINT FK_DoiChieu_PhanNoiDung
 FOREIGN KEY (PhanXuLyNguonId,NoiDungNhanId) REFERENCES dbo.PhanXuLyNguon(PhanXuLyNguonId,NoiDungNhanId);
