"""Adapter máy/mẻ dùng cùng đơn vị giao dịch SQL."""
from contextlib import contextmanager
import json
from et3290.storage.packaging import PackagingRepository


class CycleRepository(PackagingRepository):
    def has_assessment(self,cycle):return self.one('SELECT TOP (1) DanhGiaId FROM dbo.DanhGiaChatLuong WHERE ChuTrinhId=?',cycle) is not None

    def machines(self):
        return self.all('''SELECT m.*,b.* FROM dbo.May m JOIN dbo.BanTrangThaiMay b ON b.BanMayId=m.BanHienHanhId ORDER BY m.MayId''')

    def machine(self,identifier,lock=False):
        hint=' WITH (UPDLOCK,HOLDLOCK)' if lock else ''
        m=self.one(f'SELECT * FROM dbo.May{hint} WHERE MayId=?',identifier)
        if m:m['content']=self.one('SELECT * FROM dbo.BanTrangThaiMay WHERE BanMayId=?',m['BanHienHanhId'])
        return m

    def save_machine(self,identifier,code,data,actor):
        if identifier is None:identifier=self.one('INSERT dbo.May(MaMay) OUTPUT inserted.MayId VALUES (?)',code)['MayId']
        m=self.machine(identifier);b=m['content']
        current=self.one('''INSERT dbo.BanTrangThaiMay(MayId,SoBan,BanTruocId,TenMay,ThongTin,TrangThaiMY,CanCu,NguoiChiuTrachNhiem,MocThucTe,NguoiGhiId)
          OUTPUT inserted.BanMayId VALUES (?,?,?,?,?,?,?,?,CONVERT(datetimeoffset(0),?),?)''',identifier,b['SoBan']+1 if b else 1,b['BanMayId'] if b else None,data['name'],data['info'],data['state'],data['basis'],data['responsible'],data['at'],actor)['BanMayId']
        self.execute('UPDATE dbo.May SET BanHienHanhId=? WHERE MayId=?',current,identifier)
        return identifier

    def machine_history(self,identifier):return self.all('SELECT * FROM dbo.BanTrangThaiMay WHERE MayId=? ORDER BY SoBan',identifier)

    def active_reprocessing(self,package):return self.one("SELECT * FROM dbo.QuyetDinhXuLyLai WHERE GoiId=? AND TrangThaiQD='QD-01'",package)
    def latest_run(self,package):return self.one('SELECT TOP (1) * FROM dbo.LanXuLy WHERE GoiId=? ORDER BY SoLan DESC',package)
    def preparation(self,package,decision=None):
        if decision:return self.one('SELECT * FROM dbo.ChuanBiXuLyLai WHERE GoiId=? AND QuyetDinhId=?',package,decision)
        return self.one('SELECT TOP (1) c.* FROM dbo.ChuanBiXuLyLai c WHERE c.GoiId=? AND NOT EXISTS(SELECT 1 FROM dbo.LanXuLy l WHERE l.QuyetDinhId=c.QuyetDinhId) ORDER BY c.ChuanBiId DESC',package)
    def chain(self,package):
        return self.all("""WITH ancestors AS (SELECT GoiId FROM dbo.Goi WHERE GoiId=? UNION ALL SELECT d.GoiCuId FROM dbo.DongLaiGoi d JOIN ancestors a ON d.GoiMoiId=a.GoiId),
          root AS (SELECT MIN(GoiId) id FROM ancestors), family AS (SELECT id GoiId FROM root UNION ALL SELECT d.GoiMoiId FROM dbo.DongLaiGoi d JOIN family f ON d.GoiCuId=f.GoiId)
          SELECT g.* FROM family f JOIN dbo.Goi g ON g.GoiId=f.GoiId ORDER BY g.GoiId OPTION(MAXRECURSION 100)""",package)
    def outstanding(self,package):
        ids=[g['GoiId'] for g in self.chain(package)]
        if not ids:return None
        marks=','.join('?' for _ in ids)
        return self.one(f'SELECT TOP (1) e.* FROM dbo.LuotGiaoGoi e WHERE e.GoiId IN ({marks}) AND NOT EXISTS(SELECT 1 FROM dbo.NhanLaiGoi r WHERE r.LuotGiaoId=e.LuotGiaoId) ORDER BY e.LuotGiaoId DESC',*ids)
    def delivery_in_run(self,package,run):return self.one('SELECT * FROM dbo.LuotGiaoGoi WHERE GoiId=? AND LanXuLyId=?',package,run)
    def preparation_issues(self,package,prep):
        if not prep:return ['Chưa có căn cứ chuẩn bị xử lý lại.']
        d=self.one('SELECT * FROM dbo.QuyetDinhXuLyLai WHERE QuyetDinhId=?',prep['QuyetDinhId']);issues=[]
        if not d or d['TrangThaiQD']!='QD-02':issues.append('Quyết định chưa hoàn tất chuẩn bị.')
        if self.outstanding(package):issues.append('Còn lượt thực nhận ở khoa, chưa nhận lại.')
        if d and d['NhanLaiId']:
            r=self.one('SELECT * FROM dbo.NhanLaiGoi WHERE NhanLaiId=?',d['NhanLaiId'])
            if not r or r['SoBan']!=d['SoBanNhanLai']:issues.append('Bản nhận lại đã đổi, cần đối chiếu.')
        return issues
    def package(self,identifier,lock=False):
        hint=' WITH (UPDLOCK,HOLDLOCK)' if lock else ''
        return self.one(f'SELECT * FROM dbo.Goi{hint} WHERE GoiId=?',identifier)

    def candidate_packages(self,departments):
        if not departments:return []
        marks=','.join('?' for _ in departments)
        return self.all(f'''SELECT g.*,p.MaPhieu,p.KhoaId,p.PhienBan PhienBanPhieu FROM dbo.Goi g JOIN dbo.PhieuNhan p ON p.PhieuId=g.PhieuId
          WHERE p.KhoaId IN ({marks}) AND g.TrangThaiGO='GO-01' AND (NOT EXISTS(SELECT 1 FROM dbo.LanXuLy l WHERE l.GoiId=g.GoiId) OR EXISTS(SELECT 1 FROM dbo.ChuanBiXuLyLai c WHERE c.GoiId=g.GoiId AND NOT EXISTS(SELECT 1 FROM dbo.LanXuLy l WHERE l.QuyetDinhId=c.QuyetDinhId))) ORDER BY g.GoiId''',*departments)

    def cycle(self,identifier,lock=False):
        hint=' WITH (UPDLOCK,HOLDLOCK)' if lock else ''
        return self.one(f'SELECT * FROM dbo.ChuTrinh{hint} WHERE ChuTrinhId=?',identifier)

    def cycle_packages(self,identifier):
        return self.all('''SELECT l.*,g.PhieuId,g.MaGoi,COALESCE(cb.MocThucTe,g.MocDongGoi) MocDongGoi,p.KhoaId,p.MaPhieu FROM dbo.LanXuLy l
          JOIN dbo.Goi g ON g.GoiId=l.GoiId JOIN dbo.PhieuNhan p ON p.PhieuId=g.PhieuId LEFT JOIN dbo.ChuanBiXuLyLai cb ON cb.QuyetDinhId=l.QuyetDinhId WHERE l.ChuTrinhId=? ORDER BY p.PhieuId,g.GoiId''',identifier)

    def cycles(self,departments):
        if not departments:return []
        marks=','.join('?' for _ in departments)
        return self.all(f'''SELECT c.* FROM dbo.ChuTrinh c WHERE EXISTS(SELECT 1 FROM dbo.LanXuLy l WHERE l.ChuTrinhId=c.ChuTrinhId)
          AND NOT EXISTS(SELECT 1 FROM dbo.LanXuLy l JOIN dbo.Goi g ON g.GoiId=l.GoiId JOIN dbo.PhieuNhan p ON p.PhieuId=g.PhieuId
            WHERE l.ChuTrinhId=c.ChuTrinhId AND p.KhoaId NOT IN ({marks})) ORDER BY c.ChuTrinhId DESC''',*departments)

    def create_cycle(self,machine,packages,actor):
        c=self.one('INSERT dbo.ChuTrinh(MayId,BanMayLucLapId,NguoiLapId) OUTPUT inserted.ChuTrinhId,inserted.MaChuTrinh VALUES (?,?,?)',machine['MayId'],machine['BanHienHanhId'],actor)
        for g in packages:
            old=self.latest_run(g['GoiId']);prep=self.preparation(g['GoiId'])
            self.execute('INSERT dbo.LanXuLy(GoiId,ChuTrinhId,SoLan,QuyetDinhId) VALUES (?,?,?,?)',g['GoiId'],c['ChuTrinhId'],old['SoLan']+1 if old else 1,prep['QuyetDinhId'] if prep else None)
            self.execute('UPDATE dbo.Goi SET LuuGiuHienHanhId=NULL WHERE GoiId=?',g['GoiId'])
        return c

    def content(self,identifier):
        n=self.one('SELECT * FROM dbo.NoiDungChuTrinh WHERE NoiDungChuTrinhId=?',identifier)
        if n:n['results']=self.all('SELECT * FROM dbo.KetQuaGiamSat WHERE NoiDungChuTrinhId=? ORDER BY KetQuaId',identifier)
        return n

    def contents(self,cycle):return self.all('SELECT * FROM dbo.NoiDungChuTrinh WHERE ChuTrinhId=? ORDER BY SoBan',cycle)

    def save_content(self,c,m,data,results,actor,*,promote=True,base_id=None):
        old=self.content(base_id or c['NoiDungHienHanhId'])
        number=self.one('SELECT ISNULL(MAX(SoBan),0)+1 value FROM dbo.NoiDungChuTrinh WHERE ChuTrinhId=?',c['ChuTrinhId'])['value']
        changed=m['BanHienHanhId']!=c['BanMayLucLapId'] or m['content']['TrangThaiMY']!='MY-01'
        n=self.one('''INSERT dbo.NoiDungChuTrinh(ChuTrinhId,MayId,SoBan,BanTruocId,BanMayLucGhiId,CanDoiChieuMay,
          NguoiVanHanh,BatDauThucTe,KetThucThucTe,NhietDo,DonViNhietDo,ThoiGian,DonViThoiGian,BieuDo,CanCu,BatThuong,LyDoSua,NguoiGhiId)
          OUTPUT inserted.NoiDungChuTrinhId VALUES (?,?,?,?,?,?,?,CONVERT(datetimeoffset(0),?),CONVERT(datetimeoffset(0),?),?,?,?,?,?,?,?,?,?)''',
          c['ChuTrinhId'],m['MayId'],number,old['NoiDungChuTrinhId'] if old else None,m['BanHienHanhId'],changed,
          data['operator'],data['start'],data['end'],data['temperature'],data['temperature_unit'],data['duration'],data['duration_unit'],data['chart'],data['basis'],data['abnormal'],data['reason'],actor)['NoiDungChuTrinhId']
        for r in results:self.execute('''INSERT dbo.KetQuaGiamSat(NoiDungChuTrinhId,ChuTrinhId,LanXuLyId,Loai,TrangThaiSH,CanCu,KetQua) VALUES (?,?,?,?,?,?,?)''',n,c['ChuTrinhId'],r['run_id'],r['kind'],r['bio'],r['basis'] or None,r['result'] or None)
        if promote:
            self.execute('UPDATE dbo.ChuTrinh SET NoiDungHienHanhId=?,NoiDungDaGuiId=NULL WHERE ChuTrinhId=?',n,c['ChuTrinhId'])
            self.execute("UPDATE dbo.LanXuLy SET TrangThaiLX='LX-01' WHERE ChuTrinhId=?",c['ChuTrinhId'])
        return n

    def submit(self,cycle):
        self.execute('UPDATE dbo.ChuTrinh SET NoiDungDaGuiId=NoiDungHienHanhId WHERE ChuTrinhId=?',cycle)
        self.execute("UPDATE dbo.LanXuLy SET TrangThaiLX='LX-02' WHERE ChuTrinhId=?",cycle)

    def cycle_command(self,identifier):return self.one('SELECT * FROM dbo.KetQuaLenhMeXuLy WHERE MaLenh=?',identifier)

    def save_cycle_command(self,identifier,actor,action,digest,result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'ME_XU_LY')",identifier)
        self.execute('''INSERT dbo.KetQuaLenhMeXuLy(MaLenh,MayId,ChuTrinhId,NguoiThucHienId,LoaiLenh,DauNoiDung,KetQua) VALUES (?,?,?,?,?,?,?)''',identifier,result.get('machine_id'),result.get('cycle_id'),actor,action,digest,json.dumps(result,ensure_ascii=False))


class CycleStorage:
    def __init__(self,storage):self.storage=storage
    @contextmanager
    def read(self):
        with self.storage.read() as repo:
            # Đọc hiển thị; mọi điều kiện ghi vẫn kiểm lại trong SERIALIZABLE.
            repo.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED;')
            yield CycleRepository(repo.connection)
    @contextmanager
    def write(self):
        with self.storage.write() as repo:yield CycleRepository(repo.connection)
