-- 019 đã áp Integration; mở độ dài mã quyết định mà không sửa migration cũ.
ALTER TABLE dbo.QuyetDinhSuaGiamSat ALTER COLUMN Loai varchar(20) NOT NULL;
