from pathlib import Path

from PySide6.QtGui import QImage, QImageReader
import zxingcpp

from et3290.domain.errors import BusinessError
from et3290.domain.package_code import package_code


def qr_image(code):
    barcode = zxingcpp.create_barcode(package_code(code), zxingcpp.BarcodeFormat.QRCode)
    pixels = memoryview(barcode.to_image(scale=8, add_quiet_zones=True))
    height, width = pixels.shape
    return QImage(pixels, width, height, pixels.strides[0], QImage.Format.Format_Grayscale8).copy()


def read_package_qr(path):
    reader = QImageReader(str(Path(path)))
    if reader.format().data() not in (b"png", b"jpeg", b"jpg"):
        raise BusinessError("Không đọc được ảnh PNG hoặc JPEG đã chọn.")
    size = reader.size()
    if not size.isValid() or size.width() * size.height() > 25_000_000:
        raise BusinessError("Ảnh không hợp lệ hoặc quá lớn. Hãy chọn ảnh khác hoặc nhập mã gói.")
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        raise BusinessError("Không đọc được ảnh đã chọn.")
    barcodes = zxingcpp.read_barcodes(image, formats=zxingcpp.BarcodeFormat.QRCode)
    if not barcodes:
        raise BusinessError("Không đọc được QR trong ảnh. Hãy chọn ảnh rõ hơn hoặc nhập mã gói.")
    if len(barcodes) != 1:
        raise BusinessError("Ảnh chứa nhiều mã QR. Hãy chọn ảnh chỉ có một mã gói.")
    return package_code(barcodes[0].text)
