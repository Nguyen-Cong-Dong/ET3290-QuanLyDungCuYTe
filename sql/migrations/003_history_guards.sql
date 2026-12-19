
CREATE TRIGGER dbo.TR_BanKeKhai_GiuBanGui ON dbo.BanKeKhai AFTER UPDATE, DELETE AS
BEGIN
 SET NOCOUNT ON;
 IF EXISTS (SELECT 1 FROM deleted WHERE MocGui IS NOT NULL)
   THROW 51001, N'Bản kê khai đã gửi là bất biến.', 1;
END;
GO
-- Định mức có thể ngừng hiệu lực; không đổi loại/số bản/căn cứ của bản đã có.
CREATE TRIGGER dbo.TR_DinhMuc_GiuNoiDung ON dbo.PhienBanDinhMuc AFTER UPDATE, DELETE AS
BEGIN
 SET NOCOUNT ON;
 IF EXISTS (
  SELECT 1 FROM deleted d LEFT JOIN inserted i ON i.DinhMucId=d.DinhMucId
  WHERE i.DinhMucId IS NULL OR i.LoaiBoId<>d.LoaiBoId OR i.SoPhienBan<>d.SoPhienBan
    OR i.CanCu<>d.CanCu OR i.NguoiLapId<>d.NguoiLapId OR i.MocLap<>d.MocLap
 ) THROW 51002, N'Nội dung định mức được giữ; tạo phiên bản mới khi sửa.', 1;
END;
GO
