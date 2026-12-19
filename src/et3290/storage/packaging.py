"""Lưu trữ đóng gói trên cùng kết nối/giao dịch của ứng dụng."""
from contextlib import contextmanager
import json
from et3290.storage.processing import ProcessingRepository


class PackagingRepository(ProcessingRepository):
    def allocated(self,part_id):
        return self.one("SELECT ISNULL(SUM(CONVERT(bigint,a.SoLuong)),0) n FROM dbo.PhanBoNguon a JOIN dbo.Goi g ON g.GoiId=a.GoiId WHERE g.TrangThaiGO='GO-01' AND a.PhanXuLyNguonId=?",part_id)['n']

    def packages(self,receipt):
        return self.all('SELECT * FROM dbo.Goi WHERE PhieuId=? ORDER BY GoiId',receipt)

    def allocations(self,package):
        rows=self.all('SELECT * FROM dbo.PhanBoNguon WHERE GoiId=? ORDER BY PhanBoId',package)
        for row in rows:
            row['components']=self.all('SELECT * FROM dbo.ThanhPhanGoi WHERE PhanBoId=? ORDER BY LoaiDungCuId',row['PhanBoId'])
            row['review']=self.one('SELECT * FROM dbo.DoiChieuCongDoanNguon WHERE DoiChieuId=?',row['DoiChieuId'])
        return rows

    def source_components(self,part):
        content_id=self.effective_content_id(part)
        line=self.one('SELECT * FROM dbo.KetQuaKiemNhanDong WHERE NoiDungNhanId=? AND DongId=?',content_id,part['DongId'])
        if line['DonVi']=='BO':
            definition=self.definition(line['DinhMucApDungId'])
            components=definition['components'] if definition else []
            return line,[dict(type_id=c['LoaiDungCuId'],name=c['TenLoai'],amount=c['SoLuong']) for c in components]
        declared=self.one('''SELECT d.LoaiId FROM dbo.DongKeKhai d JOIN dbo.NoiDungNhan n ON n.BanKeKhaiGuiId=d.BanKeKhaiId
          WHERE n.NoiDungNhanId=? AND d.DongId=?''',content_id,part['DongId'])
        return line,[dict(type_id=declared['LoaiId'],name=line['TenLoaiLucNhan'],amount=1)]

    def insert_package(self,receipt,data,actor):
        return self.one('''INSERT dbo.Goi(PhieuId,NguoiDongGoi,MocDongGoi,BaoGoi,CanCu,NguoiGhiId)
          OUTPUT inserted.GoiId,inserted.MaGoi VALUES (?,?,CONVERT(datetimeoffset(0),?),?,?,?)''',receipt,data['person'],data['at'],data['wrapping'],data['basis'],actor)

    def add_allocation(self,package,part,review,line,amount,components):
        identifier=self.one('''INSERT dbo.PhanBoNguon(GoiId,PhieuId,PhanXuLyNguonId,NguonId,NoiDungNhanId,DongId,DoiChieuId,SoLuong,DonVi,DinhMucId,TenLoaiLucDong,DoiChieuCanCuPhanId)
          OUTPUT inserted.PhanBoId VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''',package,part['PhieuId'],part['PhanXuLyNguonId'],part['NguonId'],part['NoiDungNhanId'],part['DongId'],review['DoiChieuId'],amount,part['DonVi'],line['DinhMucApDungId'] if part['DonVi']=='BO' else None,line['TenLoaiLucNhan'],part.get('CanCuHienHanhId'))['PhanBoId']
        for c in components:
            self.execute("INSERT dbo.ThanhPhanGoi VALUES (?,?,?,?,'CHIEC')",identifier,c['type_id'],c['amount'],c['name'])

    def packaging_command(self,identifier):return self.one('SELECT * FROM dbo.KetQuaLenhDongGoi WHERE MaLenh=?',identifier)

    def save_packaging_command(self,identifier,receipt,actor,digest,result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'DONG_GOI')",identifier)
        self.execute('INSERT dbo.KetQuaLenhDongGoi(MaLenh,GoiId,PhieuId,NguoiThucHienId,DauNoiDung,KetQua) VALUES (?,?,?,?,?,?)',identifier,result['package_id'],receipt,actor,digest,json.dumps(result,ensure_ascii=False))


class PackagingStorage:
    def __init__(self,storage):self.storage=storage
    @contextmanager
    def read(self):
        with self.storage.read() as repo:yield PackagingRepository(repo.connection)
    @contextmanager
    def write(self):
        with self.storage.write() as repo:yield PackagingRepository(repo.connection)
