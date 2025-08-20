from ..utils.responses import SuccessResponse, ErrorResponse, StatusCode, ApiMessageResponse
from ..utils.auth import get_user, JWTAuth


class UserServices:
    def __init__(self, request):
        self.request = request

    def _prepare_profile_data(self, user, data):
        """Validate and prepare profile update data"""
        vals = {
            'name': data.get('name', user.name),
            'lang': data.get('lang', "en_US"),
            'preferred_currency_id': data.get('currency', user.preferred_currency_id.id)
        }

        # Address fields (partner related)
        partner_vals = {
            'street': data.get('street', user.partner_id.street),
            'street2': data.get('street2', user.partner_id.street2),
            'city': data.get('city', user.partner_id.city),
            'zip': data.get('zip', user.partner_id.zip),
            'country_id': int(data['country_id']) if 'country_id' in data else user.partner_id.country_id.id,
        }

        # Remove None values
        partner_vals = {k: v for k, v in partner_vals.items() if v is not None}

        return {
            'user_vals': vals,
            'partner_vals': partner_vals
        }

    def update_user_data(self, user, data):
        # Prepare update data
        update_vals = self._prepare_profile_data(user, data)
        # Perform update
        result = user.sudo()._update_user_profile(update_vals)

        if not result['success']:
            return ErrorResponse(
                status_code=StatusCode.BAD_REQUEST,
                message=result['message'],
                errors=result.get('errors', {})
            )

        return SuccessResponse(
            status_code=StatusCode.SUCCESS,
            message=ApiMessageResponse.PROFILE_UPDATED.value[1],
            status=ApiMessageResponse.PROFILE_UPDATED.value[0],
            data=get_user(self.request.env, self.request.token_payload['sub']).sudo().get_full_profile_data()
        )

    def create_user_address(self, user, address_data):
        try:
            address = self.request.env['res.partner'].sudo().create({
                'parent_id': user.sudo().partner_id.id,
                'type': address_data.get('address_type', 'delivery'),  # or 'invoice'
                'name': address_data.get('name'),
                'street': address_data.get('street'),
                'street2': address_data.get('street2'),
                'city': address_data.get('city'),
                'phone': address_data.get('phone'),
                'country_id': address_data.get('country_id'),
            })

            return SuccessResponse(
                message=ApiMessageResponse.SUCCESS.value[1],
                status=ApiMessageResponse.SUCCESS.value[0],
                status_code=StatusCode.SUCCESS
            )
        except Exception as e:
            return ErrorResponse(
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                status=ApiMessageResponse.SERVER_ERROR.value[0],
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                errors={"server": str(e)}
            )

    def change_user_password(self, user, data):
        credential = {'login': user.sudo().login, 'password': data["old_password"], 'type': 'password'}
        if not user.with_user(user)._check_credentials(credential, {'interactive': True}):
            return ErrorResponse(
                message=ApiMessageResponse.INVALID_PASSWORD.value[1],
                status=ApiMessageResponse.INVALID_PASSWORD.value[0],
                status_code=StatusCode.UNAUTHORIZED
            )

        user.sudo()._change_password(data["new_password"])
        try:
            request_header = self.request.httprequest.headers.get("Authorization")
            token: object = request_header.split(" ")[1]

            response = JWTAuth(self.request).revoke_refresh_token(token)
            if isinstance(response, ErrorResponse):
                return response
        except Exception as e:
            return ErrorResponse(
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                status=ApiMessageResponse.SERVER_ERROR.value[0],
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                errors={"server": str(e)}
            )

        return self.update_login_token(user, data["new_password"])

    def update_login_token(self, user, password):
        try:
            user.with_user(user)._check_credentials(
                {"type": "password", "password": password },
                self.request.env
            )

            auth = JWTAuth(self.request)
            access_token = auth.create_access_token(user.id)
            refresh_token = auth.create_refresh_token(user.id)

            return SuccessResponse(
                status_code=StatusCode.SUCCESS,
                message=ApiMessageResponse.LOG_IN_SUCCESSFULLY.value[1],
                status=ApiMessageResponse.LOG_IN_SUCCESSFULLY.value[0],
                data={
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                }
            )
        except Exception as e:
            return ErrorResponse(
                message=ApiMessageResponse.INVALID_CREDENTIALS.value[1],
                status=ApiMessageResponse.INVALID_CREDENTIALS.value[0],
                status_code=StatusCode.UNAUTHORIZED
            )
