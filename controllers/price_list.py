from datetime import datetime

from odoo import http
from odoo.http import request, _logger
from ..utils.responses import SuccessResponse, ErrorResponse, StatusCode, ApiMessageResponse


class MobilePriceListAPIController(http.Controller):

    @http.route('/api/pricelists', type='http', auth='public', methods=['GET'], csrf=False, cors='*')
    def get_active_pricelists(self):
        """
        Get all active pricelists
        ---
        Response:
        - id: Integer - Pricelist ID
        - name: String - Pricelist name
        - currency: String/Null - Pricelist currency
        - image_url: String/Null - URL for pricelist image
        """
        try:
            # Fetch active pricelists, ensure sudo for public access
            pricelists = request.env["product.pricelist"].sudo().search([
                ("active", "=", True),
            ])

            result = []
            for pl in pricelists:
                # Safe singleton access for currency
                currency_name = pl.currency_id.name if pl.currency_id else None

                # Prepare image URL safely
                image_url = None
                if pl.image_1920:
                    image_url = f"/web/image/product.pricelist/{pl.id}/image_1920"

                result.append({
                    "id": pl.id,
                    "name": pl.name,
                    "currency": currency_name,
                    "image_url": image_url,
                })

            return SuccessResponse(
                message=ApiMessageResponse.SUCCESS.value[1],
                status=ApiMessageResponse.SUCCESS.value[0],
                status_code=StatusCode.SUCCESS,
                data=result
            ).to_response()

        except Exception as e:
            _logger.error("Error fetching active pricelists: %s", e, exc_info=True)
            return ErrorResponse(
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                status=ApiMessageResponse.SERVER_ERROR.value[0],
                status_code=StatusCode.SERVER_ERROR,
                errors={"exception": str(e)}
            ).to_response()
