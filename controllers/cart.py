from odoo import http, fields
from odoo.http import request
from ..utils.responses import SuccessResponse, ErrorResponse, StatusCode, ApiMessageResponse
from ..utils.decorators import require_auth_header
from ..utils.auth import get_user
from ..services.product_services import ProductService
from ..services.cart_services import CartServices
import logging

_logger = logging.getLogger(__name__)


class MobileCartAPIController(http.Controller):

    @http.route('/api/cart', type='http', auth='public', methods=['GET'], csrf=False, cors='*')
    @require_auth_header("access")
    def get_cart(self):
        """
        Get user's cart with all items
        """
        try:
            PS: ProductService = ProductService(request)
            CS: CartServices = CartServices(request)
            # Get authenticated user
            user = get_user(request.env, user_id=request.token_payload['sub'])
            if isinstance(user, ErrorResponse):
                return user.to_response()

            context = {
                'lang': user.lang,
                'display_default_code': False,
                'bin_size': True,
                'force_price_recomputation': True,
                'force_translation': True
            }
            env = request.env(user=user.id)
            currency = user.preferred_currency_id.name if user.preferred_currency_id else user.company_id.currency_id.name
            pricelist = PS.get_pricelist_for_currency(currency)
            print(pricelist)
            # Get or create cart
            order = CS.get_or_create_cart(env, user.partner_id, context, pricelist)

            if not order:
                return SuccessResponse(
                    status_code=StatusCode.SUCCESS,
                    message=ApiMessageResponse.CART_EMPTY.value[1],
                    data={'cart': None}
                ).to_response()

            # Prepare cart data
            cart_data = CS.prepare_cart_data(order, context)

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.CART_FETCHED.value[1],
                data={'cart': cart_data}
            ).to_response()

        except Exception as e:
            _logger.error("Failed to fetch cart: %s", str(e))
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/cart/add', type='http', auth='public', methods=['POST'], csrf=False, cors='*')
    @require_auth_header("access")
    def add_to_cart(self):
        """
        Add product to cart
        Expects JSON: {"product_id": 123, "quantity": 1, "variant_attributes": {}}
        """
        try:
            PS: ProductService = ProductService(request)
            CS: CartServices = CartServices(request)
            # Get authenticated user
            user = get_user(request.env, user_id=request.token_payload['sub'])
            if isinstance(user, ErrorResponse):
                return user.to_response()

            context = {
                'lang': user.lang,
                'display_default_code': False,
                'bin_size': True,
                'force_price_recomputation': True,
                'force_translation': True
            }
            env = request.env(user=user.id)
            request_data = request.get_json_data()
            product_id = request_data.get('product_id')
            quantity = float(request_data.get('quantity', 1))
            product_data = {
                'product_id': product_id,
                'quantity': quantity,
                'variant_attributes': request_data.get('variant_attributes', {})
            }

            if not product_id:
                return ErrorResponse(
                    status_code=StatusCode.BAD_REQUEST,
                    message=ApiMessageResponse.MISSING_REQUIRED_FIELD.value[1],
                    errors={'product_id': 'Product ID is required'}
                ).to_response()

            pricelist = PS.get_pricelist_for_currency(user.preferred_currency_id.name)

            order = CS.add_product_to_cart(env, pricelist, user, context, product_data)

            return order.to_response()

        except ValueError as e:
            return ErrorResponse(
                status_code=StatusCode.BAD_REQUEST,
                message=ApiMessageResponse.INVALID_DATA.value[1],
                errors={'parameters': str(e)}
            ).to_response()
        except Exception as e:
            _logger.error("Failed to add to cart: %s", str(e))
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/cart/update_quantity', type='http', auth='public', methods=['POST'], csrf=False, cors='*')
    @require_auth_header("access")
    def update_cart_quantity(self):
        """
        Update quantity of an item in cart
        Expects JSON: {
            "line_id": 123,
            "new_quantity": 2
        }
        """
        try:
            CS: CartServices = CartServices(request)
            # Get authenticated user
            user = get_user(request.env, user_id=request.token_payload['sub'])
            if isinstance(user, ErrorResponse):
                return user.to_response()

            context = {
                'lang': user.lang,
                'display_default_code': False,
                'bin_size': True,
                'force_price_recomputation': True,
                'force_translation': True
            }
            request_data = request.get_json_data()
            line_id = request_data.get('line_id')
            new_quantity = request_data.get('new_quantity')
            env = request.env(user=user.id)

            # Validate input
            if not line_id:
                return ErrorResponse(
                    status_code=StatusCode.BAD_REQUEST,
                    message=ApiMessageResponse.MISSING_REQUIRED_FIELD.value[1],
                    errors={'line_id': 'Line ID is required'}
                ).to_response()

            if new_quantity is None or float(new_quantity) < 0:
                return ErrorResponse(
                    status_code=StatusCode.BAD_REQUEST,
                    message=ApiMessageResponse.INVALID_QUANTITY.value[1],
                    errors={'quantity': 'Quantity must be positive'}
                ).to_response()

            line = CS.update_product_cart(env, user, context, line_id, new_quantity)
            return line.to_response()
        except ValueError as e:
            return ErrorResponse(
                status_code=StatusCode.BAD_REQUEST,
                message=ApiMessageResponse.INVALID_DATA.value[1],
                errors={'parameters': str(e)}
            ).to_response()
        except Exception as e:
            _logger.error("Failed to update cart quantity: %s", str(e))
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/cart/remove', type='http', auth='public', methods=['DELETE'], csrf=False, cors='*')
    @require_auth_header("access")
    def remove_from_cart(self):
        """
        Remove item from cart
        Expects JSON: {"line_id": 456}
        """
        try:
            PS: ProductService = ProductService(request)
            CS: CartServices = CartServices(request)
            # Get authenticated user
            user = get_user(request.env, user_id=request.token_payload['sub'])
            if isinstance(user, ErrorResponse):
                return user.to_response()

            context = {
                'lang': user.lang,
                'display_default_code': False,
                'bin_size': True,
                'force_price_recomputation': True,
                'force_translation': True
            }
            env = request.env(user=user.id)
            request_data = request.get_json_data()
            line_id = request_data.get('line_id')

            if not line_id:
                return ErrorResponse(
                    status_code=StatusCode.BAD_REQUEST,
                    message=ApiMessageResponse.MISSING_REQUIRED_FIELD.value[1],
                    errors={'line_id': 'Line ID is required'}
                ).to_response()

            pricelist = PS.get_pricelist_for_currency(user.preferred_currency_id.name)

            order = CS.remove_product_from_cart(env, user, context, pricelist, line_id)

            return order.to_response()

        except ValueError as e:
            return ErrorResponse(
                status_code=StatusCode.BAD_REQUEST,
                message=ApiMessageResponse.INVALID_DATA.value[1],
                errors={'parameters': str(e)}
            ).to_response()
        except Exception as e:
            _logger.error("Failed to remove from cart: %s", str(e))
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()


