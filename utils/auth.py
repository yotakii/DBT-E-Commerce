import jwt
import datetime
import uuid
import os
from odoo.tools import config

from odoo import api, SUPERUSER_ID
from .responses import SuccessResponse, ErrorResponse, StatusCode, ApiMessageResponse
from functools import lru_cache
import threading

# Thread-local storage for caching
_local = threading.local()


@lru_cache(maxsize=1)
def get_jwt_secret():
    """Cache the JWT secret key"""
    return config.get('security.jwt_secret_key') or os.environ.get('JWT_SECRET_KEY')


def _build_payload(user_id, token_type, expires_delta):
    now = datetime.datetime.utcnow()
    return {
        "sub": str(user_id),
        "iat": now,
        "exp": now + expires_delta,
        "jti": str(uuid.uuid4()),
        "type": token_type,
        "v": "1.0"
    }


def get_user(env, user_id):
    user = env["res.users"].sudo().browse(int(user_id))
    if not user or not user.exists():
        return ErrorResponse(
            message=ApiMessageResponse.UNAUTHORIZED.value[1],
            status_code=StatusCode.UNAUTHORIZED,
            status=ApiMessageResponse.UNAUTHORIZED.value[0]
        ).to_response()
    return user


class JWTAuth:
    def __init__(self, request):
        self.request = request
        self.algorithm = "HS256"
        self.access_token_expiry = datetime.timedelta(days=15)
        self.refresh_token_expiry = datetime.timedelta(days=7)
        self.token_version = "1.0"
        env = api.Environment(request.cr, SUPERUSER_ID, {})
        self.secret_key = env['ir.config_parameter'].get_param('security.jwt_secret_key')

    def create_access_token(self, user_id):
        """Optimized access token creation"""
        payload = _build_payload(user_id, "access", self.access_token_expiry)
        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)

    def create_refresh_token(self, user_id):
        """Optimized refresh token creation with bulk insert"""
        payload = _build_payload(str(user_id), "refresh", self.refresh_token_expiry)
        token = jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
        return token

    def decode_token(self, token, expected_type="access"):
        """Optimized token decoding with caching"""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])

            if payload.get("type") != expected_type:
                return ErrorResponse(
                        message=f"Token type must be '{expected_type}'",
                        status="error",
                        status_code=StatusCode.VALIDATION_ERROR
                )

            if payload.get("v") != self.token_version:
                return ErrorResponse(
                        message="Token version is outdated",
                        status="error",
                        status_code=StatusCode.UNAUTHORIZED
                )

            return payload

        except jwt.ExpiredSignatureError:
            return ErrorResponse(
                message="Token expired",
                status="error",
                status_code=StatusCode.UNAUTHORIZED
            )
        except jwt.InvalidTokenError as e:
            return ErrorResponse(
                message="Invalid token",
                status="error",
                status_code=StatusCode.UNAUTHORIZED
            )

    def revoke_refresh_token(self, token):
        """Optimized token revocation"""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            if payload.get("type") != "refresh":
                return ErrorResponse(
                    message="Invalid token type",
                    status="error",
                    status_code=StatusCode.UNAUTHORIZED
                )

            # Use transaction for atomic operations
            with self.request.env.cr.savepoint():
                # Check blacklist with index
                if self.request.env['auth.token.blacklist'].sudo().search_count([('token', '=', token)]):
                    return ErrorResponse(
                        message="Token already revoked",
                        status="error",
                        status_code=StatusCode.BAD_REQUEST
                    )

                # Bulk create blacklist entry
                self.request.env['auth.token.blacklist'].sudo().create({
                    'token': token,
                    'user_id': int(payload['sub']),
                    'expires_at': datetime.datetime.fromtimestamp(payload['exp']),
                })

            return SuccessResponse(
                message="Logged out successfully",
                status="success",
                status_code=StatusCode.SUCCESS
            )

        except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
            return ErrorResponse(
                message="Invalid or expired token",
                status="error",
                status_code=StatusCode.UNAUTHORIZED
            )
