from contextlib import contextmanager
import json
from et3290.storage.quality import QualityRepository


class KeepingRepository(QualityRepository):
    def physical(self,package):return self.one('SELECT TOP (1) * FROM dbo.LuotGiaoGoi WHERE GoiId=? ORDER BY LuotGiaoId DESC',package)
    def physically_returned(self,package):return self.one('SELECT TOP (1) * FROM dbo.NhanLaiGoi WHERE GoiId=? ORDER BY NhanLaiId DESC',package)
    def keeping(self,identifier):return self.one('SELECT * FROM dbo.LuuGiuGoi WHERE LuuGiuId=?',identifier)
    def keeping_history(self,package):return self.all('SELECT * FROM dbo.LuuGiuGoi WHERE GoiId=? ORDER BY SoBan',package)
    def current_run(self,package):return self.one('SELECT TOP (1) * FROM dbo.LanXuLy WHERE GoiId=? ORDER BY LanXuLyId DESC',package)
    def server_now(self):return self.one('SELECT SYSDATETIMEOFFSET() value')['value']
    def save_keeping(self,p,d,actor):
        history=self.keeping_history(p['GoiId']);old=history[-1] if history else None
        identifier=self.one('''INSERT dbo.LuuGiuGoi(LanXuLyId,GoiId,SoBan,BanTruocId,ViTri,TinhTrangViTri,BaoGoi,HanDung,CanCuHan,NguoiThucHien,MocThucTe,GhiChu,LyDoSua,NguoiGhiId)
          OUTPUT inserted.LuuGiuId VALUES (?,?,?,?,?,?,?,CONVERT(datetimeoffset(0),?),?,?,CONVERT(datetimeoffset(0),?),?,?,?)''',(self.current_run(p['GoiId']) or {}).get('LanXuLyId'),p['GoiId'],old['SoBan']+1 if old else 1,old['LuuGiuId'] if old else None,d['location'],d['position'],d['wrapping'],d['expires'],d['expiry_basis'],d['responsible'],d['at'],d['note'],d['reason'],actor)['LuuGiuId']
        self.execute('UPDATE dbo.Goi SET LuuGiuHienHanhId=? WHERE GoiId=?',identifier,p['GoiId'])
        return identifier
    def keeping_command(self,identifier):return self.one('SELECT * FROM dbo.KetQuaLenhLuuGiu WHERE MaLenh=?',identifier)
    def save_keeping_command(self,identifier,package,actor,digest,result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'LUU_GIU')",identifier)
        self.execute('INSERT dbo.KetQuaLenhLuuGiu(MaLenh,GoiId,NguoiThucHienId,DauNoiDung,KetQua) VALUES (?,?,?,?,?)',identifier,package,actor,digest,json.dumps(result,ensure_ascii=False))


class KeepingStorage:
    def __init__(self,storage):self.storage=storage
    @contextmanager
    def read(self):
        with self.storage.read() as repo:
            repo.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED;')
            yield KeepingRepository(repo.connection)
    @contextmanager
    def write(self):
        with self.storage.write() as repo:yield KeepingRepository(repo.connection)
