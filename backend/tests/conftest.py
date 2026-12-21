import os, tempfile
os.environ["DATABASE_URL"] = "sqlite:///" + tempfile.mktemp(suffix=".db")
os.environ["DEV_OPEN"] = "1"
os.environ["POSTAL_ADDRESS"] = "1 Test St, Rochester, MN"
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import SessionLocal, Base, engine
from app.seed import seed
Base.metadata.create_all(engine)
with SessionLocal() as _s:
    seed(_s)


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db():
    with SessionLocal() as s:
        yield s
