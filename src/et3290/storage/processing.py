"""Adapter công đoạn dùng cùng đơn vị giao dịch SQL hiện có."""
from contextlib import contextmanager
import json
from et3290.storage.receipts import ReceiptRepository
from et3290.domain.source_basis import line_key


class ProcessingRepository(ReceiptRepository):
    def effective_content_id(self,part):
        binding=self.one('SELECT NoiDungDichId FROM dbo.DoiChieuCanCuPhan WHERE DoiChieuCanCuId=? AND PhanXuLyNguonId=?',part.get('CanCuHienHanhId'),part['PhanXuLyNguonId']) if part.get('CanCuHienHanhId') else None
        return binding['NoiDungDichId'] if binding else part['NoiDungNhanId']

    def source_basis_current(self,header,part):
        official=self.official(header['BanNhanChinhThucId']) if header['BanNhanChinhThucId'] else None
        if not official or official['NoiDungNhanId']!=header['NoiDungNhanHienHanhId']:return False
        content=self.effective_content_id(part)
        if content==official['NoiDungNhanId']:return True
        return line_key(self.inspection(content),part['DongId'])==line_key(self.inspection(official['NoiDungNhanId']),part['DongId'])

    def part_allocations(self,part):
        rows=self.all("SELECT a.* FROM dbo.PhanBoNguon a JOIN dbo.Goi g ON g.GoiId=a.GoiId WHERE a.PhanXuLyNguonId=? AND g.TrangThaiGO='GO-01' ORDER BY a.PhanBoId",part)
        for row in rows:row['components']=self.all('SELECT * FROM dbo.ThanhPhanGoi WHERE PhanBoId=?',row['PhanBoId'])
        return rows

    def binding_command(self,command):return self.one('SELECT * FROM dbo.KetQuaLenhCanCuNguon WHERE MaLenh=?',command)

    def save_binding_command(self,command,receipt,part,actor,digest,result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'CAN_CU_NGUON')",command)
        self.execute('INSERT dbo.KetQuaLenhCanCuNguon(MaLenh,PhieuId,PhanXuLyNguonId,NguoiThucHienId,DauNoiDung,KetQua) VALUES (?,?,?,?,?,?)',command,receipt,part,actor,digest,json.dumps(result,ensure_ascii=False))

    def sources(self,receipt_id,content_id):
        return self.all('''SELECT s.NguonId,k.*,d.ThuTu FROM dbo.NguonNhanHopLe s
          JOIN dbo.KetQuaKiemNhanDong k ON k.DongId=s.DongId
          JOIN dbo.DongPhieuNhan d ON d.DongId=s.DongId
          WHERE d.PhieuId=? AND k.NoiDungNhanId=? AND k.SoHopLe>0 ORDER BY d.ThuTu''',receipt_id,content_id)

    def source(self,source_id,content_id):
        return self.one('''SELECT s.NguonId,k.* FROM dbo.NguonNhanHopLe s WITH (UPDLOCK,HOLDLOCK)
          JOIN dbo.KetQuaKiemNhanDong k ON k.DongId=s.DongId
          WHERE s.NguonId=? AND k.NoiDungNhanId=?''',source_id,content_id)

    def parts(self,receipt_id):
        return self.all('SELECT * FROM dbo.PhanXuLyNguon WHERE PhieuId=? ORDER BY NguonId,SoPhan',receipt_id)

    def part(self,identifier,*,lock=True):
        hint=' WITH (UPDLOCK,HOLDLOCK)' if lock else ''
        return self.one(f'SELECT * FROM dbo.PhanXuLyNguon{hint} WHERE PhanXuLyNguonId=?',identifier)

    def create_part(self,h,s,amount,actor):
        number=self.one('SELECT ISNULL(MAX(SoPhan),0)+1 n FROM dbo.PhanXuLyNguon WHERE NguonId=?',s['NguonId'])['n']
        return self.one('''INSERT dbo.PhanXuLyNguon(NguonId,NoiDungNhanId,DongId,PhieuId,SoPhan,SoLuong,DonVi,NguoiLapId)
          OUTPUT inserted.PhanXuLyNguonId VALUES (?,?,?,?,?,?,?,?)''',s['NguonId'],s['NoiDungNhanId'],s['DongId'],h['PhieuId'],number,amount,s['DonVi'],actor)['PhanXuLyNguonId']

    def closure(self,part_id):
        return self.one('SELECT * FROM dbo.KetThucPhanNguon WHERE PhanXuLyNguonId=?',part_id)

    def has_part_dependencies(self,part_id):
        return self.one('SELECT TOP (1) PhanBoId FROM dbo.PhanBoNguon WHERE PhanXuLyNguonId=?',part_id) is not None

    def close_part(self,part,reason,actor):
        self.one('''INSERT dbo.KetThucPhanNguon(PhanXuLyNguonId,PhieuId,LyDo,NguoiKetThucId)
          OUTPUT inserted.MocGhi VALUES (?,?,?,?)''',part['PhanXuLyNguonId'],part['PhieuId'],reason,actor)
        self.execute('''UPDATE p SET MocKetThuc=k.MocGhi,LyDoKetThuc=k.LyDo FROM dbo.PhanXuLyNguon p
          JOIN dbo.KetThucPhanNguon k ON k.PhanXuLyNguonId=p.PhanXuLyNguonId WHERE p.PhanXuLyNguonId=?''',part['PhanXuLyNguonId'])

    def allocated_parts(self,source_id):
        return self.one('SELECT ISNULL(SUM(CONVERT(bigint,SoLuong)),0) n FROM dbo.PhanXuLyNguon WHERE NguonId=? AND MocKetThuc IS NULL',source_id)['n']

    def events(self,part_id):
        return self.all('SELECT * FROM dbo.GhiCongDoanNguon WHERE PhanXuLyNguonId=? ORDER BY CongDoanId',part_id)

    def add_event(self,part,kind,data,actor):
        rows=[r for r in self.events(part['PhanXuLyNguonId']) if r['LoaiCongDoan']==kind]
        old=rows[-1] if rows else None
        return self.one('''INSERT dbo.GhiCongDoanNguon
          (PhanXuLyNguonId,LoaiCongDoan,SoBan,BanTruocId,NguoiThucHien,BatDauThucTe,KetThucThucTe,KetQua,CanCu,DiemThieu,LyDoSua,NguoiGhiId)
          OUTPUT inserted.CongDoanId VALUES (?,?,?,?,?,CONVERT(datetimeoffset(0),?),CONVERT(datetimeoffset(0),?),?,?,?,?,?)''',
          part['PhanXuLyNguonId'],kind,(old['SoBan']+1) if old else 1,old['CongDoanId'] if old else None,
          data['person'],data['start'],data['end'],data['result'],data['basis'],data['missing'],data['reason'],actor)['CongDoanId']

    def touch_part(self,part_id):
        self.execute('UPDATE dbo.PhanXuLyNguon SET SoLuong=SoLuong WHERE PhanXuLyNguonId=?',part_id)

    def reviews(self,part_id):
        return self.all('SELECT * FROM dbo.DoiChieuCongDoanNguon WHERE PhanXuLyNguonId=? ORDER BY DoiChieuId',part_id)

    def add_review(self,part,events,basis,actor):
        return self.one('''INSERT dbo.DoiChieuCongDoanNguon
          (PhanXuLyNguonId,NoiDungNhanId,LamSachId,KhuKhuanId,LamKhoId,CanCu,NguoiDoiChieuId)
          OUTPUT inserted.DoiChieuId VALUES (?,?,?,?,?,?,?)''',part['PhanXuLyNguonId'],part['NoiDungNhanId'],
          *(events[k]['CongDoanId'] for k in ('LAM_SACH','KHU_KHUAN','LAM_KHO')),basis,actor)['DoiChieuId']

    def affected(self,receipt_id,line_id):
        return self.all('''SELECT d.DeNghiId FROM dbo.DeNghiDinhChinhNhan d
          LEFT JOIN dbo.DongAnhHuongDinhChinhNhan a ON a.DeNghiId=d.DeNghiId AND a.SoBanDeNghi=d.SoBanDeNghiHienHanh
          WHERE d.PhieuId=? AND d.TrangThaiDC='DC-01' AND (a.DongId=? OR a.DongId IS NULL)''',receipt_id,line_id)

    def processing_command(self,command_id):
        return self.one('SELECT * FROM dbo.KetQuaLenhCongDoan WHERE MaLenh=?',command_id)

    def command_group(self,command_id):
        row=self.one('SELECT Nhom FROM dbo.DinhDanhLenhXuLy WHERE MaLenh=?',command_id)
        return row['Nhom'] if row else None

    def save_processing_command(self,command_id,receipt,part,actor,action,digest,result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'CONG_DOAN')",command_id)
        self.execute('INSERT dbo.KetQuaLenhCongDoan(MaLenh,PhieuId,PhanXuLyNguonId,NguoiThucHienId,LoaiLenh,DauNoiDung,KetQua) VALUES (?,?,?,?,?,?,?)',
                     command_id,receipt,part,actor,action,digest,json.dumps(result,ensure_ascii=False))


class ProcessingStorage:
    def __init__(self,storage):self.storage=storage

    @contextmanager
    def read(self):
        with self.storage.read() as repo:yield ProcessingRepository(repo.connection)

    @contextmanager
    def write(self):
        with self.storage.write() as repo:yield ProcessingRepository(repo.connection)
