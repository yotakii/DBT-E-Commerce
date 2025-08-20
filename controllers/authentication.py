import logging
import json
from odoo import http
from odoo.http import request
from ..utils.responses import SuccessResponse, ErrorResponse, StatusCode, ApiMessageResponse
from ..schemas.auth_schemas import SignInSchema, SignUpSchema, OTPSchema
from ..utils.decorators import require_auth_header
from ..utils.request_utils import parse_json_request
from marshmallow import ValidationError
from ..utils.auth import JWTAuth, get_user
from datetime import datetime, timedelta

# Create a logger instance
_logger = logging.getLogger(__name__)


class ApiController(http.Controller):

    @http.route('/api/register', type='http', auth="public", cors='*', csrf=False, methods=['POST'])
    def register(self):
        json_data = parse_json_request()

        if isinstance(json_data, ErrorResponse):
            return json_data.to_response()
        try:
            # Validate the request body using the SignInSchema
            data = SignUpSchema().load(json_data)
        except ValidationError as e:
            _logger.error("Validation Error: %s", e.messages)
            return ErrorResponse(
                message=e.messages,
                status_code=StatusCode.VALIDATION_ERROR,
                status="Exception"
            ).to_response()

        try:
            # Get portal group
            portal_group = request.env.ref('base.group_portal')
            company = request.env['res.company'].sudo()._get_main_company()

            # Create user with portal group
            user = request.env['res.users'].sudo().create({
                'name': data["name"],
                'login': data["login"],
                'password': data["password"],
                'preferred_currency_id': company.currency_id.id,
                'groups_id': [(6, 0, [portal_group.id])],
                'company_id': company.id,
                'company_ids': [(6, 0, [company.id])],
            })

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.REGISTER_SUCCESSFULLY.to_dict()['message'],
                status=ApiMessageResponse.REGISTER_SUCCESSFULLY.to_dict()['status'],
                data={}
            ).to_response()

        except Exception as e:
            _logger.exception("Error while creating user: %s", str(e))
            return ErrorResponse(
                message=ApiMessageResponse.REGISTER_ERROR.to_dict()['message'],
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                status=ApiMessageResponse.REGISTER_ERROR.to_dict()['status']
            ).to_response()

    @http.route('/api/login', type='http', auth='none', csrf=False, methods=['POST'], cors='*')
    def login(self):
        json_data = parse_json_request()

        if isinstance(json_data, ErrorResponse):
            return json_data.to_response()
        try:
            data = SignInSchema().load(json_data)
        except ValidationError as e:
            return ErrorResponse(message=e.messages, status_code=StatusCode.VALIDATION_ERROR).to_response()

        user = request.env["res.users"].sudo().search([("login", "=", data["login"])], limit=1)
        if not user:
            return ErrorResponse(
                message=ApiMessageResponse.INVALID_CREDENTIALS.to_dict()['message'],
                status=ApiMessageResponse.INVALID_CREDENTIALS.to_dict()['status'],
                status_code=StatusCode.UNAUTHORIZED
            ).to_response()

        try:
            user.with_user(user)._check_credentials(
                {"type": "password", "password": data["password"]},
                request.env
            )

            auth = JWTAuth(request)
            access_token = auth.create_access_token(user.id)
            refresh_token = auth.create_refresh_token(user.id)

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.LOG_IN_SUCCESSFULLY.to_dict()['message'],
                status=ApiMessageResponse.LOG_IN_SUCCESSFULLY.to_dict()['status'],
                data={
                    "user_id": user.id,
                    "name": user.name,
                    "login": user.login,
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                }
            ).to_response()

        except Exception as e:
            _logger.error(str(e))
            return ErrorResponse(
                message=ApiMessageResponse.INVALID_CREDENTIALS.to_dict()['message'],
                status=ApiMessageResponse.INVALID_CREDENTIALS.to_dict()['status'],
                status_code=StatusCode.VALIDATION_ERROR
            ).to_response()

    @http.route('/api/me', type='http', auth='none', cors='*', csrf=False, methods=['GET'])
    @require_auth_header("access")
    def get_me(self):
        """Get current authenticated user with related partner data"""
        user = get_user(request.env, user_id=request.token_payload['sub'])

        if isinstance(user, ErrorResponse):
            return user.to_response()

        if not user or not user.exists():
            return ErrorResponse(
                message=ApiMessageResponse.UNAUTHORIZED.to_dict()['message'],
                status_code=StatusCode.UNAUTHORIZED,
                status=ApiMessageResponse.UNAUTHORIZED.to_dict()['status']
            ).to_response()

        user_data = user.sudo().get_full_profile_data()

        return SuccessResponse(
            message=ApiMessageResponse.SUCCESS.to_dict()['message'],
            status=ApiMessageResponse.SUCCESS.to_dict()['status'],
            data=user_data
        ).to_response()

    @http.route('/api/logout', type='http', auth='none', cors='*', csrf=False, methods=['GET'])
    @require_auth_header("refresh")
    def logout(self):
        request_header = request.httprequest.headers.get("Authorization")
        token: object = request_header.split(" ")[1]

        response = JWTAuth(request).revoke_refresh_token(token)
        return response.to_response()

    @http.route('/api/refresh-token', type='http', auth='none', cors='*', csrf=False, method=['GET'])
    @require_auth_header("refresh")
    def refresh_token(self):
        # Generate new access token
        auth = JWTAuth(request)
        new_access_token = auth.create_access_token(request.token_payload['sub'])
        new_refresh_token = auth.create_refresh_token(request.token_payload['sub'])
        data = {"access_token": new_access_token, "refresh_token": new_refresh_token}
        try:
            request_header = request.httprequest.headers.get("Authorization")
            token: object = request_header.split(" ")[1]

            response = JWTAuth(request).revoke_refresh_token(token)
            if isinstance(response, ErrorResponse):
                return response.to_response()
        except Exception as e:
            return ErrorResponse(
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                status=ApiMessageResponse.SERVER_ERROR.value[0],
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                errors={"server": str(e)}
            )
        return SuccessResponse(
            message="Access token refreshed successfully",
            status="success",
            status_code=StatusCode.SUCCESS,
            data=data
        ).to_response()

    @http.route('/api/get-otp', type='http', auth='none', cors='*', csrf=False, method=['GET'])
    @require_auth_header("access")
    def get_otp(self):
        user = request.env["res.users"].sudo().browse(int(request.token_payload['sub']))

        if not user or not user.exists() or user.verified:
            return ErrorResponse(
                message="Unauthorized or user not found.",
                status_code=StatusCode.UNAUTHORIZED,
                status="error"
            ).to_response()

        # Generate the OTP
        otp = request.env['otp.code'].sudo().generate_otp(user=user)

        # Send OTP via SMS
        # TODO :
        print(f"---------------------------{otp}--------------------------")

        return SuccessResponse(
            message="OTP sent successfully.",
            status="success",
            data={"expires_in_minutes": 5},
            status_code=StatusCode.SUCCESS
        ).to_response()

    @http.route('/api/verify-otp', type='http', auth='none', cors='*', csrf=False, method=['POST'])
    @require_auth_header("access")
    def verify(self):
        json_data = parse_json_request()

        if isinstance(json_data, ErrorResponse):
            return json_data.to_response()
        try:
            data = OTPSchema().load(json_data)
        except ValidationError as e:
            return ErrorResponse(message=e.messages, status_code=StatusCode.VALIDATION_ERROR).to_response()

        user = request.env['res.users'].sudo().browse(int(request.token_payload['sub']))

        if not user or not user.exists() or user.verified:
            return ErrorResponse(
                message=ApiMessageResponse.UNAUTHORIZED.to_dict()['message'],
                status_code=StatusCode.UNAUTHORIZED,
                status=ApiMessageResponse.UNAUTHORIZED.to_dict()['status']
            ).to_response()

        verified = user.verify_user_account(data['otp'])
        if verified:
            return SuccessResponse(
                    message="User verified successfully.",
                    status="success",
                    data={"verified": verified},
                    status_code=StatusCode.SUCCESS
            ).to_response()
        else:
            return ErrorResponse(
                message="Wrong OTP . If you get this error try to enter the right otp or ask for new one",
                status="error",
                status_code=StatusCode.NOT_FOUND
            ).to_response()