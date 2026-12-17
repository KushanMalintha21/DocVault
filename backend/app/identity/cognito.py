"""Cognito implementation of ``IdentityProvider`` (admin API, user pool with email as username)."""

import asyncio
import logging
from typing import TYPE_CHECKING, Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings
from app.core.errors import IdentityProviderError
from app.identity import IdentityProvider, IdentityUserExists

if TYPE_CHECKING:
    from mypy_boto3_cognito_idp import CognitoIdentityProviderClient

logger = logging.getLogger(__name__)


def _error_code(exc: ClientError) -> str:
    return str(exc.response.get("Error", {}).get("Code", ""))


class CognitoIdentityProvider:
    def __init__(self, user_pool_id: str, client: "CognitoIdentityProviderClient") -> None:
        self._pool = user_pool_id
        self._client = client

    async def _call(self, fn: Any, **kwargs: Any) -> Any:
        """Run a blocking boto3 call off the event loop."""
        return await asyncio.to_thread(fn, **kwargs)

    async def create_user(self, email: str) -> str:
        try:
            response = await self._call(
                self._client.admin_create_user,
                UserPoolId=self._pool,
                Username=email,
                UserAttributes=[
                    {"Name": "email", "Value": email},
                    {"Name": "email_verified", "Value": "true"},
                ],
                DesiredDeliveryMediums=["EMAIL"],
            )
        except ClientError as exc:
            if _error_code(exc) == "UsernameExistsException":
                raise IdentityUserExists(email) from exc
            raise self._failure("create the user", exc) from exc
        except BotoCoreError as exc:
            raise self._failure("create the user", exc) from exc
        for attribute in response["User"]["Attributes"]:
            if attribute["Name"] == "sub":
                return str(attribute["Value"])
        raise IdentityProviderError("The identity provider did not return a user id")

    async def find_sub(self, email: str) -> str | None:
        try:
            response = await self._call(
                self._client.admin_get_user, UserPoolId=self._pool, Username=email
            )
        except ClientError as exc:
            if _error_code(exc) == "UserNotFoundException":
                return None
            raise self._failure("look up the user", exc) from exc
        except BotoCoreError as exc:
            raise self._failure("look up the user", exc) from exc
        for attribute in response["UserAttributes"]:
            if attribute["Name"] == "sub":
                return str(attribute["Value"])
        return None

    async def set_enabled(self, email: str, enabled: bool) -> None:
        try:
            if enabled:
                await self._call(
                    self._client.admin_enable_user, UserPoolId=self._pool, Username=email
                )
            else:
                await self._call(
                    self._client.admin_disable_user, UserPoolId=self._pool, Username=email
                )
                # Disabling stops new sign-ins; this also revokes refresh tokens already issued.
                await self._call(
                    self._client.admin_user_global_sign_out, UserPoolId=self._pool, Username=email
                )
        except (ClientError, BotoCoreError) as exc:
            raise self._failure("enable the user" if enabled else "disable the user", exc) from exc

    async def delete_user(self, email: str) -> None:
        try:
            await self._call(self._client.admin_delete_user, UserPoolId=self._pool, Username=email)
        except (ClientError, BotoCoreError) as exc:
            raise self._failure("delete the user", exc) from exc

    @staticmethod
    def _failure(what: str, exc: ClientError | BotoCoreError) -> IdentityProviderError:
        # The provider's message can name internal resources; keep it in the log, not the response.
        logger.error("Cognito could not %s: %s", what, exc)
        return IdentityProviderError(f"The identity provider could not {what}")


def build_identity_provider(settings: Settings) -> IdentityProvider | None:
    """Return the Cognito provider, or None when Cognito is not configured (fail closed)."""
    if not settings.cognito_user_pool_id:
        return None
    secret = settings.cognito_aws_secret_access_key
    token = settings.cognito_aws_session_token
    session = boto3.session.Session(
        aws_access_key_id=settings.cognito_aws_access_key_id or None,
        aws_secret_access_key=secret.get_secret_value() if secret else None,
        aws_session_token=token.get_secret_value() if token else None,
    )
    client = session.client(
        "cognito-idp",
        region_name=settings.aws_region,
        # Pinned: Compose sets AWS_ENDPOINT_URL for LocalStack, which boto3 would otherwise obey.
        endpoint_url=f"https://cognito-idp.{settings.aws_region}.amazonaws.com",
        config=Config(retries={"max_attempts": 3, "mode": "standard"}, connect_timeout=5),
    )
    return CognitoIdentityProvider(settings.cognito_user_pool_id, client)
