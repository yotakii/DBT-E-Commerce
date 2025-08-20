from odoo import http
from odoo.http import request
import logging
import json

_logger = logging.getLogger(__name__)


class CheckoutController(http.Controller):

    @http.route('/api/checkout/confirm', type='http', auth='public', methods=['POST'], csrf=False, cors='*')
    def confirm_order_with_reset(self, **kwargs):
        try:
            # Parse raw body
            raw_data = request.httprequest.data.decode("utf-8") or "{}"
            _logger.info("Raw request data: %s", raw_data)

            try:
                data = json.loads(raw_data)
            except Exception as e:
                _logger.error("Invalid JSON body: %s", e)
                return request.json_response({
                    "status": "failure",
                    "message": "Invalid JSON body",
                    "data": None,
                    "errors": {"json": str(e)}
                })

            cart_id = data.get("cart_id")
            shipping_address_id = data.get("shipping_address_id")

            if not cart_id or not shipping_address_id:
                return request.json_response({
                    "status": "failure",
                    "message": "Missing cart_id or shipping_address_id",
                    "data": None,
                    "errors": {"data": "Missing required fields"}
                })

            order = request.env["sale.order"].sudo().browse(cart_id)

            if not order.exists():
                return request.json_response({
                    "status": "failure",
                    "message": "Requested order does not exist.",
                    "data": None,
                    "errors": {"order_id": f"Order {cart_id} not found or not accessible"}
                })

            if order.partner_shipping_id.id != shipping_address_id:
                return request.json_response({
                    "status": "failure",
                    "message": "Shipping address does not match order.",
                    "data": None,
                    "errors": {
                        "shipping_address_id": f"Provided ID {shipping_address_id} does not match order's address {order.partner_shipping_id.id}"
                    }
                })

            if order.state != "draft":
                try:
                    order.button_draft()
                    _logger.info("Order %s reset to draft.", cart_id)
                except Exception as e:
                    _logger.warning("Cannot reset order to draft, proceeding to confirm if allowed: %s", e)

            try:
                order.action_confirm()
            except Exception as e:
                _logger.error("Error confirming order %s: %s", cart_id, e)
                return request.json_response({
                    "status": "failure",
                    "message": "Failed to confirm order",
                    "data": None,
                    "errors": {"order": str(e)}
                })

            tracking_number = f"POSTAJJI-{order.id}"
            order.write({
                "bosta_tracking_number": tracking_number,
                "delivery_status": "shipped",
            })

            return request.json_response({
                "status": "success",
                "message": "Order confirmed successfully",
                "data": {
                    "order_id": order.id,
                    "tracking_number": tracking_number
                },
                "errors": None
            })

        except Exception as e:
            _logger.error("Unexpected error in confirm_order_with_reset: %s", e, exc_info=True)
            return request.json_response({
                "status": "failure",
                "message": "Unexpected server error",
                "data": None,
                "errors": {"exception": str(e)}
            })
