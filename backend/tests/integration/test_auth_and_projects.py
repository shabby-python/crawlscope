import pytest

pytestmark = pytest.mark.integration


class TestAuthFlow:
    def test_register_login_me(self, client):
        register = client.post(
            "/api/v1/auth/register",
            json={"email": "bob@example.com", "password": "correcthorse123", "full_name": "Bob"},
        )
        assert register.status_code == 201
        assert register.json()["email"] == "bob@example.com"

        login = client.post("/api/v1/auth/login", json={"email": "bob@example.com", "password": "correcthorse123"})
        assert login.status_code == 200
        token = login.json()["access_token"]

        me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["email"] == "bob@example.com"

    def test_duplicate_registration_rejected(self, client):
        payload = {"email": "dup@example.com", "password": "correcthorse123"}
        first = client.post("/api/v1/auth/register", json=payload)
        assert first.status_code == 201
        second = client.post("/api/v1/auth/register", json=payload)
        assert second.status_code == 409

    def test_wrong_password_rejected(self, client):
        client.post("/api/v1/auth/register", json={"email": "carol@example.com", "password": "correcthorse123"})
        resp = client.post("/api/v1/auth/login", json={"email": "carol@example.com", "password": "wrong-password"})
        assert resp.status_code == 401

    def test_unauthenticated_request_rejected(self, client):
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 401


class TestOrganizationsAndProjects:
    def test_create_org_and_project(self, client, registered_user):
        headers = registered_user["headers"]
        org = client.post("/api/v1/organizations", json={"name": "Acme Co"}, headers=headers)
        assert org.status_code == 201
        org_id = org.json()["id"]
        assert org.json()["role"] == "owner"

        project = client.post(
            "/api/v1/projects",
            json={"organization_id": org_id, "name": "Acme Site", "domain": "acme.example"},
            headers=headers,
        )
        assert project.status_code == 201
        assert project.json()["domain"] == "acme.example"

        settings = client.get(f"/api/v1/projects/{project.json()['id']}/settings", headers=headers)
        assert settings.status_code == 200
        assert settings.json()["force_https"] is True  # default seeded correctly

    def test_project_settings_update(self, client, registered_user):
        headers = registered_user["headers"]
        org = client.post("/api/v1/organizations", json={"name": "Acme"}, headers=headers).json()
        project = client.post(
            "/api/v1/projects",
            json={"organization_id": org["id"], "name": "Site", "domain": "acme.example"},
            headers=headers,
        ).json()

        patch = client.patch(
            f"/api/v1/projects/{project['id']}/settings",
            json={"response_time_slow_ms": 5000},
            headers=headers,
        )
        assert patch.status_code == 200
        assert patch.json()["response_time_slow_ms"] == 5000
