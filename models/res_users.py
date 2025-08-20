from odoo import models, fields, api
from odoo.exceptions import ValidationError
import re
from datetime import datetime, timedelta


class ResUsers(models.Model):
    _inherit = 'res.users'

    verified = fields.Boolean(default=False)
    login_attempts = fields.Integer(string='Failed Login Attempts', default=0)
    account_locked_until = fields.Datetime(string='Account Locked Until')
    password_last_changed = fields.Datetime(string='Last Password Change', default=fields.Datetime.now)

    preferred_currency_id = fields.Many2one(
        'res.currency',
        string='Preferred Currency',
        domain=[('active', '=', True)],
    )

    def get_full_profile_data(self):
        """Return user and related partner info for e-commerce"""
        self.ensure_one()
        partner = self.partner_id

        image_url = f"/web/image/res.partner/{partner.id}/image_1920"

        return {
            "id": self.id,
            "name": self.name,
            "login": self.login,
            "verified": self.verified,
            "email": self.email,
            "lang": self.lang,
            "currency": {
              "id": self.preferred_currency_id.id,
              "name": self.preferred_currency_id.name,
              "symbol": self.preferred_currency_id.symbol,
            },
            "partner": {
                "id": partner.id,
                "street": partner.street,
                "street2": partner.street2,
                "city": partner.city,
                "zip": partner.zip,
                "country": partner.country_id.name if partner.country_id else None,
                "lang": partner.lang,
                "image_url": image_url,
            }
        }

    def verify_user_account(self, otp):
        """Verify user account using the provided OTP."""
        self.ensure_one()

        # Search for a valid OTP code
        otp_record = self.env['otp.code'].search([
            ('user_id', '=', self.id),
            ('expiry', '>=', fields.Datetime.now()),
            ('is_used', '=', False)
        ], limit=1)

        # Validate OTP record exists
        if not otp_record:
            return False

        # Compare hashed OTPs
        hashed_input = otp_record._hash_otp(otp)
        is_valid_otp = hashed_input == otp_record.hashed_otp

        if is_valid_otp:
            self.verified = True
            otp_record.is_used = True  # Mark the OTP as used
            return True

        return False

    def _update_user_profile(self, vals):
        """
        Update user profile with validated data
        :param vals: {'user_vals': {}, 'partner_vals': {}}
        :return: {'success': bool, 'message': str, 'errors': dict}
        """
        try:
            self.ensure_one()

            if vals.get('user_vals'):
                self.sudo().write(vals['user_vals'])
                self.sudo().preference_save()

            # Update partner fields
            if vals.get('partner_vals'):
                self.partner_id.sudo().write(vals['partner_vals'])

            return {'success': True,
                    'message': 'Profile updated'}

        except ValidationError as ve:
            return {
                'success': False,
                'message': str(ve),
                'errors': {'validation': str(ve)}
            }
        except Exception as e:
            return {
                'success': False,
                'message': 'Failed to update profile',
                'errors': {'server': str(e)}
            }
