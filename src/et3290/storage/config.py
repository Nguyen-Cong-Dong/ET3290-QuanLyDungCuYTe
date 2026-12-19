from dataclasses import dataclass
from pathlib import Path
import tomllib

from et3290.domain.errors import ConfigurationError


def _odbc_value(value: str) -> str:
    return "{" + value.replace("}", "}}") + "}"


@dataclass(frozen=True)
class DatabaseConfig:
    server: str
    name: str = "ET3290"
    driver: str = "ODBC Driver 18 for SQL Server"
    certificate_hostname: str = "localhost"
    connection_timeout: int = 5
    query_timeout: int = 15

    def __post_init__(self):
        for value in (self.server, self.name, self.driver, self.certificate_hostname):
            if not isinstance(value, str) or not value.strip() or any(c in value for c in "\r\n\x00"):
                raise ConfigurationError("Thông tin kết nối trống hoặc không hợp lệ.")
        for value in (self.connection_timeout, self.query_timeout):
            if type(value) is not int or not 1 <= value <= 120:
                raise ConfigurationError("Thời gian chờ phải từ 1 đến 120 giây.")

    def connection_string(self, *, database: str | None = None) -> str:
        fields = {
            "DRIVER": self.driver, "SERVER": self.server,
            "DATABASE": database or self.name,
            "Trusted_Connection": "yes", "Encrypt": "yes",
            "TrustServerCertificate": "no",
            "HostnameInCertificate": self.certificate_hostname,
            "APP": "ET3290",
        }
        return ";".join(f"{key}={_odbc_value(value)}" for key, value in fields.items()) + ";"


def load_config(path: Path) -> DatabaseConfig:
    try:
        with path.open("rb") as stream:
            values = tomllib.load(stream)["database"]
        return DatabaseConfig(**values)
    except (OSError, KeyError, TypeError, tomllib.TOMLDecodeError) as exc:
        raise ConfigurationError("Không đọc được cấu hình database; xem config.example.toml.") from exc
