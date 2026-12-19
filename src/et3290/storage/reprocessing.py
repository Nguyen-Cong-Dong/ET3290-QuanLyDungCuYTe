from contextlib import contextmanager
import json
from et3290.storage.incidents_returns import IncidentReturnRepository

class ReprocessingRepository(IncidentReturnRepository):
    def decision(self,i):return self.one('SELECT * FROM dbo.QuyetDinhXuLyLai WHERE QuyetDinhId=?',i)
    def reprocessing_stages(self,i):return self.all('SELECT * FROM dbo.CongDoanXuLyLai WHERE QuyetDinhId=? ORDER BY CongDoanId',i)
    def reprocessing_reviews(self,i):return self.all('SELECT * FROM dbo.DoiChieuCongDoanXuLyLai WHERE QuyetDinhId=? ORDER BY DoiChieuId',i)
    def comparisons(self,i):
        rows=self.all('SELECT * FROM dbo.DoiChieuDongLai WHERE QuyetDinhId=? ORDER BY SoBan',i)
        for r in rows:
            r['units']=self.all('SELECT * FROM dbo.LuongDoiChieuDongLai WHERE DoiChieuId=? ORDER BY PhanBoId',r['DoiChieuId'])
            r['counts']=self.all('SELECT * FROM dbo.ThanhPhanDoiChieuDongLai WHERE DoiChieuId=? ORDER BY PhanBoId,LoaiDungCuId',r['DoiChieuId'])
        return rows
    def reprocessing_command(self,i):return self.one('SELECT * FROM dbo.KetQuaLenhXuLyLai WHERE MaLenh=?',i)
    def save_reprocessing_command(self,i,actor,action,digest,result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'XU_LY_LAI')",i)
        self.execute('INSERT dbo.KetQuaLenhXuLyLai(MaLenh,QuyetDinhId,NguoiThucHienId,LoaiLenh,DauNoiDung,KetQua) VALUES (?,?,?,?,?,?)',i,result['decision_id'],actor,action,digest,json.dumps(result,ensure_ascii=False))

class ReprocessingStorage:
    def __init__(self,storage):self.storage=storage
    @contextmanager
    def read(self):
        with self.storage.read() as repo:
            repo.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED;');yield ReprocessingRepository(repo.connection)
    @contextmanager
    def write(self):
        with self.storage.write() as repo:yield ReprocessingRepository(repo.connection)
