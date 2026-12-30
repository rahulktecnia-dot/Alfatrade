from collections.abc import Generator

import pyotp
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import reset_login_rate_limit
from app.core.config import Settings, get_settings
from app.core.db import Base, get_db
from app.core.security import hash_password
from app.main import create_app


@pytest.fixture()
def test_settings() -> Settings:
    totp_secret = pyotp.random_base32()
    return Settings(
        app_env="test",
        secret_key="test-secret-key-at-least-32-bytes-long",
        encryption_key="",
        database_url="sqlite:///:memory:",
        admin_password_hash=hash_password("CorrectHorseBatteryStaple!"),
        totp_secret=totp_secret,
        kite_api_secret="super-secret-kite-value",
        anthropic_api_key="sk-ant-test-secret-1234567890",
    )


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(
    db_session: Session,
    test_settings: Settings,
) -> Generator[TestClient, None, None]:
    reset_login_rate_limit()
    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as test_client:
        yield test_client
