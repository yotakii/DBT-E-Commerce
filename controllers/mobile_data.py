from odoo import http, fields
from odoo.http import request
from ..utils.responses import SuccessResponse, ErrorResponse, StatusCode, ApiMessageResponse


class MobileAppDataAPIController(http.Controller):
    @http.route('/api/countries', type='http', auth='public', methods=['GET'], csrf=False, cors='*')
    def get_countries(self):
        # TODO: Add country code and flag image
        """
        Get list of all available countries
        Returns: [{"id": 1, "name": "United States"}, ...]
        """
        try:
            Country = request.env['res.country']
            countries = Country.sudo().search_read(
                domain=[],
                fields=['id', 'name'],
                order='name asc'
            )

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.COUNTRIES_FETCHED.value[1],
                data={'countries': countries}
            ).to_response()

        except Exception as e:
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/currencies', type='http', auth='public', methods=['GET'], csrf=False, cors='*')
    def get_active_currencies(self):
        """
        Get list of all active currencies
        Returns: [{"id": 1, "name": "USD", "full_name": "US Dollar", "symbol": "$", "decimal_places": 2 }, ...]
        """
        try:
            Currency = request.env['res.currency']
            currencies = Currency.sudo().search_read(
                domain=[('active', '=', True)],
                fields=['id', 'name', 'full_name', 'symbol', 'decimal_places'],
                order='name asc'
            )

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.CURRENCIES_FETCHED.value[1],
                data={'currencies': currencies}
            ).to_response()

        except Exception as e:
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/languages', type='http', auth='public', methods=['GET'], csrf=False, cors='*')
    def get_active_languages(self):
        """
        Get list of all active languages
        Returns: [{
            "id": 1,
            "code": "en_US",
            "name": "English (US)",
            "iso_code": "en",
            "direction": "ltr",
            "date_format": "%m/%d/%Y"
        }, ...]
        """
        try:
            Lang = request.env['res.lang']
            languages = Lang.sudo().search_read(
                domain=[('active', '=', True)],
                fields=['id', 'code', 'name', 'iso_code', 'direction', 'date_format'],
                order='name asc'
            )

            # Add additional useful fields
            for lang in languages:
                lang['flag_image'] = f"/web/image/res.lang/{lang['id']}/flag_image"
                lang['short_name'] = lang['name'].split(' ')[0]  # "English" from "English (US)"

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.LANGUAGES_FETCHED.value[1],
                status=ApiMessageResponse.LANGUAGES_FETCHED.value[0],
                data={'languages': languages}
            ).to_response()

        except Exception as e:
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                status=ApiMessageResponse.SERVER_ERROR.value[0],
                errors={'server': str(e)}
            ).to_response()