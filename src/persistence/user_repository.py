from domain.errors import DuplicateError
from domain.user import ROLES
from persistence.base_repository import BaseRepository

COLUMNS = "id, full_name, email, password_hash, role, registered_at"


def _to_user(row):
    return ROLES[row[4]](full_name=row[1], email=row[2], password_hash=row[3],
                         id=row[0], registered_at=str(row[5]))


class UserRepository(BaseRepository):
    def insert(self, user):
        def work(cursor, ph):
            cursor.execute(
                f"INSERT INTO users (full_name, email, password_hash, role, registered_at) "
                f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph})",
                (user.full_name, user.email, user.password_hash, user.role, user.registered_at))
            return cursor.lastrowid
        user.id = self._safe(work, write=True, on_integrity=DuplicateError(
            "Ya existe una cuenta con ese correo."))
        return user

    def find_by_email(self, email):
        def work(cursor, ph):
            cursor.execute(f"SELECT {COLUMNS} FROM users WHERE email = {ph}", (email,))
            return cursor.fetchone()
        row = self._safe(work)
        return _to_user(row) if row else None

    def count_by_role(self, role):
        def work(cursor, ph):
            cursor.execute(f"SELECT COUNT(*) FROM users WHERE role = {ph}", (role,))
            return cursor.fetchone()[0]
        return self._safe(work)
