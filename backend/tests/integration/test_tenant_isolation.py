import pytest

pytestmark = pytest.mark.integration


def _register_and_login(client, email: str) -> dict:
    client.post("/api/v1/auth/register", json={"email": email, "password": "correcthorse123"})
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "correcthorse123"})
    token = login.json()["access_token"]
    return {"headers": {"Authorization": f"Bearer {token}"}}


class TestTenantIsolation:
    """A user must never be able to read or act on another organization's data,
    even when they know (or guess) a valid UUID for it."""

    def test_user_cannot_list_another_users_org_projects(self, client):
        owner = _register_and_login(client, "owner@example.com")
        outsider = _register_and_login(client, "outsider@example.com")

        org = client.post("/api/v1/organizations", json={"name": "Private Org"}, headers=owner["headers"]).json()

        resp = client.get(
            "/api/v1/projects", params={"organization_id": org["id"]}, headers=outsider["headers"]
        )
        assert resp.status_code == 403

    def test_user_cannot_read_another_orgs_project(self, client):
        owner = _register_and_login(client, "owner2@example.com")
        outsider = _register_and_login(client, "outsider2@example.com")

        org = client.post("/api/v1/organizations", json={"name": "Org2"}, headers=owner["headers"]).json()
        project = client.post(
            "/api/v1/projects",
            json={"organization_id": org["id"], "name": "P", "domain": "p.example"},
            headers=owner["headers"],
        ).json()

        resp = client.get(f"/api/v1/projects/{project['id']}", headers=outsider["headers"])
        assert resp.status_code == 403

    def test_user_cannot_modify_another_orgs_project_settings(self, client):
        owner = _register_and_login(client, "owner3@example.com")
        outsider = _register_and_login(client, "outsider3@example.com")

        org = client.post("/api/v1/organizations", json={"name": "Org3"}, headers=owner["headers"]).json()
        project = client.post(
            "/api/v1/projects",
            json={"organization_id": org["id"], "name": "P", "domain": "p.example"},
            headers=owner["headers"],
        ).json()

        resp = client.patch(
            f"/api/v1/projects/{project['id']}/settings",
            json={"response_time_slow_ms": 1},
            headers=outsider["headers"],
        )
        assert resp.status_code == 403

    def test_user_cannot_list_upload_files_of_foreign_project(self, client):
        owner = _register_and_login(client, "owner4@example.com")
        outsider = _register_and_login(client, "outsider4@example.com")

        org = client.post("/api/v1/organizations", json={"name": "Org4"}, headers=owner["headers"]).json()
        project = client.post(
            "/api/v1/projects",
            json={"organization_id": org["id"], "name": "P", "domain": "p.example"},
            headers=owner["headers"],
        ).json()

        resp = client.get(f"/api/v1/projects/{project['id']}/upload-files", headers=outsider["headers"])
        assert resp.status_code == 403

    def test_nonexistent_project_returns_403_not_500(self, client):
        outsider = _register_and_login(client, "outsider5@example.com")
        resp = client.get(
            "/api/v1/projects/00000000-0000-0000-0000-000000000000", headers=outsider["headers"]
        )
        assert resp.status_code in (403, 404)
