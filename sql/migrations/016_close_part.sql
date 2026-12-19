-- Kết thúc phần tạo nhầm; giữ dòng nguồn, sự kiện và căn cứ lịch sử.
CREATE TABLE dbo.KetThucPhanNguon (
 PhanXuLyNguonId int PRIMARY KEY,
 PhieuId int NOT NULL,
 LyDo nvarchar(2000) NOT NULL CHECK(LEN(LTRIM(RTRIM(LyDo)))>0),
 NguoiKetThucId int NOT NULL REFERENCES dbo.TaiKhoan(TaiKhoanId),
 MocGhi datetimeoffset(0) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
 FOREIGN KEY(PhanXuLyNguonId,PhieuId) REFERENCES dbo.PhanXuLyNguon(PhanXuLyNguonId,PhieuId)
);
DECLARE @constraint sysname;
SELECT @constraint=name FROM sys.check_constraints
 WHERE parent_object_id=OBJECT_ID(N'dbo.KetQuaLenhCongDoan') AND definition LIKE N'%LoaiLenh%';
IF @constraint IS NOT NULL
BEGIN
 DECLARE @statement nvarchar(max)=N'ALTER TABLE dbo.KetQuaLenhCongDoan DROP CONSTRAINT '+QUOTENAME(@constraint);
 EXEC sys.sp_executesql @statement;
END;
ALTER TABLE dbo.KetQuaLenhCongDoan ADD CONSTRAINT CK_LenhCongDoan_Loai
 CHECK(LoaiLenh IN ('TAO_PHAN','GHI_CONG_DOAN','DOI_CHIEU','KET_THUC_PHAN'));
GRANT SELECT,INSERT ON OBJECT::dbo.KetThucPhanNguon TO et3290_runtime;
