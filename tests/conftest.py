import pytest

from app import create_app
from config import Config
from models import db


@pytest.fixture(scope="function")
def app_ctx():
    # Use in-memory DB and disable external checks for tests
    Config.SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    Config.RECAPTCHA_ENABLED = False

    app = create_app()
    ctx = app.app_context()
    ctx.push()
    db.drop_all()
    db.create_all()

    yield app

    db.session.remove()
    db.drop_all()
    ctx.pop()


@pytest.fixture(scope="function")
def client(app_ctx):
    return app_ctx.test_client()


@pytest.fixture
def create_user():
    from models import User

    def _create(username='alice', email='alice@test.com', password='secret123', ip='127.0.0.1'):
        user = User(username=username, email=email, ip_address=ip)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    return _create

