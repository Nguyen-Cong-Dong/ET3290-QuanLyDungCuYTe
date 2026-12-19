from contextlib import contextmanager
import json
from et3290.storage.handover import HandoverRepository


class HandoverCorrectionRepository(HandoverRepository):
    def outline(self,dot):return self.one('SELECT * FROM dbo.DotBanGiao WITH (READCOMMITTED) WHERE DotId=?',dot)
    def pending_correction(self,dot):return self.one("SELECT * FROM dbo.DeNghiDinhChinhGiao WHERE DotId=? AND TrangThaiDC='DC-01'",dot)
    def proposal(self,identifier):
        p=self.one('SELECT * FROM dbo.DeNghiDinhChinhGiao WHERE DeNghiId=?',identifier)
        if p:
            p['version']=self.one('SELECT * FROM dbo.BanDeNghiDinhChinhGiao WHERE DeNghiId=? AND SoBan=?',identifier,p['SoBan'])
            p['content']=self.handover_content(p['version']['NoiDungId'])
        return p
    def correction_history(self,dot):return self.all('SELECT * FROM dbo.DeNghiDinhChinhGiao WHERE DotId=? ORDER BY DeNghiId',dot)
    def create_proposal(self,h,p,content,reason,actor,affected):
        identifier=p['DeNghiId'] if p else self.one('INSERT dbo.DeNghiDinhChinhGiao(DotId,BanGocId,NguoiLapId) OUTPUT inserted.DeNghiId VALUES (?,?,?)',h['DotId'],h['BanChinhThucId'],actor)['DeNghiId']
        number=p['SoBan']+1 if p else 1
        self.execute('INSERT dbo.BanDeNghiDinhChinhGiao(DeNghiId,SoBan,DotId,NoiDungId,NoiDungThucTeGocId,LyDo,NguoiGhiId) VALUES (?,?,?,?,?,?,?)',identifier,number,h['DotId'],content,h['NoiDungHienHanhId'],reason,actor)
        for package in affected:self.execute('INSERT dbo.PhamViDinhChinhGiao VALUES (?,?,?,?,?)',identifier,number,h['DotId'],package,h['PhieuId'])
        self.execute('UPDATE dbo.DeNghiDinhChinhGiao SET SoBan=? WHERE DeNghiId=?',number,identifier)
        return identifier
    def end_proposal(self,p,state,reason,actor):
        self.execute('INSERT dbo.KetThucDeNghiGiao(DeNghiId,SoBan,TrangThaiDC,CanCu,NguoiGhiId) VALUES (?,?,?,?,?)',p['DeNghiId'],p['SoBan'],state,reason,actor)
        self.execute('UPDATE dbo.DeNghiDinhChinhGiao SET TrangThaiDC=? WHERE DeNghiId=?',state,p['DeNghiId'])
    def effective_event(self,identifier):
        raw=self.one('SELECT * FROM dbo.LuotGiaoGoi WHERE LuotGiaoId=?',identifier)
        if not raw:return None
        correction=self.one('SELECT TOP (1) * FROM dbo.DoiChieuLuotGiao WHERE LuotGiaoId=? ORDER BY DoiChieuId DESC',identifier)
        return {**raw,**({k:correction[k] for k in ('NguoiGiao','NguoiNhan','MocThucTe')} if correction else {}),'DoiChieuHienHanhId':correction['DoiChieuId'] if correction else None}
    def publish(self,h,p,sides,actor):
        previous=self.one('SELECT * FROM dbo.BanGiaoChinhThuc WHERE BanChinhThucId=?',h['BanChinhThucId']);n=p['content']
        identifier=self.one('''INSERT dbo.BanGiaoChinhThuc(DotId,NoiDungBanGiaoId,KyGiaoId,KyNhanId,NguoiXacNhanId,SoBan,BanTruocId,DeNghiId)
          OUTPUT inserted.BanChinhThucId VALUES (?,?,?,?,?,?,?,?)''',h['DotId'],n['NoiDungBanGiaoId'],sides['GIAO_KSNK'],sides['NHAN_KHOA'],actor,previous['SoBan']+1,previous['BanChinhThucId'],p['DeNghiId'])['BanChinhThucId']
        for row in n['results']:
            if row['LuotGiaoId']:
                old=self.effective_event(row['LuotGiaoId'])
                if any(row[k]!=old[k] for k in ('NguoiGiao','NguoiNhan','MocThucTe')):
                    self.execute('''INSERT dbo.DoiChieuLuotGiao(LuotGiaoId,GoiId,LanXuLyId,PhieuId,DotId,BanChinhThucId,BanTruocId,NguoiGiao,NguoiNhan,MocThucTe,CanCu,NguoiGhiId)
                      VALUES (?,?,?,?,?,?,?,?,?,CONVERT(datetimeoffset(0),?),?,?)''',row['LuotGiaoId'],row['GoiId'],row['LanXuLyId'],h['PhieuId'],h['DotId'],identifier,old['DoiChieuHienHanhId'],row['NguoiGiao'],row['NguoiNhan'],row['MocThucTe'].isoformat(),p['version']['LyDo'],actor)
        self.execute('UPDATE dbo.DotBanGiao SET BanChinhThucId=?,NoiDungHienHanhId=? WHERE DotId=?',identifier,n['NoiDungBanGiaoId'],h['DotId'])
        self.end_proposal(p,'DC-02',p['version']['LyDo'],actor);return identifier
    def correction_command(self,identifier):return self.one('SELECT * FROM dbo.KetQuaLenhDinhChinhGiao WHERE MaLenh=?',identifier)
    def save_correction_command(self,identifier,dot,actor,action,digest,result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'DINH_CHINH_GIAO')",identifier)
        self.execute('INSERT dbo.KetQuaLenhDinhChinhGiao(MaLenh,DotId,NguoiThucHienId,LoaiLenh,DauNoiDung,KetQua) VALUES (?,?,?,?,?,?)',identifier,dot,actor,action,digest,json.dumps(result,ensure_ascii=False))


class HandoverCorrectionStorage:
    def __init__(self,storage):self.storage=storage
    @contextmanager
    def read(self):
        with self.storage.read() as repo:
            repo.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED;');yield HandoverCorrectionRepository(repo.connection)
    @contextmanager
    def write(self):
        with self.storage.write() as repo:yield HandoverCorrectionRepository(repo.connection)
