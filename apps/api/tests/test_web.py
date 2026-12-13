"""The API serving the built page: one container, one port, the paths nginx proxies elsewhere."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import bundle_file, create_app

INDEX = "<!doctype html><div id=root></div>"


def bundle(tmp_path: Path, assets: bool = True) -> Path:
    """A bundle shaped like Vite's: an `index.html` and, usually, an `assets/` directory."""
    root = tmp_path / "web"
    root.mkdir(exist_ok=True)
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    if assets:
        (root / "assets").mkdir()
        (root / "assets" / "app.js").write_text("console.log('page')", encoding="utf-8")
    return root


def client_for(root: Path) -> TestClient:
    return TestClient(create_app(Settings(environment="test", web_dist=str(root))))


def test_the_page_is_served_at_the_root(tmp_path: Path) -> None:
    response = client_for(bundle(tmp_path)).get("/")
    assert response.status_code == 200
    assert response.text == INDEX


def test_the_bundle_assets_are_served(tmp_path: Path) -> None:
    response = client_for(bundle(tmp_path)).get("/assets/app.js")
    assert response.status_code == 200
    assert response.text == "console.log('page')"


def test_a_route_only_the_browser_knows_falls_back_to_the_page(tmp_path: Path) -> None:
    response = client_for(bundle(tmp_path)).get("/runs/12")
    assert response.status_code == 200
    assert response.text == INDEX


def test_the_api_answers_under_the_prefix_the_page_asks_for(tmp_path: Path) -> None:
    """The bundle calls `/api/v1/boats`; the same routers answer there, as nginx does in Compose."""
    response = client_for(bundle(tmp_path)).get("/api/v1/boats")
    assert response.status_code == 200
    # The prefix reaches the same store, which starts with the one generic boat (SCRUM-943).
    assert [boat["name"] for boat in response.json()] == ["Generic", "Generic", "Generic"]


def test_the_api_still_answers_at_its_own_path(tmp_path: Path) -> None:
    """A direct caller and the smoke test use `/v1`; serving the page does not take that away."""
    assert client_for(bundle(tmp_path)).get("/v1/boats").status_code == 200


def test_health_is_answered_by_the_route_and_not_the_page(tmp_path: Path) -> None:
    response = client_for(bundle(tmp_path)).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_a_bundle_without_assets_still_serves_the_page(tmp_path: Path) -> None:
    root = bundle(tmp_path, assets=False)
    response = client_for(root).get("/")
    assert response.status_code == 200
    assert response.text == INDEX


def test_a_directory_that_is_not_a_bundle_leaves_the_api_alone(tmp_path: Path) -> None:
    """A wrong path in the environment is not a reason to lose the API."""
    client = client_for(tmp_path / "missing")
    assert client.get("/v1/boats").status_code == 200
    assert client.get("/").status_code == 404


def test_the_page_the_assets_and_health_carry_the_security_headers(tmp_path: Path) -> None:
    """One container sets them once, on every path, from one place (SCRUM-998)."""
    client = client_for(bundle(tmp_path))
    for path in ("/", "/assets/app.js", "/health"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert response.headers["x-content-type-options"] == "nosniff", path
        assert response.headers["referrer-policy"] == "no-referrer", path
        assert response.headers["x-frame-options"] == "DENY", path
        policy = response.headers["content-security-policy"]
        # The map keeps drawing under it: workers from blob:, and the chart's own origins.
        assert "worker-src 'self' blob:" in policy, path
        assert "https://tiles.openwaters.io" in policy, path
        assert "frame-ancestors 'none'" in policy, path
        assert "object-src 'none'" in policy, path


def test_a_path_that_escapes_the_bundle_is_the_page_rather_than_a_file(
    tmp_path: Path,
) -> None:
    """The bundle's directory is the boundary: `..` cannot read the filesystem beside it."""
    root = bundle(tmp_path)
    (tmp_path / "secret.txt").write_text("not for the browser", encoding="utf-8")

    assert bundle_file(root, "../secret.txt") == root / "index.html"
    assert bundle_file(root, "assets/app.js") == root / "assets" / "app.js"
