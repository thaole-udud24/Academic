"""X-API-Key cho dịch vụ và JWT theo vai trò cho người dùng (SR-01, SR-02)."""
import hmac
import os
from dataclasses import dataclass

import jwt
from fastapi import Depends, Header, HTTPException

ROLES = {"STUDENT", "ACADEMIC_STAFF", "FINANCE_STAFF", "INTEGRATION_ADMIN"}


@dataclass(frozen=True)
class Principal:
    role: str
    sub: str


def authenticate(x_api_key: str | None = Header(default=None),
                 authorization: str | None = Header(default=None)) -> Principal:
    expected = os.environ.get("API_KEY_SERVICE", "")
    if x_api_key and expected and hmac.compare_digest(x_api_key, expected):
        return Principal("SERVICE", "service")
    if authorization and authorization.lower().startswith("bearer "):
        try:
            claims = jwt.decode(authorization[7:], os.environ["JWT_SECRET"], algorithms=["HS256"])
        except jwt.PyJWTError as error:
            raise HTTPException(401, "INVALID_TOKEN") from error
        if claims.get("role") in ROLES and claims.get("sub"):
            return Principal(claims["role"], claims["sub"])
    raise HTTPException(401, "UNAUTHENTICATED")


def require(*roles: str):
    """Dịch vụ (SERVICE) luôn được phép; người dùng phải có một trong các vai trò."""
    def dependency(principal: Principal = Depends(authenticate)) -> Principal:
        if principal.role != "SERVICE" and principal.role not in roles:
            raise HTTPException(403, "FORBIDDEN")
        return principal
    return dependency
