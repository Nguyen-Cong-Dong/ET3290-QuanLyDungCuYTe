"""SQL cho đính chính nhận và căn cứ phần; dùng các snapshot tiếp nhận hiện có."""
from contextlib import contextmanager
from et3290.storage.packaging import PackagingRepository


class CorrectionRepository(PackagingRepository):
    def server_now(self):return self.one('SELECT SYSDATETIMEOFFSET() value')['value']

    def package(self,identifier,lock=False):
        hint=' WITH (UPDLOCK,HOLDLOCK)' if lock else ''
        return self.one(f'SELECT * FROM dbo.Goi{hint} WHERE GoiId=?',identifier)

    def proposals(self,receipt):
        return self.all('SELECT * FROM dbo.DeNghiDinhChinhNhan WHERE PhieuId=? ORDER BY DeNghiId DESC',receipt)

    def proposal(self,identifier):
        p=self.one('SELECT * FROM dbo.DeNghiDinhChinhNhan WITH (UPDLOCK,HOLDLOCK) WHERE DeNghiId=?',identifier)
        if p:
            p['versions']=self.all('SELECT * FROM dbo.BanDeNghiDinhChinhNhan WHERE DeNghiId=? ORDER BY SoBanDeNghi',identifier)
            p['content']=self.inspection(p['versions'][-1]['NoiDungNhanId']) if p['versions'] else None
            p['affected']=self.all('SELECT * FROM dbo.DongAnhHuongDinhChinhNhan WHERE DeNghiId=? AND SoBanDeNghi=?',identifier,p['SoBanDeNghiHienHanh'])
        return p

    def new_proposal(self,h,actor):
        return self.one("INSERT dbo.DeNghiDinhChinhNhan(PhieuId,BanGocId,TrangThaiDC,NguoiLapId) OUTPUT inserted.DeNghiId VALUES (?,?,'DC-01',?)",h['PhieuId'],h['BanNhanChinhThucId'],actor)['DeNghiId']

    def add_proposal_version(self,h,p,content,affected,reason,actor):
        number=(p['SoBanDeNghiHienHanh'] or 0)+1
        self.execute('INSERT dbo.BanDeNghiDinhChinhNhan VALUES (?,?,?,?,?,DEFAULT,?)',p['DeNghiId'],number,h['PhieuId'],content,actor,reason)
        for line in affected:self.execute('INSERT dbo.DongAnhHuongDinhChinhNhan VALUES (?,?,?,?,?)',p['DeNghiId'],number,line,h['PhieuId'],reason)
        self.execute('UPDATE dbo.DeNghiDinhChinhNhan SET SoBanDeNghiHienHanh=? WHERE DeNghiId=?',number,p['DeNghiId'])

    def close_proposal(self,p,state,reason,actor):
        self.execute('INSERT dbo.KetThucDeNghiNhan(DeNghiId,SoBanDeNghi,TrangThaiDC,LyDo,NguoiKetThucId) VALUES (?,?,?,?,?)',p['DeNghiId'],p['SoBanDeNghiHienHanh'],state,reason,actor)
        self.execute('''UPDATE d SET TrangThaiDC=k.TrangThaiDC,NguoiKetThucId=k.NguoiKetThucId,MocKetThuc=k.MocGhi,LyDoKetThuc=k.LyDo
          FROM dbo.DeNghiDinhChinhNhan d JOIN dbo.KetThucDeNghiNhan k ON k.DeNghiId=d.DeNghiId WHERE d.DeNghiId=?''',p['DeNghiId'])

    def confirm_proposal(self,h,p,actor):
        content=p['content']['NoiDungNhanId']
        number=self.one('SELECT MAX(SoBan)+1 n FROM dbo.BanNhanChinhThuc WHERE PhieuId=?',h['PhieuId'])['n']
        identifier=self.one('''INSERT dbo.BanNhanChinhThuc(PhieuId,NoiDungNhanId,SoBan,BanTruocId,DeNghiId,NguoiXacNhanId)
          OUTPUT inserted.BanNhanId VALUES (?,?,?,?,?,?)''',h['PhieuId'],content,number,h['BanNhanChinhThucId'],p['DeNghiId'],actor)['BanNhanId']
        self.close_proposal(p,'DC-02','Đã xác nhận đúng bản và đối chiếu phụ thuộc.',actor)
        self.execute("UPDATE dbo.PhieuNhan SET NoiDungNhanHienHanhId=?,BanNhanChinhThucId=?,TrangThaiPN='PN-05' WHERE PhieuId=?",content,identifier,h['PhieuId'])
        return identifier

    def dependent_parts(self,receipt):
        return self.all('SELECT * FROM dbo.PhanXuLyNguon WITH (UPDLOCK,HOLDLOCK) WHERE PhieuId=? ORDER BY PhanXuLyNguonId',receipt)

    def conflicts(self,h,content):
        parts=self.dependent_parts(h['PhieuId']);issues=[]
        for line in content['lines']:
            used=sum(p['SoLuong'] for p in parts if p['DongId']==line['DongId'] and p['MocKetThuc'] is None)
            if line['SoHopLe'] is None or used>line['SoHopLe']:issues.append(f"Dòng {line['DongId']}: lượng phần hoạt động {used} vượt lượng hợp lệ đề nghị {line['SoHopLe']}.")
        return issues

    def impact_packages(self,receipt,affected):
        rows=self.all('''SELECT DISTINCT g.GoiId,g.MaGoi,a.DongId FROM dbo.Goi g JOIN dbo.PhanBoNguon a ON a.GoiId=g.GoiId
          WHERE g.PhieuId=? ORDER BY g.GoiId,a.DongId''',receipt)
        return [dict(r,affected=r['DongId'] in affected) for r in rows]

    def add_binding(self,h,p,target,review,basis,actor):
        identifier=self.one('''INSERT dbo.DoiChieuCanCuPhan
          (PhanXuLyNguonId,PhieuId,NguonId,DongId,NoiDungGocId,NoiDungDichId,BanNhanDichId,BanTruocId,DoiChieuCongDoanId,CanCu,NguoiDoiChieuId)
          OUTPUT inserted.DoiChieuCanCuId VALUES (?,?,?,?,?,?,?,?,?,?,?)''',p['PhanXuLyNguonId'],p['PhieuId'],p['NguonId'],p['DongId'],p['NoiDungNhanId'],target['NoiDungNhanId'],target['BanNhanId'],p['CanCuHienHanhId'],review,basis,actor)['DoiChieuCanCuId']
        self.execute('UPDATE dbo.PhanXuLyNguon SET CanCuHienHanhId=? WHERE PhanXuLyNguonId=?',identifier,p['PhanXuLyNguonId'])
        return identifier

    def binding_history(self,part):
        return self.all('SELECT * FROM dbo.DoiChieuCanCuPhan WHERE PhanXuLyNguonId=? ORDER BY DoiChieuCanCuId',part)


class CorrectionStorage:
    def __init__(self,storage):self.storage=storage
    @contextmanager
    def read(self):
        with self.storage.read() as repo:
            repo.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED;')
            yield CorrectionRepository(repo.connection)
    @contextmanager
    def write(self):
        with self.storage.write() as repo:yield CorrectionRepository(repo.connection)
