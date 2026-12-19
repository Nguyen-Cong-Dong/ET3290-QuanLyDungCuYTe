"""Các phần sự cố/nhận lại bất biến, cùng giao dịch với nhật ký lệnh."""
from contextlib import contextmanager
import json
from et3290.storage.handover_corrections import HandoverCorrectionRepository

class IncidentReturnRepository(HandoverCorrectionRepository):
    def incident(self,i):return self.one('SELECT * FROM dbo.HoSoSuCo WHERE SuCoId=?',i)
    def incident_history(self,i):return self.all('SELECT * FROM dbo.NoiDungSuCo WHERE SuCoId=? ORDER BY MocGhi,Phan,SoBan',i)
    def returned(self,i):
        r=self.one('SELECT * FROM dbo.NhanLaiGoi WHERE NhanLaiId=?',i)
        if r:
            r['content']=self.one('SELECT * FROM dbo.BanThongTinNhanLai WHERE NhanLaiId=? AND SoBan=?',i,r['SoBan'])
            r['units']=self.all('SELECT * FROM dbo.LuongNhanLai WHERE NhanLaiId=? AND SoBan=? ORDER BY PhanBoId',i,r['SoBan'])
            r['counts']=self.all('SELECT * FROM dbo.ThanhPhanNhanLai WHERE NhanLaiId=? AND SoBan=? ORDER BY PhanBoId,LoaiDungCuId',i,r['SoBan'])
            r['confirmation']=self.one('SELECT * FROM dbo.XacNhanNhanLai WHERE NhanLaiId=? AND SoBan=?',i,r['SoBan'])
        return r
    def return_for_event(self,i):return self.one('SELECT * FROM dbo.NhanLaiGoi WHERE LuotGiaoId=?',i)
    def append_return(self,h,d,actor):
        number=(h['SoBan'] or 0)+1
        self.execute('''INSERT dbo.BanThongTinNhanLai(NhanLaiId,SoBan,NguoiGiao,NguoiNhan,MocThucTe,BaoGoi,DaMo,ViTri,ThanhPhan,ChenhLech,CanCu,LyDo,NguoiGhiId)
          VALUES (?,?,?,?,CONVERT(datetimeoffset(0),?),?,?,?,?,?,?,?,?)''',h['NhanLaiId'],number,d['giver'],d['receiver'],d['at'],d['wrapping'],d['opened'],d['location'],d['components'],d['difference'],d['basis'],d['reason'],actor)
        for row in d['units']:
            self.execute('INSERT dbo.LuongNhanLai VALUES (?,?,?,?,?)',h['NhanLaiId'],number,h['GoiId'],row['allocation_id'],row['amount'])
        for row in d['counts']:
            self.execute('INSERT dbo.ThanhPhanNhanLai VALUES (?,?,?,?,?,?)',h['NhanLaiId'],number,h['GoiId'],row['allocation_id'],row['type_id'],row['amount'])
        self.execute('UPDATE dbo.NhanLaiGoi SET SoBan=? WHERE NhanLaiId=?',number,h['NhanLaiId'])
        p=self.package(h['GoiId'])
        self.save_keeping(p,dict(location=d['location'],position='KSNK',wrapping=d['wrapping'],expires=None,expiry_basis='',responsible=d['receiver'],at=d['at'],note='Nhận lại thực tế; chờ đối chiếu/xử lý lại. '+d['difference'],reason=d['reason']),actor)
        return number
    def incident_return_command(self,i):return self.one('SELECT * FROM dbo.KetQuaLenhSuCoNhanLai WHERE MaLenh=?',i)
    def save_incident_return_command(self,i,receipt,actor,action,digest,result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'SU_CO_NHAN_LAI')",i)
        self.execute('INSERT dbo.KetQuaLenhSuCoNhanLai(MaLenh,PhieuId,SuCoId,NhanLaiId,LoaiLenh,NguoiThucHienId,DauNoiDung,KetQua) VALUES (?,?,?,?,?,?,?,?)',i,receipt,result.get('incident_id'),result.get('return_id'),action,actor,digest,json.dumps(result,ensure_ascii=False))

class IncidentReturnStorage:
    def __init__(self,storage):self.storage=storage
    @contextmanager
    def read(self):
        with self.storage.read() as repo:
            repo.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED;');yield IncidentReturnRepository(repo.connection)
    @contextmanager
    def write(self):
        with self.storage.write() as repo:yield IncidentReturnRepository(repo.connection)
