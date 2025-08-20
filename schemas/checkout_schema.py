from marshmallow import Schema, fields, validate, validates, ValidationError, validates_schema
from odoo import _
from odoo.http import request


class PaymentTransactionSchema(Schema):
    cart_id = fields.Integer(
        required=True,
        error_messages={"required": _("Cart ID is required")}
    )

    payment_provider_id = fields.Integer(
        required=True,
        error_messages={"required": _("Payment provider ID is required")}
    )

    shipping_address_id = fields.Integer(
        required=True,
        error_messages={"required": _("Shipping address ID is required")}
    )

    @validates_schema
    def validate_ids(self, data, **kwargs):
        """Validate payment_provider_id and shipping_address_id against database"""
        # Validate payment_provider_id
        if 'payment_provider_id' in data:
            provider_id = data['payment_provider_id']
            if provider_id <= 0:
                raise ValidationError(
                    _("Payment provider ID must be positive"),
                    "payment_provider_id"
                )

            if not request.env['payment.provider'].sudo().browse(provider_id).exists():
                raise ValidationError(
                    _("Payment provider does not exist"),
                    "payment_provider_id"
                )

            # Additional provider checks
            provider = request.env['payment.provider'].sudo().browse(provider_id)
            if not provider.is_published:
                raise ValidationError(
                    _("Payment provider is not published"),
                    "payment_provider_id"
                )
            if provider.state != 'enabled':
                raise ValidationError(
                    _("Payment provider is not enabled"),
                    "payment_provider_id"
                )

        # Validate shipping_address_id
        if 'shipping_address_id' in data:
            address_id = data['shipping_address_id']
            if address_id <= 0:
                raise ValidationError(
                    _("Shipping address ID must be positive"),
                    "shipping_address_id"
                )

            if not request.env['res.partner'].sudo().search_count([
                ('id', '=', address_id),
                ('type', '=', 'delivery'),
                ('parent_id', '!=', False)
            ]):
                raise ValidationError(
                    _("Shipping address does not exist or is invalid"),
                    "shipping_address_id"
                )

            # Additional address checks
            address = request.env['res.partner'].sudo().browse(address_id)
            if not address.active:
                raise ValidationError(
                    _("Shipping address is archived"),
                    "shipping_address_id"
                )
            if not address.country_id:
                raise ValidationError(
                    _("Shipping address requires a country"),
                    "shipping_address_id"
                )
