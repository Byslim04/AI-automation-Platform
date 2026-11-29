from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.schemas import AIClassificationResult

SQLALCHEMY_TEST_URL = "sqlite://"
engine = create_engine(
    SQLALCHEMY_TEST_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_get_db
    yield
    Base.metadata.drop_all(bind=engine)
    app.dependency_overrides.clear()


client = TestClient(app)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@patch("app.main.ai_service.classify_message")
def test_valid_support_message(mock_classify):
    mock_classify.return_value = AIClassificationResult(
        category="order_status",
        requires_crm=True,
    )

    response = client.post(
        "/support",
        json={"customer_id": 101, "message": "Where is my order?"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["ticket_id"] == 1
    assert data["customer_id"] == 101
    assert data["category"] == "order_status"
    assert data["requires_crm"] is True
    assert data["status"] == "processed"


def test_empty_message_validation_error():
    response = client.post(
        "/support",
        json={"customer_id": 101, "message": "   "},
    )
    assert response.status_code == 422


def test_message_too_long_validation_error():
    response = client.post(
        "/support",
        json={"customer_id": 101, "message": "a" * 2005},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("bad_id", [0, -10, "abc", None])
def test_invalid_customer_id(bad_id):
    response = client.post(
        "/support",
        json={"customer_id": bad_id, "message": "Hello"},
    )
    assert response.status_code == 422


def test_ai_service_api_error_fallback():
    from app.ai_service import AIService

    service = AIService()
    with patch.object(service, "client") as mock_client:
        mock_client.chat.completions.create.side_effect = RuntimeError("OpenAI timeout")
        service.api_key = "sk-test-key"
        result = service.classify_message("Need help with invoice")

    assert result.category == "other"
    assert result.requires_crm is True


@patch("app.main.ai_service.classify_message")
def test_database_unavailable_returns_503(mock_classify):
    mock_classify.return_value = AIClassificationResult(
        category="general_inquiry",
        requires_crm=False,
    )

    class BrokenSession:
        def add(self, instance):
            pass

        def commit(self):
            raise SQLAlchemyError("Connection refused")

        def rollback(self):
            pass

    app.dependency_overrides[get_db] = lambda: BrokenSession()

    response = client.post(
        "/support",
        json={"customer_id": 42, "message": "Working hours?"},
    )

    assert response.status_code == 503
    assert "Database temporarily unavailable" in response.json()["detail"]
