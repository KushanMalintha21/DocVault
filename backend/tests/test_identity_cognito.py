"""The Cognito adapter, driven through botocore's stubber (no network, no AWS account)."""

from typing import Any

import boto3
import pytest
from botocore.stub import Stubber
from pydantic import SecretStr

from app.core.config import Settings
from app.core.errors import IdentityProviderError
from app.identity import IdentityUserExists
from app.identity.cognito import CognitoIdentityProvider, build_identity_provider

POOL = "ap-south-1_TESTPOOL"
EMAIL = "someone@example.com"


def _provider() -> tuple[CognitoIdentityProvider, Stubber]:
    client = boto3.client(
        "cognito-idp",
        region_name="ap-south-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",  # noqa: S106
    )
    stubber = Stubber(client)
    stubber.activate()
    return CognitoIdentityProvider(POOL, client), stubber  # type: ignore[arg-type]


def _error(code: str) -> dict[str, Any]:
    return {"service_error_code": code, "http_status_code": 400}


async def test_create_user_sends_the_invitation_and_returns_the_sub() -> None:
    provider, stubber = _provider()
    stubber.add_response(
        "admin_create_user",
        {
            "User": {
                "Attributes": [{"Name": "email", "Value": EMAIL}, {"Name": "sub", "Value": "abc"}]
            }
        },
        {
            "UserPoolId": POOL,
            "Username": EMAIL,
            "UserAttributes": [
                {"Name": "email", "Value": EMAIL},
                {"Name": "email_verified", "Value": "true"},
            ],
            "DesiredDeliveryMediums": ["EMAIL"],
        },
    )
    assert await provider.create_user(EMAIL) == "abc"
    stubber.assert_no_pending_responses()


async def test_create_user_without_a_sub_is_an_error() -> None:
    provider, stubber = _provider()
    stubber.add_response("admin_create_user", {"User": {"Attributes": []}})
    with pytest.raises(IdentityProviderError):
        await provider.create_user(EMAIL)


async def test_existing_account_is_reported_as_such() -> None:
    provider, stubber = _provider()
    stubber.add_client_error("admin_create_user", "UsernameExistsException", http_status_code=400)
    with pytest.raises(IdentityUserExists):
        await provider.create_user(EMAIL)


async def test_other_failures_do_not_leak_provider_details() -> None:
    provider, stubber = _provider()
    stubber.add_client_error(
        "admin_create_user",
        "NotAuthorizedException",
        "User: arn:aws:sts::123456789012:assumed-role/secret-role is not authorized",
        http_status_code=400,
    )
    with pytest.raises(IdentityProviderError) as caught:
        await provider.create_user(EMAIL)
    assert "arn:aws" not in caught.value.detail and "secret-role" not in caught.value.detail


async def test_find_sub() -> None:
    provider, stubber = _provider()
    stubber.add_response(
        "admin_get_user",
        {"Username": EMAIL, "UserAttributes": [{"Name": "sub", "Value": "xyz"}]},
        {"UserPoolId": POOL, "Username": EMAIL},
    )
    assert await provider.find_sub(EMAIL) == "xyz"


async def test_find_sub_of_an_unknown_user_is_none() -> None:
    provider, stubber = _provider()
    stubber.add_client_error("admin_get_user", "UserNotFoundException", http_status_code=400)
    assert await provider.find_sub(EMAIL) is None


async def test_find_sub_failure_is_an_error() -> None:
    provider, stubber = _provider()
    stubber.add_client_error("admin_get_user", "InternalErrorException", http_status_code=500)
    with pytest.raises(IdentityProviderError):
        await provider.find_sub(EMAIL)


async def test_disabling_also_revokes_existing_sessions() -> None:
    provider, stubber = _provider()
    params = {"UserPoolId": POOL, "Username": EMAIL}
    stubber.add_response("admin_disable_user", {}, params)
    stubber.add_response("admin_user_global_sign_out", {}, params)
    await provider.set_enabled(EMAIL, False)
    stubber.assert_no_pending_responses()


async def test_enabling() -> None:
    provider, stubber = _provider()
    stubber.add_response("admin_enable_user", {}, {"UserPoolId": POOL, "Username": EMAIL})
    await provider.set_enabled(EMAIL, True)
    stubber.assert_no_pending_responses()


@pytest.mark.parametrize("enabled", [True, False])
async def test_enable_or_disable_failure_is_an_error(enabled: bool) -> None:
    provider, stubber = _provider()
    method = "admin_enable_user" if enabled else "admin_disable_user"
    stubber.add_client_error(method, "TooManyRequestsException", http_status_code=429)
    with pytest.raises(IdentityProviderError):
        await provider.set_enabled(EMAIL, enabled)


async def test_delete_user() -> None:
    provider, stubber = _provider()
    stubber.add_response("admin_delete_user", {}, {"UserPoolId": POOL, "Username": EMAIL})
    await provider.delete_user(EMAIL)
    stubber.add_client_error("admin_delete_user", "InternalErrorException", http_status_code=500)
    with pytest.raises(IdentityProviderError):
        await provider.delete_user(EMAIL)


def _settings(**overrides: Any) -> Settings:
    return Settings(database_url="postgresql+asyncpg://x", **overrides)  # type: ignore[arg-type]


def test_no_provider_without_a_pool() -> None:
    assert build_identity_provider(_settings(cognito_user_pool_id=None)) is None


def test_the_client_ignores_the_localstack_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    # Compose sets AWS_ENDPOINT_URL for S3 and SQS; Cognito must still go to the real service.
    monkeypatch.setenv("AWS_ENDPOINT_URL", "http://localstack:4566")
    provider = build_identity_provider(_settings(cognito_user_pool_id=POOL))
    assert isinstance(provider, CognitoIdentityProvider)
    assert provider._client.meta.endpoint_url == "https://cognito-idp.ap-south-1.amazonaws.com"


def test_explicit_credentials_win_over_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    provider = build_identity_provider(
        _settings(
            cognito_user_pool_id=POOL,
            cognito_aws_access_key_id="AKIAEXPLICIT",
            cognito_aws_secret_access_key=SecretStr("s3cret"),
            cognito_aws_session_token=SecretStr("tok"),
        )
    )
    assert isinstance(provider, CognitoIdentityProvider)
    credentials = provider._client._request_signer._credentials
    assert credentials.access_key == "AKIAEXPLICIT"
    assert credentials.token == "tok"  # noqa: S105


def test_secrets_are_not_shown_when_settings_are_printed() -> None:
    shown = repr(_settings(cognito_aws_secret_access_key=SecretStr("s3cret")))
    assert "s3cret" not in shown
