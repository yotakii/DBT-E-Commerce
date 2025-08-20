import logging
from functools import wraps
from odoo.http import request
from .auth import JWTAuth
from .responses import ErrorResponse, StatusCode, ApiMessageResponse
from datetime import datetime, timedelta
import threading

# Create a logger instance
_logger = logging.getLogger(__name__)


def require_auth_header(expected_type):
    """Authentication header validation decorator"""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            auth_header = request.httprequest.headers.get("Authorization")
            if not auth_header or not auth_header.startswith("Bearer "):
                return ErrorResponse(
                    message="Authorization header missing or invalid",
                    status="error",
                    status_code=StatusCode.UNAUTHORIZED
                ).to_response()

            token = auth_header.split(" ")[1]
            result = JWTAuth(request).decode_token(token, expected_type)

            if isinstance(result, ErrorResponse):
                return result.to_response()

            payload = result
            token_type = payload.get("type")

            if token_type == "refresh":
                is_revoked = request.env['auth.token.blacklist'].sudo().search([('token', '=', token)], limit=1)
                if is_revoked:
                    return ErrorResponse(
                        message="Refresh token is revoked",
                        status="error",
                        status_code=StatusCode.UNAUTHORIZED
                    ).to_response()

            request.token_payload = payload
            return func(*args, **kwargs)

        return wrapper

    return decorator


def optional_auth(expected_type):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            auth_header = request.httprequest.headers.get("Authorization")

            if auth_header and auth_header.startswith("Bearer "):
                token = auth_header.split(" ")[1]
                result = JWTAuth(request).decode_token(token, expected_type)

                # If decoding failed, treat as guest (optionally log it)
                if not isinstance(result, ErrorResponse):
                    payload = result
                    token_type = payload.get("type")

                    if token_type == "refresh":
                        is_revoked = request.env['auth.token.blacklist'].sudo().search(
                            [('token', '=', token)], limit=1)
                        if is_revoked:
                            # Token is revoked, treat as guest
                            return func(*args, **kwargs)

                    request.token_payload = payload  # Attach payload for later use
                else:
                    return result.to_response()

            # No token or invalid token -> treated as guest
            return func(*args, **kwargs)

        return wrapper

    return decorator
