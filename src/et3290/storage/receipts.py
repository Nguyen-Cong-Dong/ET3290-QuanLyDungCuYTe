import json

from et3290.storage.repository import Repository


class ReceiptRepository(Repository):
    """SQL chỉ ở adapter lưu trữ; nghiệp vụ không nhận connection hoặc câu SQL."""

    def account(self, account_id, *, lock=False):
        hint = " WITH (UPDLOCK,HOLDLOCK)" if lock else ""
        return self.one(f"SELECT * FROM dbo.TaiKhoan{hint} WHERE TaiKhoanId=?", account_id)

    def account_by_name(self, name):
        return self.one("SELECT * FROM dbo.TaiKhoan WHERE TenDangNhap=?", name)

    def grants(self, account_id):
        return self.all("SELECT * FROM dbo.PhanCongQuyen WHERE TaiKhoanId=? AND MocThuHoi IS NULL", account_id)

    def grant_options(self):
        return self.all("SELECT * FROM dbo.ThaoTacVaiTro ORDER BY VaiTro,MaThaoTac")

    def rehash(self, account_id, version, digest):
        return self.execute("UPDATE dbo.TaiKhoan SET MatKhauHash=? WHERE TaiKhoanId=? AND PhienBan=? AND ConSuDung=1", digest, account_id, version)

    def accounts(self):
        return self.all("SELECT TaiKhoanId,TenDangNhap,TenHienThi,KhoaCongTacId,ConSuDung,PhienBan FROM dbo.TaiKhoan ORDER BY TaiKhoanId")

    def departments(self):
        return self.all("SELECT * FROM dbo.Khoa ORDER BY MaKhoa")

    def types(self):
        return self.all("SELECT * FROM dbo.LoaiDoiTuongNhan ORDER BY MaLoai")

    def definitions(self):
        return self.all("SELECT p.*,l.TenLoai FROM dbo.PhienBanDinhMuc p JOIN dbo.LoaiDoiTuongNhan l ON l.LoaiId=p.LoaiBoId ORDER BY p.LoaiBoId,p.SoPhienBan")

    def definition(self, definition_id):
        header = self.one("SELECT * FROM dbo.PhienBanDinhMuc WHERE DinhMucId=?", definition_id)
        if header:
            header["components"] = self.all("SELECT t.*,t.TenLoaiLucLap TenLoai FROM dbo.ThanhPhanDinhMuc t WHERE DinhMucId=? ORDER BY LoaiDungCuId", definition_id)
        return header

    def current_definition(self, type_id):
        row = self.one("SELECT TOP 1 DinhMucId FROM dbo.PhienBanDinhMuc WHERE LoaiBoId=? AND ConHieuLuc=1 ORDER BY SoPhienBan DESC", type_id)
        return self.definition(row["DinhMucId"]) if row else None

    def admin_history(self,actions):
        if not actions:return []
        placeholders=','.join('?' for _ in actions)
        return self.all(f"SELECT TOP 200 h.*,t.TenHienThi FROM dbo.LichSuQuanTri h JOIN dbo.TaiKhoan t ON t.TaiKhoanId=h.TaiKhoanId WHERE h.LoaiThaoTac IN ({placeholders}) ORDER BY LichSuId DESC",*actions)

    def audit_admin(self, actor, action, target, description):
        self.execute("INSERT dbo.LichSuQuanTri(TaiKhoanId,LoaiThaoTac,DoiTuong,NoiDung) VALUES (?,?,?,?)", actor, action, str(target), description)

    def create_account(self, name, display, digest, department, active):
        return self.one("""INSERT dbo.TaiKhoan(TenDangNhap,TenHienThi,MatKhauHash,KhoaCongTacId,ConSuDung)
          OUTPUT inserted.TaiKhoanId VALUES (?,?,?,?,?)""", name, display, digest, department,active)["TaiKhoanId"]

    def update_account(self, account_id, version, display, department, enabled):
        return self.execute("UPDATE dbo.TaiKhoan SET TenHienThi=?,KhoaCongTacId=?,ConSuDung=? WHERE TaiKhoanId=? AND PhienBan=?", display, department, enabled, account_id, version)

    def assign_grant(self, target, role, action, scope, department, actor, basis):
        self.execute("""INSERT dbo.PhanCongQuyen(TaiKhoanId,VaiTro,MaThaoTac,LoaiPhamVi,KhoaId,NguoiCapId,CanCuPhanCong)
          VALUES (?,?,?,?,?,?,?)""", target, role, action, scope, department, actor, basis)
        self.execute("UPDATE dbo.TaiKhoan SET TenHienThi=TenHienThi WHERE TaiKhoanId=?", target)

    def revoke_grant(self, grant_id, actor):
        row = self.one("SELECT TaiKhoanId FROM dbo.PhanCongQuyen WHERE PhanCongId=? AND MocThuHoi IS NULL", grant_id)
        if row:
            self.execute("UPDATE dbo.PhanCongQuyen SET MocThuHoi=SYSDATETIMEOFFSET(),NguoiThuHoiId=? WHERE PhanCongId=? AND MocThuHoi IS NULL", actor, grant_id)
            self.execute("UPDATE dbo.TaiKhoan SET TenHienThi=TenHienThi WHERE TaiKhoanId=?", row["TaiKhoanId"])

    def save_department(self, identifier, version, code, name, active):
        if identifier is None:
            return self.one("INSERT dbo.Khoa(MaKhoa,TenKhoa,ConSuDung) OUTPUT inserted.KhoaId VALUES (?,?,?)", code, name, active)["KhoaId"]
        return self.execute("UPDATE dbo.Khoa SET MaKhoa=?,TenKhoa=?,ConSuDung=? WHERE KhoaId=? AND PhienBan=?", code, name, active, identifier, version)

    def save_type(self, identifier, version, code, name, kind, unit, active):
        if identifier is None:
            return self.one("INSERT dbo.LoaiDoiTuongNhan(MaLoai,TenLoai,PhanLoai,DonVi,ConSuDung) OUTPUT inserted.LoaiId VALUES (?,?,?,?,?)", code, name, kind, unit, active)["LoaiId"]
        # Giữ phân loại/đơn vị khi đã có danh mục; thay nghĩa phải tạo loại mới.
        return self.execute("UPDATE dbo.LoaiDoiTuongNhan SET MaLoai=?,TenLoai=?,ConSuDung=? WHERE LoaiId=? AND PhienBan=? AND PhanLoai=? AND DonVi=?", code, name, active, identifier, version, kind, unit)

    def save_definition(self, type_id, components, actor, basis):
        number = self.one("SELECT ISNULL(MAX(SoPhienBan),0)+1 n FROM dbo.PhienBanDinhMuc WITH (UPDLOCK,HOLDLOCK) WHERE LoaiBoId=?", type_id)["n"]
        self.execute("UPDATE dbo.PhienBanDinhMuc SET ConHieuLuc=0 WHERE LoaiBoId=? AND ConHieuLuc=1", type_id)
        identifier = self.one("INSERT dbo.PhienBanDinhMuc(LoaiBoId,SoPhienBan,ConHieuLuc,CanCu,NguoiLapId) OUTPUT inserted.DinhMucId VALUES (?,?,1,?,?)", type_id, number, basis, actor)["DinhMucId"]
        for item, count in sorted(components.items()):
            self.execute("INSERT dbo.ThanhPhanDinhMuc(DinhMucId,LoaiDungCuId,SoLuong,DonVi,TenLoaiLucLap) SELECT ?,LoaiId,?,'CHIEC',TenLoai FROM dbo.LoaiDoiTuongNhan WHERE LoaiId=?",identifier,count,item)
        return identifier

    def list_receipts(self, departments, code="", state="", start=None, end=None):
        if not departments:
            return []
        placeholders = ",".join("?" for _ in departments)
        return self.all(f"""SELECT p.PhieuId,p.MaPhieu,p.TenKhoaLucLap,p.TrangThaiPN,p.PhienBan,
          CONVERT(nvarchar(40),p.MocTao,127) MocTao,t.TenHienThi
          FROM dbo.PhieuNhan p JOIN dbo.TaiKhoan t ON t.TaiKhoanId=p.NguoiLapId
          WHERE p.KhoaId IN ({placeholders}) AND p.MaPhieu LIKE ? AND (?='' OR p.TrangThaiPN=?)
           AND (? IS NULL OR p.MocTao>=CONVERT(datetimeoffset(0),?))
           AND (? IS NULL OR p.MocTao<CONVERT(datetimeoffset(0),?))
          ORDER BY p.PhieuId DESC""", *departments, "%"+code+"%", state, state, start, start, end, end)

    def receipt(self, receipt_id, *, lock=False):
        hint = " WITH (UPDLOCK,HOLDLOCK)" if lock else ""
        return self.one(f"SELECT * FROM dbo.PhieuNhan{hint} WHERE PhieuId=?", receipt_id)

    def declaration(self, declaration_id):
        row = self.one("SELECT * FROM dbo.BanKeKhai WHERE BanKeKhaiId=?", declaration_id)
        if row:
            row["lines"] = self.all("SELECT d.*,p.ThuTu FROM dbo.DongKeKhai d JOIN dbo.DongPhieuNhan p ON p.DongId=d.DongId WHERE BanKeKhaiId=? ORDER BY p.ThuTu", declaration_id)
        return row

    def create_receipt(self, department, name, actor):
        return self.one("INSERT dbo.PhieuNhan(KhoaId,TenKhoaLucLap,NguoiLapId) OUTPUT inserted.PhieuId VALUES (?,?,?)", department, name, actor)["PhieuId"]

    def save_declaration(self, header, lines, actor, preliminary, note, *, sending=False, preliminary_person=None, preliminary_at=None):
        old = self.declaration(header["BanKeKhaiHienHanhId"]) if header["BanKeKhaiHienHanhId"] else None
        identifier = self.one("""INSERT dbo.BanKeKhai(PhieuId,SoBan,BanTruocId,NguoiLuuId,SoBoKhaiBao,GhiChu,MocGui,NguoiLamSoBo,MocLamSoBo)
          OUTPUT inserted.BanKeKhaiId VALUES (?,?,?,?,?,?,CASE WHEN ?=1 THEN SYSDATETIMEOFFSET() ELSE NULL END,?,CONVERT(datetimeoffset(0),?))""",
          header["PhieuId"], old["SoBan"]+1 if old else 1, old["BanKeKhaiId"] if old else None, actor, preliminary, note, sending,preliminary_person,preliminary_at)["BanKeKhaiId"]
        highest = self.one("SELECT ISNULL(MAX(ThuTu),0) n FROM dbo.DongPhieuNhan WHERE PhieuId=?", header["PhieuId"])["n"]
        types = {t["LoaiId"]:t for t in self.types()}
        for line in lines:
            line_id = line.line_id
            if line_id is None:
                highest += 1
                line_id = self.one("INSERT dbo.DongPhieuNhan(PhieuId,ThuTu) OUTPUT inserted.DongId VALUES (?,?)", header["PhieuId"], highest)["DongId"]
            item = types.get(line.type_id)
            definition = self.current_definition(line.type_id) if item and item["PhanLoai"] == "BO" else None
            self.execute("""INSERT dbo.DongKeKhai(BanKeKhaiId,DongId,PhieuId,LoaiId,TenLoaiLucKhai,DonVi,SoLuong,DinhMucLucGuiId,GhiChu)
              VALUES (?,?,?,?,?,?,?,?,?)""", identifier, line_id, header["PhieuId"], line.type_id,
              item["TenLoai"] if item else None, item["DonVi"] if item else None, line.amount,
              definition["DinhMucId"] if definition else None, line.note)
        if sending:
            self.execute("UPDATE dbo.PhieuNhan SET BanKeKhaiHienHanhId=?,BanKeKhaiGuiId=?,MocGui=SYSDATETIMEOFFSET(),TrangThaiPN='PN-02' WHERE PhieuId=?", identifier, identifier, header["PhieuId"])
        else:
            self.execute("UPDATE dbo.PhieuNhan SET BanKeKhaiHienHanhId=? WHERE PhieuId=?", identifier, header["PhieuId"])
        return identifier

    def inspection(self, content_id):
        row = self.one("SELECT n.*,t.TenHienThi NguoiLuuTen FROM dbo.NoiDungNhan n JOIN dbo.TaiKhoan t ON t.TaiKhoanId=n.NguoiLuuId WHERE NoiDungNhanId=?", content_id)
        if row:
            row["lines"] = self.all("""SELECT k.*,CONVERT(nvarchar(40),k.MocThucNhan,127) ReceivedAt
              FROM dbo.KetQuaKiemNhanDong k WHERE NoiDungNhanId=? ORDER BY DongId""", content_id)
            for line in row["lines"]:
                line["sets"] = self.all("SELECT * FROM dbo.BoThucKiem WHERE NoiDungNhanId=? AND DongId=? ORDER BY SoThuTuBo", content_id, line["DongId"])
                for item in line["sets"]:
                    item["components"] = self.all("SELECT LoaiDungCuId,SoLuong,TenLoaiLucKiem FROM dbo.ThanhPhanBoThucKiem WHERE NoiDungNhanId=? AND DongId=? AND SoThuTuBo=?", content_id, line["DongId"], item["SoThuTuBo"])
        return row

    def save_inspection(self, header, lines, states, actor, reason, preliminary, note, *, promote=True):
        old_id = header["NoiDungNhanHienHanhId"]
        number = self.one("SELECT ISNULL(MAX(SoBan),0)+1 n FROM dbo.NoiDungNhan WHERE PhieuId=?", header["PhieuId"])["n"]
        identifier = self.one("""INSERT dbo.NoiDungNhan(PhieuId,SoBan,BanTruocId,BanKeKhaiGuiId,NguoiLuuId,LyDoSua,SoBoDoiChieu,GhiChu)
          OUTPUT inserted.NoiDungNhanId VALUES (?,?,?,?,?,?,?,?)""", header["PhieuId"], number, old_id, header["BanKeKhaiGuiId"], actor, reason or None, preliminary, note)["NoiDungNhanId"]
        declared = {d["DongId"]:d for d in self.declaration(header["BanKeKhaiGuiId"])["lines"]}
        for line, state in zip(lines, states):
            original = declared[line.line_id]
            definition=self.definition(line.definition_id or original["DinhMucLucGuiId"]) if original["DonVi"]=="BO" else None
            component_names={c["LoaiDungCuId"]:c["TenLoai"] for c in definition["components"]} if definition else {}
            self.execute("""INSERT dbo.KetQuaKiemNhanDong(NoiDungNhanId,DongId,PhieuId,TrangThaiDK,SoDem,SoHopLe,SoTra,DonVi,TenLoaiLucNhan,DinhMucApDungId,CanCuDoiDinhMuc,TinhTrang,LyDoTra,MocThucNhan,NguoiGiaoThucTe,NguoiNhanThucTe)
              VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,CONVERT(datetimeoffset(0),?),?,?)""", identifier, line.line_id, header["PhieuId"], state,
              line.counted, line.accepted, line.returned, original["DonVi"], original["TenLoaiLucKhai"],
              line.definition_id or original["DinhMucLucGuiId"], line.definition_reason or None, line.condition or None, line.reason or None,
              line.received_at, line.delivered_by or None, line.received_by or None)
            totals = {}
            for item in line.sets:
                self.execute("INSERT dbo.BoThucKiem VALUES (?,?,?,?,?)", identifier, line.line_id, item.number, item.wrong_spec, item.note or None)
                for component, amount in sorted(item.components.items()):
                    self.execute("INSERT dbo.ThanhPhanBoThucKiem VALUES (?,?,?,?,?,?)", identifier, line.line_id, item.number, component, amount,component_names[component])
                    totals[component] = totals.get(component,0)+amount
            for component, amount in totals.items():
                self.execute("INSERT dbo.ThanhPhanThucKiem VALUES (?,?,?,?,'CHIEC',NULL,?)", identifier, line.line_id, component, amount,component_names[component])
            if line.accepted and line.accepted > 0:
                source = self.one("SELECT NguonId FROM dbo.NguonNhanHopLe WITH (UPDLOCK,HOLDLOCK) WHERE DongId=?", line.line_id)
                if source is None:
                    source = self.one("INSERT dbo.NguonNhanHopLe(DongId) OUTPUT inserted.NguonId VALUES (?)", line.line_id)
                self.execute("INSERT dbo.CanCuNguon VALUES (?,?,?)", source["NguonId"], identifier, line.line_id)
        state = "PN-03" if "DK-01" in states or not any(l.accepted for l in lines) else "PN-04"
        if promote:self.execute("UPDATE dbo.PhieuNhan SET NoiDungNhanHienHanhId=?,TrangThaiPN=? WHERE PhieuId=?", identifier, state, header["PhieuId"])
        return identifier

    def source_count(self, receipt_id):
        return self.one("SELECT COUNT(*) n FROM dbo.NguonNhanHopLe s JOIN dbo.DongPhieuNhan d ON d.DongId=s.DongId WHERE d.PhieuId=?", receipt_id)["n"]

    def signatures(self, content_id):
        return self.all("""SELECT c.*,CONVERT(nvarchar(40),c.MocKyThucTe,127) SignedAt
          FROM dbo.CanCuKyNhan c WHERE c.NoiDungNhanId=? AND NOT EXISTS
          (SELECT 1 FROM dbo.CanCuKyNhan n WHERE n.CanCuTruocId=c.CanCuKyId) ORDER BY CanCuKyId""", content_id)

    def add_signature(self, content_id, side, name, paper, signed_at, actor, previous=None, reason=None):
        return self.one("""INSERT dbo.CanCuKyNhan(NoiDungNhanId,BenKy,TenNguoiKy,ThamChieuGiay,NguoiGhiId,MocKyThucTe,CanCuTruocId,LyDoSua)
          OUTPUT inserted.CanCuKyId VALUES (?,?,?,?,?,CONVERT(datetimeoffset(0),?),?,?)""", content_id, side, name, paper, actor, signed_at,previous,reason)["CanCuKyId"]

    def review_signatures(self, content_id, actor, signature_ids, complete):
        identifier = self.one("INSERT dbo.DoiChieuKyNhan(NoiDungNhanId,TrangThaiCK,NguoiDoiChieuId) OUTPUT inserted.DoiChieuId VALUES (?,?,?)", content_id, "CK-03" if complete else "CK-02" if signature_ids else "CK-01", actor)["DoiChieuId"]
        for signature in signature_ids:
            self.execute("INSERT dbo.CanCuDaDoiChieuNhan VALUES (?,?,?)", identifier, signature, content_id)
        return identifier

    def finalize(self, header, actor):
        number = self.one("SELECT ISNULL(MAX(SoBan),0)+1 n FROM dbo.BanNhanChinhThuc WHERE PhieuId=?", header["PhieuId"])["n"]
        identifier = self.one("INSERT dbo.BanNhanChinhThuc(PhieuId,NoiDungNhanId,SoBan,NguoiXacNhanId) OUTPUT inserted.BanNhanId VALUES (?,?,?,?)", header["PhieuId"], header["NoiDungNhanHienHanhId"], number, actor)["BanNhanId"]
        self.execute("UPDATE dbo.PhieuNhan SET BanNhanChinhThucId=?,TrangThaiPN='PN-05' WHERE PhieuId=?", identifier, header["PhieuId"])
        return identifier

    def finish_return(self, receipt_id):
        self.execute("UPDATE dbo.PhieuNhan SET TrangThaiPN='PN-06' WHERE PhieuId=?", receipt_id)

    def touch(self, receipt_id):
        self.execute("UPDATE dbo.PhieuNhan SET TenKhoaLucLap=TenKhoaLucLap WHERE PhieuId=?", receipt_id)

    def official(self, official_id):
        return self.one("SELECT * FROM dbo.BanNhanChinhThuc WHERE BanNhanId=?", official_id)

    def pending(self, receipt_id):
        return self.all("SELECT * FROM dbo.DeNghiDinhChinhNhan WHERE PhieuId=? AND TrangThaiDC='DC-01'", receipt_id)

    def audit(self, receipt_id, actor, action, reason, before=None, after=None, declaration=None, official=None):
        self.execute("""INSERT dbo.LichSuThaoTacNhan(PhieuId,TaiKhoanId,LoaiThaoTac,LyDo,NoiDungTruocId,NoiDungSauId,BanKeKhaiId,BanNhanId)
          VALUES (?,?,?,?,?,?,?,?)""", receipt_id, actor, action, reason or None, before, after, declaration, official)

    def history(self, receipt_id):
        return self.all("""SELECT h.*,CONVERT(nvarchar(40),h.MocGhi,127) RecordedAt,t.TenHienThi FROM dbo.LichSuThaoTacNhan h
          JOIN dbo.TaiKhoan t ON t.TaiKhoanId=h.TaiKhoanId WHERE PhieuId=? ORDER BY ThaoTacId DESC""", receipt_id)

    def command(self, command_id):
        return self.one("SELECT * FROM dbo.KetQuaLenhNhan WHERE MaLenh=?", command_id)

    def command_group(self,command_id):
        row=self.one('SELECT Nhom FROM dbo.DinhDanhLenhXuLy WHERE MaLenh=?',command_id)
        return row['Nhom'] if row else None

    def save_command(self, command_id, receipt_id, actor, action, fingerprint, expected, result):
        self.execute("INSERT dbo.DinhDanhLenhXuLy VALUES (?,'TIEP_NHAN')",command_id)
        version = bytes(self.receipt(receipt_id)["PhienBan"])
        self.execute("""INSERT dbo.KetQuaLenhNhan(MaLenh,PhieuId,NguoiThucHienId,LoaiLenh,PhienBanDinhDang,DauNoiDung,PhienBanKyVong,PhienBanDaLuu,KetQua)
          VALUES (?,?,?,?,1,?,?,?,?)""", command_id, receipt_id, actor, action, fingerprint, expected, version,
          json.dumps(result,ensure_ascii=False))

    def reports(self, receipt_id):
        rows=self.all("""SELECT b.*,n.BanNoiDungBienBanId,n.NoiDung FROM dbo.BienBanSaiLechNhan b
          LEFT JOIN dbo.BanNoiDungBienBan n ON n.BanNoiDungBienBanId=b.BanHienHanhId WHERE b.PhieuId=?""", receipt_id)
        for row in rows:row["signatures"]=self.all("SELECT * FROM dbo.CanCuKyBienBan WHERE BienBanId=? AND BanNoiDungBienBanId=?",row["BienBanId"],row["BanHienHanhId"])
        return rows

    def save_report(self, header, actor, data):
        report_id = self.one("""INSERT dbo.BienBanSaiLechNhan(PhieuId,GiaiDoan,DiaDiem,MocPhatHien,NguoiGhiId,DaChuyenDieuDuongTruong,MocChuyenThucTe)
          OUTPUT inserted.BienBanId VALUES (?,?,?,CONVERT(datetimeoffset(0),?),?,?,CONVERT(datetimeoffset(0),?))""", header["PhieuId"], data["stage"], data["place"], data["detected_at"], actor, bool(data["transferred_at"]), data["transferred_at"])["BienBanId"]
        content_id = self.one("INSERT dbo.BanNoiDungBienBan(BienBanId,PhieuId,SoBan,NoiDung,NguoiLuuId) OUTPUT inserted.BanNoiDungBienBanId VALUES (?,?,1,?,?)", report_id, header["PhieuId"], data["description"], actor)["BanNoiDungBienBanId"]
        for line_id in data["line_ids"]:
            result = self.one("SELECT DonVi,SoTra FROM dbo.KetQuaKiemNhanDong WHERE NoiDungNhanId=? AND DongId=?", header["NoiDungNhanHienHanhId"], line_id)
            self.execute("INSERT dbo.DongBienBanNhan VALUES (?,?,?,?,?,?,?)", content_id, line_id, header["PhieuId"], header["NoiDungNhanHienHanhId"], data["description"], result["SoTra"], result["DonVi"])
        self.execute("UPDATE dbo.BienBanSaiLechNhan SET BanHienHanhId=? WHERE BienBanId=?", content_id, report_id)
        for signature in data["signatures"]:
            self.execute("INSERT dbo.CanCuKyBienBan(BienBanId,BanNoiDungBienBanId,BenKy,TenNguoiKy,LaNguoiChungKien,ThamChieuGiay,NguoiGhiId) VALUES (?,?,?,?,?,?,?)", report_id, content_id, signature["side"], signature["name"], signature["witness"], signature["paper"], actor)
        return report_id
