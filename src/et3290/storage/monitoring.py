"""Snapshot đề nghị và quyết định từng lần; bản mẻ gốc không đổi."""
from contextlib import contextmanager
import json
from et3290.storage.handover import HandoverRepository


class MonitoringRepository(HandoverRepository):
    def outline(self,cycle):
        # Chỉ tìm các khóa cha bất biến; không giữ S-lock mẻ/lần trước khi lấy khóa phiếu.
        # Toàn bộ trạng thái và phiên bản được đọc lại sau hàng rào cha.
        header=self.one('SELECT * FROM dbo.ChuTrinh WITH (READCOMMITTED) WHERE ChuTrinhId=?',cycle)
        runs=self.all('''SELECT l.*,g.PhieuId,g.MaGoi,g.MocDongGoi,p.KhoaId,p.MaPhieu
          FROM dbo.LanXuLy l WITH (READCOMMITTED)
          JOIN dbo.Goi g WITH (READCOMMITTED) ON g.GoiId=l.GoiId
          JOIN dbo.PhieuNhan p WITH (READCOMMITTED) ON p.PhieuId=g.PhieuId
          WHERE l.ChuTrinhId=? ORDER BY p.PhieuId,g.GoiId''',cycle)
        return header,runs

    def proposal(self,identifier):
        return self.one('SELECT * FROM dbo.DeNghiSuaGiamSat WHERE DeNghiId=?',identifier)

    def proposals(self,cycle):
        return self.all('SELECT * FROM dbo.DeNghiSuaGiamSat WHERE ChuTrinhId=? ORDER BY DeNghiId',cycle)

    def proposal_version(self,identifier,number):
        return self.one('SELECT * FROM dbo.BanDeNghiSuaGiamSat WHERE DeNghiId=? AND SoBan=?',identifier,number)

    def monitoring_scope(self,identifier,number):
        return self.all('''SELECT p.*,q.Loai,q.CanCu CanCuQuyetDinh,q.DanhGiaMoiId FROM dbo.PhamViSuaGiamSat p
          LEFT JOIN dbo.QuyetDinhSuaGiamSat q ON q.DeNghiId=p.DeNghiId AND q.SoBan=p.SoBan AND q.LanXuLyId=p.LanXuLyId
          WHERE p.DeNghiId=? AND p.SoBan=? ORDER BY p.LanXuLyId''',identifier,number)

    def save_proposal(self,cycle,old,base,content,affected,reason,actor):
        identifier=old['DeNghiId'] if old else self.one('INSERT dbo.DeNghiSuaGiamSat(ChuTrinhId,NguoiLapId) OUTPUT inserted.DeNghiId VALUES (?,?)',cycle,actor)['DeNghiId']
        number=old['SoBan']+1 if old else 1
        self.execute('INSERT dbo.BanDeNghiSuaGiamSat(DeNghiId,SoBan,ChuTrinhId,NoiDungGocId,NoiDungUngVienId,LyDo,NguoiGhiId) VALUES (?,?,?,?,?,?,?)',identifier,number,cycle,base,content,reason,actor)
        for r in affected:
            a=self.assessment(r['LanXuLyId'])
            self.execute('INSERT dbo.PhamViSuaGiamSat VALUES (?,?,?,?,?)',identifier,number,cycle,r['LanXuLyId'],a['DanhGiaId'] if a else None)
        self.execute('UPDATE dbo.DeNghiSuaGiamSat SET SoBan=? WHERE DeNghiId=?',number,identifier)
        return identifier,number

    def decision(self,proposal,run,kind,basis,actor,assessment=None):
        self.execute('''INSERT dbo.QuyetDinhSuaGiamSat(DeNghiId,SoBan,LanXuLyId,DanhGiaMoiId,Loai,CanCu,NguoiQuyetDinhId)
          VALUES (?,?,?,?,?,?,?)''',proposal['DeNghiId'],proposal['SoBan'],run,assessment,kind,basis,actor)
        self.execute('UPDATE dbo.DeNghiSuaGiamSat SET SoBan=SoBan WHERE DeNghiId=?',proposal['DeNghiId'])

    def monitoring_command(self,identifier):return self.one('SELECT * FROM dbo.KetQuaLenhSuaGiamSat WHERE MaLenh=?',identifier)

    def save_monitoring_command(self,identifier,cycle,actor,action,digest,result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'SUA_GIAM_SAT')",identifier)
        self.execute('INSERT dbo.KetQuaLenhSuaGiamSat(MaLenh,ChuTrinhId,NguoiThucHienId,LoaiLenh,DauNoiDung,KetQua) VALUES (?,?,?,?,?,?)',identifier,cycle,actor,action,digest,json.dumps(result,ensure_ascii=False))


class MonitoringStorage:
    def __init__(self,storage):self.storage=storage
    @contextmanager
    def read(self):
        with self.storage.read() as repo:
            repo.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED;')
            yield MonitoringRepository(repo.connection)
    @contextmanager
    def write(self):
        with self.storage.write() as repo:yield MonitoringRepository(repo.connection)
