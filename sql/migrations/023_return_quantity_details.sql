-- Lượng nhận lại theo đúng phân bổ/thành phần; không tạo phân bổ mới.
ALTER TABLE dbo.PhanBoNguon ADD CONSTRAINT UQ_PhanBo_Goi UNIQUE(PhanBoId,GoiId);
CREATE TABLE dbo.LuongNhanLai (
 NhanLaiId int NOT NULL, SoBan int NOT NULL, GoiId int NOT NULL, PhanBoId int NOT NULL,
 SoLuongThucTe int NULL CHECK(SoLuongThucTe>=0), PRIMARY KEY(NhanLaiId,SoBan,PhanBoId),
 UNIQUE(NhanLaiId,SoBan,PhanBoId,GoiId),
 FOREIGN KEY(NhanLaiId,SoBan) REFERENCES dbo.BanThongTinNhanLai(NhanLaiId,SoBan),
 FOREIGN KEY(NhanLaiId,GoiId) REFERENCES dbo.NhanLaiGoi(NhanLaiId,GoiId),
 FOREIGN KEY(PhanBoId,GoiId) REFERENCES dbo.PhanBoNguon(PhanBoId,GoiId)
);
CREATE TABLE dbo.ThanhPhanNhanLai (
 NhanLaiId int NOT NULL, SoBan int NOT NULL, GoiId int NOT NULL, PhanBoId int NOT NULL, LoaiDungCuId int NOT NULL,
 SoLuongThucTe bigint NULL CHECK(SoLuongThucTe>=0), PRIMARY KEY(NhanLaiId,SoBan,PhanBoId,LoaiDungCuId),
 FOREIGN KEY(NhanLaiId,SoBan,PhanBoId,GoiId) REFERENCES dbo.LuongNhanLai(NhanLaiId,SoBan,PhanBoId,GoiId),
 FOREIGN KEY(PhanBoId,LoaiDungCuId) REFERENCES dbo.ThanhPhanGoi(PhanBoId,LoaiDungCuId)
);
GRANT SELECT,INSERT ON OBJECT::dbo.LuongNhanLai TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.ThanhPhanNhanLai TO et3290_runtime;
