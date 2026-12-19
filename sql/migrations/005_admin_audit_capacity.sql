-- Lịch sử gán quyền có căn cứ tối đa 2000 ký tự cộng tên thao tác/phạm vi;
-- giữ đầy đủ, không cắt thầm để vừa cột lịch sử.
ALTER TABLE dbo.LichSuQuanTri ALTER COLUMN NoiDung nvarchar(4000) NOT NULL;
GO
