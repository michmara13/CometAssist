import os
import tempfile

import pytest

from cometassist import create_app
from cometassist.datastore import init_db


@pytest.fixture
def app():
    db_fd, db_path = tempfile.mkstemp()
    app = create_app({"TESTING": True, "DATABASE": db_path})
    with app.app_context():
        init_db()
    yield app
    os.close(db_fd)
    os.unlink(db_path)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def sign_in(client):
    """sign_in("stu001") signs in as that fictional test user."""
    def _sign_in(campus_id):
        return client.post("/signin", data={"campus_id": campus_id})
    return _sign_in
