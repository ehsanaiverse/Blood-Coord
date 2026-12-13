"""Health endpoints.

/health serves Render's health check; /api/v1/health is what the frontend
calls to obtain the CSRF cookie, because only /api/* is proxied to the
backend in production (Render static-site rewrite) and in dev (Vite proxy).
"""


def test_health_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_api_health_ok_and_sets_csrf_cookie(client):
    client.cookies.clear()
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.cookies.get("csrf_token")
