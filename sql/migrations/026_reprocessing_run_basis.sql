-- Lần sau bắt buộc có căn cứ chuẩn bị đã ràng buộc đúng gói.
ALTER TABLE dbo.LanXuLy ADD CONSTRAINT CK_Run_ReprocessingBasis CHECK(SoLan=1 OR QuyetDinhId IS NOT NULL);
