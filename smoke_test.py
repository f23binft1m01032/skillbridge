"""Lightweight smoke test: run with `python smoke_test.py` after installing requirements."""
import os, tempfile
from app import app, init_db
# App import uses project DB. Initialize demo data, then test public routes.
init_db()
client=app.test_client()
for path in ["/", "/opportunities", "/health", "/login", "/register"]:
    response=client.get(path)
    assert response.status_code == 200, (path,response.status_code)
print("Smoke tests passed: public routes responded successfully.")
