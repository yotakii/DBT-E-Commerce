from odoo import http, fields
from odoo.http import request
from ..utils.responses import SuccessResponse, ErrorResponse, StatusCode, ApiMessageResponse
from ..services.product_services import ProductService
from ..utils.auth import JWTAuth, get_user
from ..utils.decorators import require_auth_header


class MobileWishlistAPIController(http.Controller):

    @http.route('/api/wishlist', type='http', auth='public', methods=['GET'], csrf=False, cros='*')
    @require_auth_header("access")
    def wishlist(self, **kwargs):
        """
         Get user's wishlist items with product details using standard product formatting
        """
        try:
            PS: ProductService = ProductService(request)
            # Get pagination parameters
            page = max(1, int(kwargs.get('page', 1)))
            per_page = min(100, max(1, int(kwargs.get('per_page', 20))))

            user = get_user(request.env, user_id=request.token_payload['sub'])
            if isinstance(user, ErrorResponse):
                return user.to_response()

            items = PS.get_wishlist_items(user, per_page, page)

            return PS.prepare_success_response(
                items['product_templates'],
                items['pricelist'],
                items['context'],
                page,
                per_page,
                items['total_items'],
                user
            )
        except ValueError as e:
            return ErrorResponse(
                status_code=StatusCode.BAD_REQUEST,
                message=ApiMessageResponse.INVALID_DATA.value[1],
                errors={'parameters': str(e)}
            ).to_response()
        except Exception as e:
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/wishlist/add', type='http', auth='public', methods=['POST'], csrf=False, cros='*')
    @require_auth_header("access")
    def add_to_wishlist(self):
        """
          Add product to user's wishlist
        """
        try:
            PS: ProductService = ProductService(request)

            request_data = request.get_json_data()
            product_id = request_data.get('product_id')
            if not product_id:
                return ErrorResponse(
                    status_code=StatusCode.BAD_REQUEST,
                    message=ApiMessageResponse.MISSING_REQUIRED_FIELD.value[1],
                    status=ApiMessageResponse.MISSING_REQUIRED_FIELD.value[0],
                    errors={'product_id': 'Product ID is required'}
                ).to_response()

            user = get_user(request.env, user_id=request.token_payload['sub'])

            if isinstance(user, ErrorResponse):
                return user.to_response()

            product_exists = PS.check_product_exists(product_id)
            if isinstance(product_exists, ErrorResponse):
                return product_exists.to_response()

            # Get or create wishlist for current user
            in_wishlist = PS.check_wishlist_items_exists(user, product_id)
            if not in_wishlist:
                _response = PS.add_to_wishlist(user, product_exists)
                return _response.to_response()

            return ErrorResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.WISHLIST_ITEM_EXISTS.value[1],
                status=ApiMessageResponse.WISHLIST_ITEM_EXISTS.value[0],
            ).to_response()

        except Exception as e:
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/wishlist/remove', type='http', auth='public', methods=['DELETE'], csrf=False, cors='*')
    @require_auth_header("access")
    def remove_from_wishlist(self):
        """
        Remove product from user's wishlist
        """
        try:
            PS: ProductService = ProductService(request)
            request_data = request.get_json_data()
            product_id = request_data.get('product_id')
            if not product_id:
                return ErrorResponse(
                    status_code=StatusCode.BAD_REQUEST,
                    message=ApiMessageResponse.MISSING_REQUIRED_FIELD.value[1],
                    status=ApiMessageResponse.MISSING_REQUIRED_FIELD.value[0],
                    errors={'product_id': 'Product ID is required'}
                ).to_response()

            user = get_user(request.env, user_id=request.token_payload['sub'])

            if isinstance(user, ErrorResponse):
                return user.to_response()

            product_exists = PS.check_product_exists(product_id)
            if isinstance(product_exists, ErrorResponse):
                return product_exists.to_response()

            in_wishlist = PS.check_wishlist_items_exists(user, product_id)
            if not in_wishlist:
                return ErrorResponse(
                    message=ApiMessageResponse.WISHLIST_ITEM_NOT_FOUND.value[1],
                    status=ApiMessageResponse.WISHLIST_ITEM_NOT_FOUND.value[0],
                    status_code=StatusCode.NOT_FOUND
                ).to_response()

            # Remove product from wishlist
            request.env['product.wishlist'].sudo().search([('product_id', '=', product_id)], limit=1).unlink()

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.WISHLIST_REMOVE_SUCCESS.value[1],
                data={'product_id': product_id}
            ).to_response()

        except Exception as e:
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()
