
import importlib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


USERS = [
    {
        "id": 1,
        "name": "Ivan Ivanov",
        "age": 25,
        "male": True,
    },
    {
        "id": 2,
        "name": "Petr Petrov",
        "age": 30,
        "male": True,
    },
]

API = "/api/v1/users"


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    """Создание изолированной базы перед каждым тестом."""
    monkeypatch.setenv("DB_ADDR", "localhost")
    monkeypatch.setenv("DB_USER", "test")
    monkeypatch.setenv("DB_PASSWORD", "test")
    monkeypatch.setenv("DB_PORT", "5432")
    monkeypatch.setenv("DB_NAME", "test")

    from user_backend.__main__ import app
    from user_backend.models.base import Base
    from user_backend.models.user import User

    db_session = importlib.import_module(
        "user_backend.db.session"
    )

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestSession = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    monkeypatch.setattr(db_session, "engine", engine)
    monkeypatch.setattr(db_session, "_session", TestSession)

    try:
        Base.metadata.create_all(engine)

        with TestSession() as db:
            db.add_all([User(**user) for user in USERS])
            db.commit()

        with TestClient(app) as test_client:
            yield test_client
    finally:
        engine.dispose()


def test_get_existed_user(client):
    """Получение существующего пользователя."""
    response = client.get(f"{API}/1")

    assert response.status_code == 200
    assert response.json() == USERS[0]


def test_get_unexisted_user(client):
    """Получение несуществующего пользователя."""
    response = client.get(f"{API}/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_create_user_with_valid_data(client):
    """Создание пользователя с корректными данными."""
    new_user = {
        "name": "Alex Smith",
        "age": 22,
        "male": True,
    }

    response = client.post(f"{API}/", json=new_user)

    assert response.status_code == 201
    assert response.json() == 3

    get_response = client.get(f"{API}/3")

    assert get_response.status_code == 200
    assert get_response.json() == {
        "id": 3,
        **new_user,
    }


def test_create_user_with_invalid_data(client):
    """Создание пользователя с некорректными данными."""
    invalid_user = {
        "name": "Invalid User",
        "age": "not-a-number",
        "male": True,
    }

    response = client.post(f"{API}/", json=invalid_user)

    assert response.status_code == 422

    get_response = client.get(f"{API}/")

    assert get_response.status_code == 200
    assert len(get_response.json()) == 2


def test_update_user_name(client):
    """Изменение имени пользователя."""
    updated_user = {"name": "Ivan Updated"}

    response = client.put(
        f"{API}/1",
        json=updated_user,
    )

    assert response.status_code == 204
    assert response.content == b""

    get_response = client.get(f"{API}/1")

    assert get_response.status_code == 200
    assert get_response.json() == {
        **USERS[0],
        "name": "Ivan Updated",
    }


def test_delete_user(client):
    """Удаление пользователя."""
    response = client.delete(
        API,
        params={"user_id": 1},
    )

    assert response.status_code == 204
    assert response.content == b""

    get_response = client.get(f"{API}/1")

    assert get_response.status_code == 404
    assert get_response.json() == {"detail": "User not found"}


def test_get_users(client):
    """Получение списка пользователей."""
    response = client.get(f"{API}/")

    assert response.status_code == 200
    assert sorted(
        response.json(),
        key=lambda user: user["id"],
    ) == USERS
