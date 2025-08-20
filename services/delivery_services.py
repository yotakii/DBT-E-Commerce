import requests
import logging
from typing import Any, Optional
from ..utils.responses import ErrorResponse, SuccessResponse, StatusCode, ApiMessageResponse

_logger = logging.getLogger(__name__)

class PostajjiDeliveryService:
    def __init__(self, env):
        self.env = env
        self.api_key = self.env['ir.config_parameter'].sudo().get_param('postajji.api_key')
        self.base_url = self.env['ir.config_parameter'].sudo().get_param('postajji.base_url') or 'https://api.postagy.com'

    def create_shipment(self, order) -> ErrorResponse | SuccessResponse:
        """
        Create a shipment in Postajji for the given sale.order.
        """
        try:
            if not self.api_key:
                return ErrorResponse(
                    status_code=StatusCode.INTERNAL_SERVER_ERROR,
                    message=ApiMessageResponse.SERVER_ERROR.value[1],
                    errors={'api_key': 'Postajji API key not configured'}
                )

            partner = order.partner_shipping_id
            payload = {
                "reference": order.name,
                "to": {
                    "name": partner.name,
                    "phone": partner.phone or partner.mobile or '',
                    "street": partner.street or '',
                    "city": partner.city or '',
                    "country": partner.country_id.code or ''
                },
                "parcels": [
                    {
                        "weight": sum(line.product_id.weight * line.product_uom_qty for line in order.order_line) or 1.0
                    }
                ],
                "value": float(order.amount_total or 0.0)
            }
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            url = f"{self.base_url}/shipments"
            _logger.info(f"Creating Postajji shipment for order {order.id}: {payload}")

            response = requests.post(url, json=payload, headers=headers, timeout=15)
            response.raise_for_status()
            data = response.json()
            _logger.info(f"Postajji response for order {order.id}: {data}")

            tracking_number = data.get('tracking_number') or data.get('awb')
            if not tracking_number:
                return ErrorResponse(
                    status_code=StatusCode.INTERNAL_SERVER_ERROR,
                    message="No tracking number returned from Postajji",
                    errors={'response': data}
                )

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.ORDER_CONFIRMED.value[1],
                data={
                    'tracking_number': tracking_number,
                    'details': data
                }
            )

        except requests.HTTPError as http_err:
            _logger.error(f"HTTP error creating shipment: {http_err}")
            return ErrorResponse(
                status_code=response.status_code if 'response' in locals() else StatusCode.INTERNAL_SERVER_ERROR,
                message="Postajji API HTTP error",
                errors={'error': str(http_err)}
            )
        except Exception as e:
            _logger.exception("Unexpected error creating Postajji shipment")
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'error': str(e)}
            )

    def cancel_shipment(self, tracking_number: str) -> ErrorResponse | SuccessResponse:
        """
        Cancel a shipment in Postajji by tracking number.
        """
        try:
            if not self.api_key:
                return ErrorResponse(
                    status_code=StatusCode.INTERNAL_SERVER_ERROR,
                    message=ApiMessageResponse.SERVER_ERROR.value[1],
                    errors={'api_key': 'Postajji API key not configured'}
                )

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            url = f"{self.base_url}/shipments/{tracking_number}/cancel"
            _logger.info(f"Cancelling Postajji shipment: {tracking_number}")

            response = requests.post(url, headers=headers, timeout=15)
            response.raise_for_status()
            data = response.json()

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message="Shipment cancelled successfully",
                data=data
            )

        except Exception as e:
            _logger.exception("Error cancelling Postajji shipment")
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'error': str(e)}
            )

    def get_shipment_status(self, tracking_number: str) -> ErrorResponse | SuccessResponse:
        """
        Retrieve shipment status from Postajji by tracking number.
        """
        try:
            if not self.api_key:
                return ErrorResponse(
                    status_code=StatusCode.INTERNAL_SERVER_ERROR,
                    message=ApiMessageResponse.SERVER_ERROR.value[1],
                    errors={'api_key': 'Postajji API key not configured'}
                )

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            url = f"{self.base_url}/shipments/{tracking_number}"
            _logger.info(f"Fetching Postajji shipment status: {tracking_number}")

            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()
            data = response.json()

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message="Shipment status fetched successfully",
                data=data
            )

        except Exception as e:
            _logger.exception("Error fetching Postajji shipment status")
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'error': str(e)}
            )
