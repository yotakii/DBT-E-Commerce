from odoo import models, fields, api
from datetime import datetime, timedelta
import random
import hashlib


class OtpCode(models.Model):
    _name = 'otp.code'
    _description = 'OTP Code'

    user_id = fields.Many2one('res.users', required=True, ondelete='cascade')
    hashed_otp = fields.Char(string='Hashed OTP', required=True)
    expiry = fields.Datetime(string='Expiry Time', required=True)
    is_used = fields.Boolean(default=False)

    @api.model
    def _hash_otp(self, otp):
        return hashlib.sha256(otp.encode('utf-8')).hexdigest()

    @api.model
    def generate_otp(self, user):
        otp = str(random.randint(100000, 999999))
        hashed = self._hash_otp(otp)
        expiry = datetime.utcnow() + timedelta(minutes=5)

        self.env['otp.code'].sudo().search([
            ('user_id', '=', user.id),
            ('is_used', '=', False),
        ]).unlink()

        self.sudo().create({
            'user_id': user.id,
            'hashed_otp': hashed,
            'expiry': expiry,
        })
        return otp

    @api.model
    def _delete_expired_otps(self):
        now = datetime.utcnow()
        expired_otps = self.sudo().search([
            ('expiry', '<', now)
        ])
        expired_otps.unlink()
