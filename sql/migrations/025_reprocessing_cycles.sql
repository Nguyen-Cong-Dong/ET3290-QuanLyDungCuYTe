-- D2: chuyển mã nguyên tử, căn cứ lần mới và chống giao trùng theo vòng.
DECLARE @sql nvarchar(max)=N'';
SELECT @sql=@sql+N'ALTER TABLE dbo.Goi DROP CONSTRAINT '+QUOTENAME(name)+N';' FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID('dbo.Goi') AND definition LIKE '%TrangThaiGO%'; EXEC sp_executesql @sql;
ALTER TABLE dbo.Goi ADD CONSTRAINT CK_Goi_State CHECK(TrangThaiGO IN ('GO-01','GO-02'));
ALTER TABLE dbo.DoiChieuCongDoanXuLyLai ADD CONSTRAINT UQ_Review_QD UNIQUE(DoiChieuId,QuyetDinhId);
ALTER TABLE dbo.DoiChieuDongLai ADD CONSTRAINT UQ_Compare_QD UNIQUE(DoiChieuId,QuyetDinhId);
CREATE TABLE dbo.ChuanBiXuLyLai (
 ChuanBiId int IDENTITY PRIMARY KEY, QuyetDinhId int NOT NULL UNIQUE REFERENCES dbo.QuyetDinhXuLyLai(QuyetDinhId),
 GoiId int NOT NULL REFERENCES dbo.Goi(GoiId), DoiChieuCongDoanId int NOT NULL, DoiChieuDongLaiId int NULL,
 CanCu nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(CanCu)))>0), NguoiGhiId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId), MocThucTe datetimeoffset(0) NOT NULL, MocGhi datetimeoffset(3) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 UNIQUE(QuyetDinhId,GoiId), FOREIGN KEY(DoiChieuCongDoanId,QuyetDinhId) REFERENCES dbo.DoiChieuCongDoanXuLyLai(DoiChieuId,QuyetDinhId),
 FOREIGN KEY(DoiChieuDongLaiId,QuyetDinhId) REFERENCES dbo.DoiChieuDongLai(DoiChieuId,QuyetDinhId)
);
CREATE TABLE dbo.DongLaiGoi (
 GoiCuId int PRIMARY KEY REFERENCES dbo.Goi(GoiId), GoiMoiId int NOT NULL UNIQUE REFERENCES dbo.Goi(GoiId),
 QuyetDinhId int NOT NULL UNIQUE, PhieuId int NOT NULL,
 FOREIGN KEY(QuyetDinhId,GoiCuId) REFERENCES dbo.QuyetDinhXuLyLai(QuyetDinhId,GoiId),
 FOREIGN KEY(GoiCuId,PhieuId) REFERENCES dbo.Goi(GoiId,PhieuId), FOREIGN KEY(GoiMoiId,PhieuId) REFERENCES dbo.Goi(GoiId,PhieuId), UNIQUE(GoiCuId,GoiMoiId), CHECK(GoiCuId<GoiMoiId)
);
CREATE TABLE dbo.PhanBoKeThua (
 PhanBoMoiId int PRIMARY KEY REFERENCES dbo.PhanBoNguon(PhanBoId), PhanBoCuId int NOT NULL UNIQUE REFERENCES dbo.PhanBoNguon(PhanBoId),
 GoiCuId int NOT NULL, GoiMoiId int NOT NULL,
 FOREIGN KEY(GoiCuId,GoiMoiId) REFERENCES dbo.DongLaiGoi(GoiCuId,GoiMoiId),
 FOREIGN KEY(PhanBoCuId,GoiCuId) REFERENCES dbo.PhanBoNguon(PhanBoId,GoiId),
 FOREIGN KEY(PhanBoMoiId,GoiMoiId) REFERENCES dbo.PhanBoNguon(PhanBoId,GoiId), CHECK(PhanBoCuId<PhanBoMoiId)
);
SET @sql=N'';
SELECT @sql=@sql+N'ALTER TABLE dbo.LanXuLy DROP CONSTRAINT '+QUOTENAME(i.name)+N';' FROM sys.indexes i WHERE i.object_id=OBJECT_ID('dbo.LanXuLy') AND i.is_unique_constraint=1 AND (SELECT COUNT(*) FROM sys.index_columns c WHERE c.object_id=i.object_id AND c.index_id=i.index_id AND c.key_ordinal>0)=1 AND EXISTS(SELECT 1 FROM sys.index_columns c JOIN sys.columns col ON col.object_id=c.object_id AND col.column_id=c.column_id WHERE c.object_id=i.object_id AND c.index_id=i.index_id AND col.name='GoiId');
SELECT @sql=@sql+N'ALTER TABLE dbo.LanXuLy DROP CONSTRAINT '+QUOTENAME(name)+N';' FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID('dbo.LanXuLy') AND definition LIKE '%SoLan%'; EXEC sp_executesql @sql;
ALTER TABLE dbo.LanXuLy ADD QuyetDinhId int NULL;
GO
ALTER TABLE dbo.LanXuLy ADD CONSTRAINT CK_Run_Number CHECK(SoLan>0), CONSTRAINT UQ_Run_Number UNIQUE(GoiId,SoLan), CONSTRAINT UQ_Run_Cycle UNIQUE(GoiId,ChuTrinhId),
 CONSTRAINT FK_Run_Preparation FOREIGN KEY(QuyetDinhId,GoiId) REFERENCES dbo.ChuanBiXuLyLai(QuyetDinhId,GoiId);
CREATE UNIQUE INDEX UX_Run_Decision ON dbo.LanXuLy(QuyetDinhId) WHERE QuyetDinhId IS NOT NULL;
DECLARE @sql nvarchar(max)=N'';
SELECT @sql=@sql+N'ALTER TABLE dbo.LuotGiaoGoi DROP CONSTRAINT '+QUOTENAME(i.name)+N';' FROM sys.indexes i WHERE i.object_id=OBJECT_ID('dbo.LuotGiaoGoi') AND i.is_unique_constraint=1 AND (SELECT COUNT(*) FROM sys.index_columns c WHERE c.object_id=i.object_id AND c.index_id=i.index_id AND c.key_ordinal>0)=1 AND EXISTS(SELECT 1 FROM sys.index_columns c JOIN sys.columns col ON col.object_id=c.object_id AND col.column_id=c.column_id WHERE c.object_id=i.object_id AND c.index_id=i.index_id AND col.name='GoiId'); EXEC sp_executesql @sql;
ALTER TABLE dbo.LuotGiaoGoi ADD CONSTRAINT UQ_Delivery_Run UNIQUE(GoiId,LanXuLyId);
ALTER TABLE dbo.LuuGiuGoi ADD LanXuLyId int NULL;
GO
UPDATE k SET LanXuLyId=l.LanXuLyId FROM dbo.LuuGiuGoi k JOIN dbo.LanXuLy l ON l.GoiId=k.GoiId;
ALTER TABLE dbo.LuuGiuGoi ADD CONSTRAINT FK_Keeping_Run FOREIGN KEY(LanXuLyId,GoiId) REFERENCES dbo.LanXuLy(LanXuLyId,GoiId);
GRANT SELECT,INSERT ON OBJECT::dbo.ChuanBiXuLyLai TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.DongLaiGoi TO et3290_runtime;
GRANT SELECT,INSERT ON OBJECT::dbo.PhanBoKeThua TO et3290_runtime;
GRANT UPDATE(TrangThaiGO) ON OBJECT::dbo.Goi TO et3290_runtime;
