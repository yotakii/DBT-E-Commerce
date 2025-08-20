from marshmallow import Schema, fields, validate, validates, ValidationError, validates_schema
from marshmallow.validate import Length, Regexp
import base64
import imghdr
from odoo.http import request
from .auth_schemas import validate_phone_format


class UserProfileUpdateSchema(Schema):
    # Personal Info
    name = fields.String(
        required=False,
        validate=Length(min=2, max=128, error="Name must be between 2 and 128 characters")
    )
    lang = fields.Integer()
    currency = fields.Integer()
    # Address Info
    street = fields.String(required=False, validate=Length(max=128))
    street2 = fields.String(required=False, validate=Length(max=128))
    city = fields.String(required=False, validate=Length(max=64))
    zip = fields.String(required=False, validate=Length(max=24))

    country_id = fields.Integer(required=False)

    @validates_schema
    def validate_ids(self, data, **kwargs):
        """Validate country_id and state_id"""
        if 'country_id' in data and data['country_id']:
            if not request.env or not request.env['res.country'].sudo().search_count([('id', '=', data['country_id'])]):
                raise ValidationError("Invalid country ID", "country_id")

        if 'lang' in data and data['lang']:
            if not request.env or not request.env['res.lang'].search(
                    [('id', '=', data['lang']), ('active', '=', True)]
            ):
                raise ValidationError("Invalid lang code", 'lang')
            else:
                data['lang'] = request.env['res.lang'].search(
                    [('id', '=', data['lang']), ('active', '=', True)]
                ).code

        if 'currency' in data and data['currency']:
            if not request.env or not request.env['res.currency'].search(
                    [('id', '=', data['currency']), ('active', '=', True)]
            ):
                raise ValidationError("invalid currency ID", "currency")


class AddressSchema(Schema):
    name = fields.String(
        required=True,
        validate=Length(min=2, max=128, error="Name must be between 2 and 128 characters")
    )
    # Address Info
    street = fields.String(required=True, validate=Length(max=128))
    street2 = fields.String(required=True, validate=Length(max=128))
    city = fields.String(required=True, validate=Length(max=64))
    phone = fields.String(
        required=True,
        validate=validate_phone_format
    )


    country_id = fields.Integer(required=True)

    @validates_schema
    def validate_ids(self, data, **kwargs):
        """Validate country_id and state_id"""
        if 'country_id' in data and data['country_id']:
            if not request.env or not request.env['res.country'].sudo().search_count([('id', '=', data['country_id'])]):
                raise ValidationError("Invalid country ID", "country_id")


class UpdateUserPasswordSchema(Schema):
    old_password = fields.String(
        required=True,
        error_messages={
            "required": "Current password is required."
        }
    )

    new_password = fields.String(
        required=True,
        validate=[
            validate.Length(min=8, error="Password must be at least 8 characters."),
            validate.Regexp(
                r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,}$",
                error="Password must contain at least: 1 uppercase, 1 lowercase, 1 number, and 1 special character."
            )
        ],
        error_messages={
            "required": "New password is required."
        }
    )

    confirm_password = fields.String(
        required=True,
        error_messages={
            "required": "Please confirm your new password."
        }
    )

    @validates_schema
    def validate_ids(self, data, **kwargs):
        """Validate country_id and state_id"""
        # Custom validation for password confirmation
        if data['new_password'] != data['confirm_password']:
            raise ValidationError({
                'confirm_password': ['New password and confirmation do not match.']
            })
