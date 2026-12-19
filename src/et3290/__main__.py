import argparse
from pathlib import Path
import sys

from PySide6.QtWidgets import QApplication,QMessageBox

from et3290.presentation.desktop import DesktopWindow
from et3290.bootstrap import Services
from et3290.domain.errors import ConfigurationError
from et3290.storage.repository import SqlStorage
from et3290.storage.config import load_config


def main():
    parser = argparse.ArgumentParser(description="ET3290 desktop")
    parser.add_argument("--config", type=Path, default=Path("config.local.toml"))
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    try:
        window = DesktopWindow(Services(SqlStorage(load_config(args.config))))
    except ConfigurationError as exc:
        QMessageBox.critical(None,"Cấu hình kết nối",str(exc))
        return 2
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
