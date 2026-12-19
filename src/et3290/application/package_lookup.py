from et3290.application.access import has_permission, principal, readable_departments
from et3290.domain.errors import BusinessError
from et3290.domain.package_code import package_code


class PackageLookup:
    def __init__(self, storage, sessions):
        self.storage = storage
        self.sessions = sessions

    def get(self, session, value):
        code = package_code(value)
        with self.storage.read() as repo:
            account, grants = principal(repo, self.sessions, session)
            departments = readable_departments(account, grants)
            package = repo.visible_package(code, departments)
            if package is None:
                raise BusinessError("Không tìm thấy gói trong phạm vi được xem.")

            package_id = package["GoiId"]
            content = {
                "package": package,
                "allocations": repo.allocations(package_id),
                "keeping": repo.keeping(package["LuuGiuHienHanhId"]),
                "history": None,
            }
            if has_permission(account, grants, "XEM_LICH_SU_NHAN", package["KhoaId"]):
                content["history"] = {
                    "chain": [row["MaGoi"] for row in repo.chain(package_id)
                              if row["PhieuId"] == package["PhieuId"]],
                    "runs": repo.runs(package_id),
                    "deliveries": repo.deliveries(package_id),
                }
            return content
