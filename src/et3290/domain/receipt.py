from dataclasses import asdict, dataclass, field
from datetime import datetime
import hashlib
import json

from et3290.domain.errors import BusinessError


def text(value, label, *, required=False, limit=2000):
    if not isinstance(value, str):
        raise BusinessError(f"{label} không hợp lệ.")
    value = value.strip()
    if len(value) > limit or (required and not value):
        raise BusinessError(f"{label}: cần nhập nội dung hợp lệ, tối đa {limit} ký tự.")
    return value


def quantity(value, label, *, positive=False, optional=False):
    if value is None and optional:
        return None
    if type(value) is not int or not (1 if positive else 0) <= value <= 2147483647:
        raise BusinessError(f"{label} phải là số nguyên {'dương' if positive else 'không âm'} trong miền cho phép.")
    return value


def instant(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError()
        return parsed.isoformat(timespec="seconds")
    except (ValueError, TypeError):
        raise BusinessError("Ngày giờ thực tế phải có múi giờ, ví dụ 2026-11-04T19:00:00+07:00.") from None


@dataclass
class DraftLine:
    type_id: int | None
    amount: int | None
    line_id: int | None = None
    note: str = ""


@dataclass
class SetInspection:
    number: int
    components: dict[int, int | None] = field(default_factory=dict)
    wrong_spec: bool = False
    note: str = ""


@dataclass
class InspectionLine:
    line_id: int
    counted: int | None = None
    accepted: int | None = None
    returned: int | None = None
    reason: str = ""
    condition: str = ""
    received_at: str | None = None
    delivered_by: str = ""
    received_by: str = ""
    sets: list[SetInspection] = field(default_factory=list)
    definition_id: int | None = None
    definition_reason: str = ""


def validate_inspection(line: InspectionLine, unit: str, definition: dict[int, int]):
    values = (line.counted, line.accepted, line.returned)
    if all(v is None for v in values):
        if line.sets:
            raise BusinessError("Dòng chưa kiểm không được mang kết quả từng bộ.")
        return "DK-01"
    for value, label in zip(values, ("Số đếm", "Số hợp lệ", "Số trả")):
        quantity(value, label)
    if line.accepted + line.returned != line.counted:
        raise BusinessError("Phần hợp lệ và phần trả phải bằng số thực kiểm; không ép bằng số khoa kê khai.")
    text(line.reason, "Lý do trả", required=line.returned > 0)
    text(line.condition, "Tình trạng")
    text(line.delivered_by, "Người giao", limit=200)
    text(line.received_by, "Người nhận", limit=200)
    instant(line.received_at)
    if unit == "BO":
        if not definition:
            raise BusinessError("Bộ chưa có căn cứ định mức để đối chiếu.")
        if len(line.sets)!=line.counted or any(number!=index for index,number in enumerate(sorted(s.number for s in line.sets),1)):
            raise BusinessError("Cần kiểm riêng từng bộ, đánh số liên tục trong dòng nhận.")
        good = 0
        for item in line.sets:
            if set(item.components) != set(definition):
                raise BusinessError("Thành phần thực kiểm phải đúng danh sách của căn cứ bộ đang xét.")
            for amount in item.components.values():
                quantity(amount, "Thành phần thực kiểm")
            # Không lấy dư của bộ này bù thiếu cho bộ khác, hoặc tự tạo nguồn chiếc.
            sufficient = all(item.components[k] == v for k, v in definition.items())
            if sufficient and not item.wrong_spec:
                good += 1
            elif not text(item.note or line.reason, "Căn cứ bộ bị trả"):
                raise BusinessError("Bộ thiếu/sai quy cách cần lý do trả.")
        if line.accepted != good or line.returned != line.counted - good:
            raise BusinessError("Bộ thiếu/sai quy cách phải trả nguyên bộ; số nhận/trả chưa khớp kết quả từng bộ.")
    elif line.sets:
        raise BusinessError("Dụng cụ lẻ không có kết quả theo bộ.")
    return "DK-02" if line.returned == 0 and line.accepted else "DK-03" if line.accepted else "DK-04"


def content_fingerprint(value):
    def default(item):
        if hasattr(item, "__dataclass_fields__"):
            return asdict(item)
        if isinstance(item, bytes):
            return item.hex()
        raise TypeError(type(item).__name__)
    encoded = json.dumps(value, default=default, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).digest()
