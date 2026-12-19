-- Căn cứ trạng thái máy trong nội dung phải cùng máy của mẻ.
ALTER TABLE dbo.ChuTrinh ADD CONSTRAINT UQ_ChuTrinh_May UNIQUE(ChuTrinhId,MayId);
ALTER TABLE dbo.NoiDungChuTrinh ADD MayId int NULL;
GO
UPDATE n SET MayId=c.MayId FROM dbo.NoiDungChuTrinh n JOIN dbo.ChuTrinh c ON c.ChuTrinhId=n.ChuTrinhId;
ALTER TABLE dbo.NoiDungChuTrinh ALTER COLUMN MayId int NOT NULL;
ALTER TABLE dbo.NoiDungChuTrinh ADD CONSTRAINT FK_NoiDung_MeMay FOREIGN KEY(ChuTrinhId,MayId) REFERENCES dbo.ChuTrinh(ChuTrinhId,MayId);
ALTER TABLE dbo.NoiDungChuTrinh ADD CONSTRAINT FK_NoiDung_BanMay FOREIGN KEY(BanMayLucGhiId,MayId) REFERENCES dbo.BanTrangThaiMay(BanMayId,MayId);
