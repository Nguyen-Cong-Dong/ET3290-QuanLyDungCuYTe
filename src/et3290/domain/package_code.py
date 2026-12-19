import re

from et3290.domain.errors import BusinessError


def package_code(value: str) -> str:
    code = value.strip().upper()
    if not re.fullmatch(r"GO-[1-9][0-9]{0,9}", code) or int(code[3:]) > 2_147_483_647:
        raise BusinessError("Mã gói không hợp lệ. Nhập theo dạng GO-19.")
    return code
