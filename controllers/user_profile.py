import base64
import imghdr

from odoo import http, fields
from odoo.http import request
from ..utils.responses import SuccessResponse, ErrorResponse, StatusCode, ApiMessageResponse
from ..schemas.user_data import UserProfileUpdateSchema, AddressSchema, UpdateUserPasswordSchema
from ..utils.decorators import require_auth_header
from ..utils.request_utils import parse_json_request
from ..utils.auth import get_user, JWTAuth
from ..services.user_services import UserServices
from marshmallow import ValidationError
import logging
from odoo.exceptions import AccessDenied

_logger = logging.getLogger(__name__)


class MobileUserProfileAPIController(http.Controller):

    @http.route('/api/user/profile/update', type='http', auth='public', methods=['POST'], csrf=False,  cors='*')
    @require_auth_header("access")
    def update_user_profile(self):
        """
        Update authenticated user's profile data
        Expected JSON payload:
        {
            "name": "John Doe",
            "phone": "+1234567890",
            "street": "123 Main St",
            "street2": "Apt 4B",
            "city": "New York",
            "zip": "10001",
            "country_id": 233,  # US
            "state_id": 35,     # New York
            "image": "base64_encoded_image"  # Optional
        }
        """

        json_data = parse_json_request()

        if isinstance(json_data, ErrorResponse):
            return json_data.to_response()
        try:
            # Validate the request body using the SignInSchema
            data = UserProfileUpdateSchema().load(json_data)
        except ValidationError as e:
            _logger.error("Validation Error: %s", e.messages)
            return ErrorResponse(message=e.messages, status_code=StatusCode.VALIDATION_ERROR,
                                 status="Exception", errors={"errors": str(e)}).to_response()
        try:
            # Get authenticated user
            user = get_user(request.env, user_id=request.token_payload['sub'])
            if isinstance(user, ErrorResponse):
                return user.to_response()

            # Log the profile update attempt
            _logger.info(
                "Profile update attempt - User ID: %s, IP: %s, Fields: %s",
                request.token_payload['sub'],
                request.httprequest.remote_addr,
                ', '.join(data.keys())
            )

            result = UserServices(request).update_user_data(user, data)

            # Log successful update
            _logger.info(
                "Profile updated successfully - User ID: %s, IP: %s",
                request.token_payload['sub'],
                request.httprequest.remote_addr
            )

            return result.to_response()

        except Exception as e:
            _logger.error(
                "Profile update error - User ID: %s, IP: %s, Error: %s",
                request.token_payload['sub'],
                request.httprequest.remote_addr,
                str(e)
            )
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/user/image/upload', type='http', auth='public', methods=['POST'], csrf=False, cors='*')
    @require_auth_header("access")
    def update_user_image(self):
        """
        Update user profile image via file upload
        Accepts: multipart/form-data with 'image' file
        """
        try:
            # Get authenticated user
            user = get_user(request.env, user_id=request.token_payload['sub'])
            if isinstance(user, ErrorResponse):
                return user.to_response()

            # Get uploaded file
            image_file = request.httprequest.files.get('image')

            if not image_file:
                return ErrorResponse(
                    status_code=StatusCode.BAD_REQUEST,
                    message=ApiMessageResponse.MISSING_IMAGE_FILE.value[1],
                    errors={'image': 'No image file provided'}
                ).to_response()

            # Read and validate image
            try:
                image_data = image_file.read()

                # Verify image type
                image_type = imghdr.what(None, image_data)
                if image_type not in ['jpeg', 'png', 'gif']:
                    raise ValueError("Only JPEG, PNG and GIF images are allowed")

                # Check size (max 5MB)
                if len(image_data) > 5 * 1024 * 1024:
                    raise ValueError("Image size must be less than 2MB")

                # Convert to base64
                image_base64 = base64.b64encode(image_data)

            except Exception as e:
                return ErrorResponse(
                    status_code=StatusCode.BAD_REQUEST,
                    message=ApiMessageResponse.INVALID_IMAGE.value[1],
                    errors={'image': str(e)}
                ).to_response()

            # Update user image
            user.sudo().write({'image_1920': image_base64})
            user.sudo().partner_id.write({'image_1920': image_base64})

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.IMAGE_UPDATED.value[1],
                status=ApiMessageResponse.IMAGE_UPDATED.value[0],
            ).to_response()

        except Exception as e:
            _logger.error("Failed to update user image: %s", str(e))
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/user/image/remove', type='http', auth='public', methods=['DELETE'], csrf=False, cors='*')
    @require_auth_header("access")
    def remove_user_image(self):
        """Remove both user and partner profile images"""

        # Get authenticated user
        user = get_user(request.env, user_id=request.token_payload['sub'])
        if isinstance(user, ErrorResponse):
            return user.to_response()
        try:
            user.sudo().write({'image_1920': False})

            user.partner_id.sudo().write({'image_1920': False})

            return SuccessResponse(message=ApiMessageResponse.REMOVE_IMAGE_SUCCESSFULLY.value[1],
                                   status=ApiMessageResponse.REMOVE_IMAGE_SUCCESSFULLY.value[0],
                                   status_code=StatusCode.SUCCESS
                                   ).to_response()

        except Exception as e:
            request.env.cr.rollback()
            return ErrorResponse(message="Failed to remove images").to_response()

    @http.route('/api/user/address/create', type='http', auth='public', methods=['POST'], csrf=False, cors='*')
    @require_auth_header("access")
    def create_user_address(self):
        json_data = parse_json_request()

        if isinstance(json_data, ErrorResponse):
            return json_data.to_response()
        try:
            # Validate the request body using the SignInSchema
            data = AddressSchema().load(json_data)
        except ValidationError as e:
            _logger.error("Validation Error: %s", e.messages)
            return ErrorResponse(
                message=e.messages,
                status_code=StatusCode.VALIDATION_ERROR,
                status="Exception"
            ).to_response()

        try:
            # Get authenticated user
            user = get_user(request.env, user_id=request.token_payload['sub'])
            if isinstance(user, ErrorResponse):
                return user.to_response()

            address = UserServices(request).create_user_address(user, data)

            return address.to_response()
        except Exception as e:
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/user/addresses', type='http', auth='public', methods=['GET'], csrf=False, cors='*')
    @require_auth_header("access")
    def get_user_addresses(self, **kwargs):
        """
           Get all addresses for authenticated user
           Optional parameters:
           - type: 'shipping' or 'invoice' to filter by address type
           - default_only: 'true' to get only default addresses
           """
        try:
            # Get authenticated user
            user = get_user(request.env, user_id=request.token_payload['sub'])
            if isinstance(user, ErrorResponse):
                return user.to_response()

            # Build domain for address search
            domain = [('parent_id', '=', user.partner_id.id), ('type', '=', 'delivery')]

            # Get addresses with country/state info
            addresses = request.env['res.partner'].sudo().search_read(
                domain=domain,
                fields=[
                    'id', 'name', 'street', 'street2', 'city',
                    'country_id', 'phone',
                    'type'
                ],
                order='id desc'
            )

            # Enhance with country/state names
            for addr in addresses:
                if addr.get('country_id'):
                    country = request.env['res.country'].browse(addr['country_id'][0])
                    addr['country_id'] = {
                        'id': country.id,
                        'name': country.name,
                        'code': country.code
                    }

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.ADDRESSES_FETCHED.value[1],
                data={
                    'addresses': addresses,
                }
            ).to_response()

        except Exception as e:
            _logger.error("Failed to fetch addresses: %s", str(e))
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/auth/update_password', type='http', auth="public", methods=['POST'], csrf=False, cors='*')
    @require_auth_header("refresh")
    def update_password(self):

        json_data = parse_json_request()

        if isinstance(json_data, ErrorResponse):
            return json_data.to_response()
        try:
            # Validate the request body using the SignInSchema
            data = UpdateUserPasswordSchema().load(json_data)
        except ValidationError as e:
            return ErrorResponse(
                message=e.messages,
                status_code=StatusCode.VALIDATION_ERROR,
                status="Exception"
            ).to_response()
        try:
            # Get authenticated user
            user = get_user(request.env, user_id=request.token_payload['sub'])
            if isinstance(user, ErrorResponse):
                return user.to_response()

            result = UserServices(request).change_user_password(user, data)

            return result.to_response()
        except AccessDenied as e:
            print(str(e))
            return ErrorResponse(
                status_code=StatusCode.UNAUTHORIZED,
                message=ApiMessageResponse.INVALID_PASSWORD.value[1],
                status=ApiMessageResponse.INVALID_PASSWORD.value[0],
                errors={'server': str(e)}
            ).to_response()

