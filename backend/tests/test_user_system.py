import anyio
import httpx
import pytest


def test_user_register_login_preferences_decision(tmp_path, monkeypatch):
    db_file = tmp_path / "test.sqlite3"
    monkeypatch.setenv("APP_DB_URL", f"sqlite+pysqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")

    async def _run():
        from app import user_system

        user_system.reset_engine_cache()
        user_system.init_db()

        from app.main import app

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            r = await client.post(
                "/api/auth/register",
                json={
                    "email": "a@example.com",
                    "username": "alice",
                    "password": "password123",
                },
            )
            assert r.status_code == 200
            token = r.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            r = await client.get("/api/auth/me", headers=headers)
            assert r.status_code == 200
            assert r.json()["username"] == "alice"

            r = await client.post(
                "/api/auth/login",
                json={"username_or_email": "alice", "password": "password123"},
            )
            assert r.status_code == 200

            r = await client.put(
                "/api/preferences/me",
                json={"risk_tolerance": "low", "language": "zh-CN"},
                headers=headers,
            )
            assert r.status_code == 200
            assert r.json()["risk_tolerance"] == "low"

            r = await client.post(
                "/api/decision/evaluate",
                json={"goal": "invest", "context": {}},
                headers=headers,
            )
            assert r.status_code == 200
            body = r.json()
            assert body["recommendation"]["goal"] == "invest"
            assert body["recommendation"]["strategy"] == "conservative"
            assert body["recommendation"]["response_language"] == "zh-CN"

    anyio.run(_run)


def test_admin_permission(tmp_path, monkeypatch):
    db_file = tmp_path / "test.sqlite3"
    monkeypatch.setenv("APP_DB_URL", f"sqlite+pysqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")

    async def _run():
        from app import user_system

        user_system.reset_engine_cache()
        user_system.init_db()

        from app.main import app

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            r = await client.post(
                "/api/auth/register",
                json={
                    "email": "admin@example.com",
                    "username": "admin",
                    "password": "password123",
                },
            )
            token = r.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            r = await client.get("/api/admin/users", headers=headers)
            assert r.status_code == 403

            SessionLocal = user_system._get_sessionmaker()
            with SessionLocal() as db:
                user = db.scalar(
                    user_system.select(user_system.User).where(
                        user_system.User.username == "admin"
                    )
                )
                assert user is not None
                user.role = "admin"
                db.add(user)
                db.commit()

            r = await client.get("/api/admin/users", headers=headers)
            assert r.status_code == 200
            assert any(u["username"] == "admin" for u in r.json())

    anyio.run(_run)
