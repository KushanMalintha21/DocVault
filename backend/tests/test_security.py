from app.core.config import Settings
from app.core.security import build_cognito_verifier


def _settings(pool: str | None = None, client: str | None = None) -> Settings:
    # Explicit values override whatever the test environment sets.
    return Settings(
        database_url="postgresql+asyncpg://x:x@localhost/x",
        cognito_user_pool_id=pool,
        cognito_app_client_id=client,
    )


def test_no_verifier_when_cognito_is_not_configured() -> None:
    assert build_cognito_verifier(_settings()) is None
    assert build_cognito_verifier(_settings(pool="pool")) is None
    assert build_cognito_verifier(_settings(client="client")) is None


def test_verifier_is_built_when_configured() -> None:
    assert build_cognito_verifier(_settings(pool="ap-south-1_abc", client="client")) is not None
