from dataclasses import dataclass
from threading import Lock
from uuid import uuid4

from et3290.domain.errors import AuthenticationError


@dataclass(frozen=True)
class Session:
    account_id: int
    display_name: str
    token: str


class Sessions:
    def __init__(self):
        self._active = {}
        self._lock = Lock()

    def create(self, account_id, name):
        session = Session(account_id, name, str(uuid4()))
        with self._lock:
            self._active[session.token] = session
        return session

    def require(self, session):
        with self._lock:
            if not isinstance(session, Session) or self._active.get(session.token) != session:
                raise AuthenticationError("Phiên làm việc đã kết thúc. Hãy đăng nhập lại.")

    def end(self, session):
        with self._lock:
            self._active.pop(session.token, None)
