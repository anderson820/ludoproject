from fastapi.testclient import TestClient

from app.main import app


def main() -> None:
    client = TestClient(app)

    checks = {
        "/health": 200,
        "/health/full": 200,
        "/docs": 200,
        "/api/v1/games": 200,
        "/api/v1/bot/config": 200,
        "/api/v1/nope": 404,
    }

    failures: list[str] = []

    for path, expected_status in checks.items():
        response = client.get(path)
        if response.status_code != expected_status:
            failures.append(
                f"{path} expected {expected_status} but returned {response.status_code}"
            )

    if failures:
        raise SystemExit("Smoke tests failed:\n" + "\n".join(failures))

    print("All smoke tests passed.")


if __name__ == "__main__":
    main()
