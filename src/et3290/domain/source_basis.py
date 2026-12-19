"""So sánh nội dung dòng có ý nghĩa nghiệp vụ, bỏ ID bản và múi giờ hiển thị."""
from datetime import datetime,timezone
from et3290.domain.receipt import content_fingerprint


def line_key(content,line_id):
    row=next((r for r in content['lines'] if r['DongId']==line_id),None) if content else None
    if row is None:return None
    keys=('SoDem','SoHopLe','SoTra','DonVi','DinhMucApDungId','CanCuDoiDinhMuc','TinhTrang','LyDoTra','NguoiGiaoThucTe','NguoiNhanThucTe')
    values={k:None if row.get(k)=='' else row.get(k) for k in keys}
    at=row.get('MocThucNhan')
    if isinstance(at,str):at=datetime.fromisoformat(at)
    values['at']=at.astimezone(timezone.utc).isoformat() if at else None
    values['preliminary']=content['SoBoDoiChieu']
    values['sets']=[(b['SoThuTuBo'],bool(b['SaiQuyCach']),b.get('GhiChu') or '',sorted((c['LoaiDungCuId'],c['SoLuong']) for c in b['components'])) for b in sorted(row.get('sets',[]),key=lambda b:b['SoThuTuBo'])]
    return content_fingerprint(values)
