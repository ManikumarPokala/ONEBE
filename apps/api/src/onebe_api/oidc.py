"""Google OIDC authorisation-code flow with PKCE via Authlib and joserfc (ADR 0008, E03-S01)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Any, Protocol, cast
from urllib.parse import urlencode

import httpx
from authlib.oauth2.rfc7636 import create_s256_code_challenge
from joserfc import jwk, jwt
from joserfc.errors import JoseError
from joserfc.jwk import KeySetSerialization

OIDC_STATE_COOKIE = "onebe_oidc_state"
OIDC_STATE_TTL_SECONDS = 600
GOOGLE_ISSUERS = frozenset({"https://accounts.google.com", "accounts.google.com"})


class OIDCError(Exception):
    """Raised when Google OIDC configuration, state, token exchange or id_token checks fail."""


@dataclass(frozen=True)
class OIDCIdentity:
    sub: str
    email: str
    email_verified: bool
    name: str


@dataclass(frozen=True)
class OIDCState:
    state: str
    code_verifier: str
    nonce: str


class OIDCClientProtocol(Protocol):
    def build_authorization_url(self, oidc_state: OIDCState) -> str: ...
    def exchange_code(self, *, code: str, oidc_state: OIDCState) -> OIDCIdentity: ...


def new_oidc_state() -> OIDCState:
    return OIDCState(
        state=secrets.token_urlsafe(24),
        code_verifier=secrets.token_urlsafe(48),
        nonce=secrets.token_urlsafe(24),
    )


def _b64_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def sign_state_cookie(oidc_state: OIDCState, secret: str) -> str:
    payload = json.dumps(
        {
            "state": oidc_state.state,
            "code_verifier": oidc_state.code_verifier,
            "nonce": oidc_state.nonce,
            "iat": int(time.time()),
        },
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    body = _b64_encode(payload)
    sig = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64_encode(sig)}"


def verify_state_cookie(
    cookie: str, secret: str, *, max_age: int = OIDC_STATE_TTL_SECONDS
) -> OIDCState:
    parts = cookie.split(".")
    if len(parts) != 2:
        raise OIDCError("Malformed OIDC state cookie")
    body, sig = parts
    expected = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    try:
        actual = _b64_decode(sig)
    except Exception as exc:
        raise OIDCError("Invalid OIDC state signature") from exc
    if not hmac.compare_digest(expected, actual):
        raise OIDCError("Invalid OIDC state signature")
    try:
        data = json.loads(_b64_decode(body).decode("utf-8"))
    except Exception as exc:
        raise OIDCError("Invalid OIDC state payload") from exc
    if not isinstance(data, dict):
        raise OIDCError("Invalid OIDC state payload")
    iat = data.get("iat")
    if isinstance(iat, bool) or not isinstance(iat, int) or abs(int(time.time()) - iat) > max_age:
        raise OIDCError("OIDC state expired")
    state = data.get("state")
    verifier = data.get("code_verifier")
    nonce = data.get("nonce")
    if not (isinstance(state, str) and isinstance(verifier, str) and isinstance(nonce, str)):
        raise OIDCError("Incomplete OIDC state payload")
    return OIDCState(state=state, code_verifier=verifier, nonce=nonce)


def verify_id_token(
    id_token: str,
    *,
    jwks: dict[str, Any],
    client_id: str,
    expected_nonce: str,
    now: int | None = None,
) -> OIDCIdentity:
    """Verify a Google OIDC id_token (RS256 signature, iss, aud/azp, exp, nbf, nonce)."""
    try:
        key_set = jwk.KeySet.import_key_set(cast(KeySetSerialization, jwks))
        decoded = jwt.decode(id_token, key_set, algorithms=["RS256"])
    except (JoseError, ValueError, TypeError) as exc:
        raise OIDCError(f"Invalid id_token signature: {exc}") from exc

    claims = decoded.claims
    current = int(time.time()) if now is None else now
    iss = claims.get("iss")
    if iss not in GOOGLE_ISSUERS:
        raise OIDCError("Unexpected token issuer")
    aud = claims.get("aud")
    if isinstance(aud, list):
        if client_id not in aud:
            raise OIDCError("Unexpected token audience")
        if len(aud) > 1 and claims.get("azp") != client_id:
            raise OIDCError("Unexpected authorized party")
    elif aud != client_id:
        raise OIDCError("Unexpected token audience")

    exp = claims.get("exp")
    if isinstance(exp, bool) or not isinstance(exp, int | float) or int(exp) <= current:
        raise OIDCError("Token has expired")

    if "nbf" in claims:
        nbf = claims["nbf"]
        if isinstance(nbf, bool) or not isinstance(nbf, int | float) or int(nbf) > current:
            raise OIDCError("Token is not yet valid")

    if claims.get("nonce") != expected_nonce:
        raise OIDCError("Token nonce mismatch")

    sub = claims.get("sub")
    email = claims.get("email")
    email_verified = claims.get("email_verified")
    name = claims.get("name")
    if not isinstance(sub, str) or not sub.strip():
        raise OIDCError("Missing sub claim")
    if not isinstance(email, str) or "@" not in email:
        raise OIDCError("Missing email claim")
    return OIDCIdentity(
        sub=sub,
        email=email.strip().lower(),
        email_verified=email_verified is True,
        name=name.strip() if isinstance(name, str) and name.strip() else email.split("@", 1)[0],
    )


class GoogleOIDCClient:
    """Google OIDC PKCE client backed by Authlib, joserfc and httpx."""

    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        discovery_url: str,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._redirect_uri = redirect_uri
        self._discovery_url = discovery_url
        self._http = http_client
        self._metadata: dict[str, Any] | None = None

    def _get_json(self, url: str) -> dict[str, Any]:
        try:
            if self._http is not None:
                resp = self._http.get(url, timeout=10.0)
            else:
                with httpx.Client(timeout=10.0) as client:
                    resp = client.get(url)
        except httpx.HTTPError as exc:
            raise OIDCError(f"OIDC metadata request failed: {exc}") from exc
        if resp.status_code != 200:
            raise OIDCError(f"OIDC metadata request failed ({resp.status_code})")
        try:
            data = resp.json()
        except ValueError as exc:
            raise OIDCError("OIDC metadata response was not valid JSON") from exc
        if not isinstance(data, dict):
            raise OIDCError("OIDC metadata response must be a JSON object")
        return data

    def _post_form(self, url: str, data: dict[str, str]) -> dict[str, Any]:
        try:
            if self._http is not None:
                resp = self._http.post(url, data=data, timeout=10.0)
            else:
                with httpx.Client(timeout=10.0) as client:
                    resp = client.post(url, data=data)
        except httpx.HTTPError as exc:
            raise OIDCError(f"OIDC token exchange failed: {exc}") from exc
        if resp.status_code != 200:
            raise OIDCError(f"OIDC token exchange failed ({resp.status_code})")
        try:
            payload = resp.json()
        except ValueError as exc:
            raise OIDCError("OIDC token response was not valid JSON") from exc
        if not isinstance(payload, dict):
            raise OIDCError("OIDC token response must be a JSON object")
        return payload

    def _discover(self) -> dict[str, Any]:
        if self._metadata is None:
            self._metadata = self._get_json(self._discovery_url)
        return self._metadata

    def build_authorization_url(self, oidc_state: OIDCState) -> str:
        meta = self._discover()
        endpoint = meta.get("authorization_endpoint")
        if not isinstance(endpoint, str):
            raise OIDCError("Discovery metadata missing authorization_endpoint")
        params = {
            "client_id": self._client_id,
            "redirect_uri": self._redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": oidc_state.state,
            "nonce": oidc_state.nonce,
            "code_challenge": create_s256_code_challenge(oidc_state.code_verifier),
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
        return f"{endpoint}?{urlencode(params)}"

    def exchange_code(self, *, code: str, oidc_state: OIDCState) -> OIDCIdentity:
        meta = self._discover()
        token_endpoint = meta.get("token_endpoint")
        jwks_uri = meta.get("jwks_uri")
        if not isinstance(token_endpoint, str) or not isinstance(jwks_uri, str):
            raise OIDCError("Discovery metadata missing token_endpoint or jwks_uri")
        tokens = self._post_form(
            token_endpoint,
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._redirect_uri,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "code_verifier": oidc_state.code_verifier,
            },
        )
        id_token = tokens.get("id_token")
        if not isinstance(id_token, str):
            raise OIDCError("Token response missing id_token")
        jwks = self._get_json(jwks_uri)
        return verify_id_token(
            id_token,
            jwks=jwks,
            client_id=self._client_id,
            expected_nonce=oidc_state.nonce,
        )
