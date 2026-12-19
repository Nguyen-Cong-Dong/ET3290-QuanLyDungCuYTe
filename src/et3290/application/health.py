from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class DatabaseHealth:
    database: str
    migration_count: int
    encrypted: bool


class HealthReader(Protocol):
    def check(self) -> DatabaseHealth: ...


class CheckDatabase:
    def __init__(self, reader: HealthReader):
        self.reader = reader

    def execute(self) -> DatabaseHealth:
        return self.reader.check()
