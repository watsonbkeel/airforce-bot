import pytest
from server.credentials import Credentials


class FixtureCredentials(Credentials):
    def add_student(self, ident, operator, forbidden):
        self.add_user(ident, operator)
        # A non-operator credential exists only to prove authorization rejection.
        with self.connect() as con:
            con.execute('INSERT INTO credentials VALUES (?,?,?)', (self.token_hash(forbidden), ident, 'brain'))


@pytest.fixture
def db(tmp_path):
    return FixtureCredentials(tmp_path / 'credentials.sqlite3')
