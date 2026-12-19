from contextlib import contextmanager
import json
from et3290.storage.keeping import KeepingRepository


class HandoverRepository(KeepingRepository):
    def handover(self,identifier,lock=False):
        hint=' WITH (UPDLOCK,HOLDLOCK)' if lock else ''
        return self.one(f'SELECT * FROM dbo.DotBanGiao{hint} WHERE DotId=?',identifier)
    def handover_content(self,identifier):
        n=self.one('SELECT * FROM dbo.NoiDungBanGiao WHERE NoiDungBanGiaoId=?',identifier)
        if n:
            n['results']=self.all('SELECT k.*,g.MaGoi FROM dbo.KetQuaGiao k JOIN dbo.Goi g ON g.GoiId=k.GoiId WHERE NoiDungBanGiaoId=? ORDER BY k.GoiId',identifier)
            n['signatures']=self.all('''SELECT s.* FROM dbo.CanCuKyBanGiao s WHERE NoiDungBanGiaoId=? AND NOT EXISTS
              (SELECT 1 FROM dbo.CanCuKyBanGiao n WHERE n.CanCuTruocId=s.CanCuKyId) ORDER BY CanCuKyId''',identifier)
        return n
    def physical(self,package):return self.one('SELECT TOP (1) * FROM dbo.LuotGiaoGoi WHERE GoiId=? ORDER BY LuotGiaoId DESC',package)
    def create_handover(self,receipt,actor):return self.one('INSERT dbo.DotBanGiao(PhieuId,NguoiLapId) OUTPUT inserted.DotId VALUES (?,?)',receipt,actor)['DotId']
    def save_handover_content(self,h,rows,note,reason,actor,*,promote=True):
        old=self.handover_content(h['NoiDungHienHanhId'])
        number=self.one('SELECT ISNULL(MAX(SoBan),0)+1 value FROM dbo.NoiDungBanGiao WHERE DotId=?',h['DotId'])['value']
        identifier=self.one('''INSERT dbo.NoiDungBanGiao(DotId,SoBan,BanTruocId,GhiChu,LyDoSua,NguoiGhiId)
          OUTPUT inserted.NoiDungBanGiaoId VALUES (?,?,?,?,?,?)''',h['DotId'],number,old['NoiDungBanGiaoId'] if old else None,note,reason,actor)['NoiDungBanGiaoId']
        for r in rows:
            self.execute('''INSERT dbo.KetQuaGiao(NoiDungBanGiaoId,DotId,PhieuId,GoiId,LanXuLyId,LuotGiaoId,TrangThaiBG,NguoiGiao,NguoiNhan,MocThucTe,LyDo)
              VALUES (?,?,?,?,?,?,?,?,?,CONVERT(datetimeoffset(0),?),?)''',identifier,h['DotId'],h['PhieuId'],r['GoiId'],r['LanXuLyId'],r.get('LuotGiaoId'),r['TrangThaiBG'],r['NguoiGiao'],r['NguoiNhan'],r['MocThucTe'],r['LyDo'])
        if promote:self.execute('UPDATE dbo.DotBanGiao SET NoiDungHienHanhId=? WHERE DotId=?',identifier,h['DotId'])
        return identifier
    def receive_package(self,h,row,actor):
        identifier=self.one('''INSERT dbo.LuotGiaoGoi(GoiId,LanXuLyId,PhieuId,DotId,NguoiGiao,NguoiNhan,MocThucTe,NguoiGhiId)
          OUTPUT inserted.LuotGiaoId VALUES (?,?,?,?,?,?,CONVERT(datetimeoffset(0),?),?)''',row['GoiId'],row['LanXuLyId'],h['PhieuId'],h['DotId'],row['NguoiGiao'],row['NguoiNhan'],row['MocThucTe'],actor)['LuotGiaoId']
        assessment=self.assessment(row['LanXuLyId'])
        self.execute('INSERT dbo.CanCuChatLuongLucGiao VALUES (?,?,?)',identifier,row['LanXuLyId'],assessment['DanhGiaId'])
        return identifier
    def save_handover_signature(self,h,n,side,signer,reference,at,previous,reason,actor):
        return self.one('''INSERT dbo.CanCuKyBanGiao(NoiDungBanGiaoId,DotId,BenKy,NguoiKy,ThamChieuGiay,MocKyThucTe,CanCuTruocId,LyDoSua,NguoiGhiId)
          OUTPUT inserted.CanCuKyId VALUES (?,?,?,?,?,CONVERT(datetimeoffset(0),?),?,?,?)''',n['NoiDungBanGiaoId'],h['DotId'],side,signer,reference,at,previous,reason,actor)['CanCuKyId']
    def finalize_handover(self,h,n,giver,receiver,actor):
        identifier=self.one('''INSERT dbo.BanGiaoChinhThuc(DotId,NoiDungBanGiaoId,KyGiaoId,KyNhanId,NguoiXacNhanId)
          OUTPUT inserted.BanChinhThucId VALUES (?,?,?,?,?)''',h['DotId'],n['NoiDungBanGiaoId'],giver,receiver,actor)['BanChinhThucId']
        self.execute('UPDATE dbo.DotBanGiao SET BanChinhThucId=? WHERE DotId=?',identifier,h['DotId']);return identifier
    def handover_command(self,identifier):return self.one('SELECT * FROM dbo.KetQuaLenhBanGiao WHERE MaLenh=?',identifier)
    def save_handover_command(self,identifier,actor,action,digest,result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'BAN_GIAO')",identifier)
        self.execute('INSERT dbo.KetQuaLenhBanGiao(MaLenh,DotId,NguoiThucHienId,LoaiLenh,DauNoiDung,KetQua) VALUES (?,?,?,?,?,?)',identifier,result['handover_id'],actor,action,digest,json.dumps(result,ensure_ascii=False))


class HandoverStorage:
    def __init__(self,storage):self.storage=storage
    @contextmanager
    def read(self):
        with self.storage.read() as repo:
            repo.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED;')
            yield HandoverRepository(repo.connection)
    @contextmanager
    def write(self):
        with self.storage.write() as repo:yield HandoverRepository(repo.connection)
