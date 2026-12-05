import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_session
from app.main import app
from app.processor import EventProcessor


@pytest.fixture()
def test_context():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    def override_session():
        with TestingSession() as session:
            yield session
    app.dependency_overrides[get_session] = override_session
    with TestClient(app) as client:
        yield client, TestingSession, EventProcessor(TestingSession, retry_base_seconds=0)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
