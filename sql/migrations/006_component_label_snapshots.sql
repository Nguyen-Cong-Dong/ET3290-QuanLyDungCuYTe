-- Giữ nhãn thành phần tại phiên bản định mức và kết quả kiểm nhận.
-- Các dòng đã có trước migration nhận nhãn danh mục hiện tại làm mốc chuyển đổi;
-- không hồi dựng tên trước đó nếu chưa từng được lưu.
ALTER TABLE dbo.ThanhPhanDinhMuc ADD TenLoaiLucLap nvarchar(200) NULL;
ALTER TABLE dbo.ThanhPhanBoThucKiem ADD TenLoaiLucKiem nvarchar(200) NULL;
ALTER TABLE dbo.ThanhPhanThucKiem ADD TenLoaiLucKiem nvarchar(200) NULL;
GO
UPDATE t SET TenLoaiLucLap=l.TenLoai FROM dbo.ThanhPhanDinhMuc t JOIN dbo.LoaiDoiTuongNhan l ON l.LoaiId=t.LoaiDungCuId;
UPDATE t SET TenLoaiLucKiem=l.TenLoai FROM dbo.ThanhPhanBoThucKiem t JOIN dbo.LoaiDoiTuongNhan l ON l.LoaiId=t.LoaiDungCuId;
UPDATE t SET TenLoaiLucKiem=l.TenLoai FROM dbo.ThanhPhanThucKiem t JOIN dbo.LoaiDoiTuongNhan l ON l.LoaiId=t.LoaiDungCuId;
ALTER TABLE dbo.ThanhPhanDinhMuc ALTER COLUMN TenLoaiLucLap nvarchar(200) NOT NULL;
ALTER TABLE dbo.ThanhPhanBoThucKiem ALTER COLUMN TenLoaiLucKiem nvarchar(200) NOT NULL;
ALTER TABLE dbo.ThanhPhanThucKiem ALTER COLUMN TenLoaiLucKiem nvarchar(200) NOT NULL;
GO
