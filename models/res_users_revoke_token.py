from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)


class TokenBlacklist(models.Model):
    _name = 'auth.token.blacklist'
    _description = 'Blacklisted Refresh Tokens'

    token = fields.Char(required=True, index=True)
    user_id = fields.Many2one('res.users', string='User', required=True, ondelete='cascade')
    expires_at = fields.Datetime(required=True)
    added_at = fields.Datetime(default=fields.Datetime.now)

    _sql_constraints = [
        ('unique_token', 'unique(token)', 'Token already blacklisted!')
    ]

    @api.model
    def clean_expired_tokens(self):
        """Clean up expired blacklisted tokens"""
        expired_tokens = self.search([
            ('expires_at', '<', fields.Datetime.now())
        ])
        
        if expired_tokens:
            # Log cleanup for audit
            _logger.info(
                "Cleaning up %s expired blacklisted tokens",
                len(expired_tokens)
            )
            expired_tokens.unlink()
        
        return True