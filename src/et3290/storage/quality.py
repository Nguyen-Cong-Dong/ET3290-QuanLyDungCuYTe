from contextlib import contextmanager
import json
from et3290.storage.cycles import CycleRepository


class QualityRepository(CycleRepository):
    def pending_handover(self,package):
        return self.all('''SELECT p.DeNghiId FROM dbo.PhamViDinhChinhGiao p JOIN dbo.DeNghiDinhChinhGiao d
          ON d.DeNghiId=p.DeNghiId AND d.SoBan=p.SoBan WHERE p.GoiId=? AND d.TrangThaiDC='DC-01' ''',package)
    def assessment(self,run):return self.one('''SELECT d.* FROM dbo.CanCuChatLuongHienHanh c
      JOIN dbo.DanhGiaChatLuong d ON d.DanhGiaId=c.DanhGiaId WHERE c.LanXuLyId=?''',run)

    def pending_monitoring(self,run):
        return self.all('''SELECT p.DeNghiId,p.SoBan FROM dbo.PhamViSuaGiamSat p
          JOIN dbo.DeNghiSuaGiamSat d ON d.DeNghiId=p.DeNghiId AND d.SoBan=p.SoBan
          WHERE p.LanXuLyId=? AND NOT EXISTS(SELECT 1 FROM dbo.QuyetDinhSuaGiamSat q
            WHERE q.DeNghiId=p.DeNghiId AND q.SoBan=p.SoBan AND q.LanXuLyId=p.LanXuLyId)''',run)

    def save_assessment(self,run,content,decision,actor,results):
        old=self.assessment(run['LanXuLyId'])
        identifier=self.one('''INSERT dbo.DanhGiaChatLuong(LanXuLyId,ChuTrinhId,NoiDungChuTrinhId,KetLuan,CanCu,NguoiXacNhanId,DanhGiaTruocId)
          OUTPUT inserted.DanhGiaId VALUES (?,?,?,?,?,?,?)''',run['LanXuLyId'],run['ChuTrinhId'],content['NoiDungChuTrinhId'],decision['conclusion'],decision['basis'],actor,old['DanhGiaId'] if old else None)['DanhGiaId']
        for r in results:self.execute('INSERT dbo.CanCuDanhGia VALUES (?,?,?,?)',identifier,r['KetQuaId'],content['NoiDungChuTrinhId'],run['ChuTrinhId'])
        self.execute("UPDATE dbo.LanXuLy SET TrangThaiLX='LX-03' WHERE LanXuLyId=?",run['LanXuLyId'])
        if old:self.execute('UPDATE dbo.CanCuChatLuongHienHanh SET DanhGiaId=?,NoiDungChuTrinhId=? WHERE LanXuLyId=?',identifier,content['NoiDungChuTrinhId'],run['LanXuLyId'])
        else:self.execute('INSERT dbo.CanCuChatLuongHienHanh VALUES (?,?,?,?)',run['LanXuLyId'],identifier,content['NoiDungChuTrinhId'],run['ChuTrinhId'])
        return identifier

    def quality_command(self,identifier):return self.one('SELECT * FROM dbo.KetQuaLenhChatLuong WHERE MaLenh=?',identifier)

    def save_quality_command(self,identifier,cycle,actor,digest,result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'CHAT_LUONG')",identifier)
        self.execute('INSERT dbo.KetQuaLenhChatLuong(MaLenh,ChuTrinhId,NguoiThucHienId,DauNoiDung,KetQua) VALUES (?,?,?,?,?)',identifier,cycle,actor,digest,json.dumps(result,ensure_ascii=False))


class QualityStorage:
    def __init__(self,storage):self.storage=storage
    @contextmanager
    def read(self):
        with self.storage.read() as repo:
            repo.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED;')
            yield QualityRepository(repo.connection)
    @contextmanager
    def write(self):
        with self.storage.write() as repo:yield QualityRepository(repo.connection)
