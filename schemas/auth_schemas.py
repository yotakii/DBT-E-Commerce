from marshmallow import Schema, fields, validates, ValidationError, validates_schema, validate
from marshmallow.validate import Length, Email, Regexp
from odoo.http import request
import re


def validate_phone_format(value):
    # Ensure the number contains only digits
    if not value.isdigit():
        raise ValidationError("Phone number must contain only digits.")

    # Reject country code formats
    if value.startswith('963') or value.startswith('00963') or value.startswith('+963'):
        raise ValidationError("Phone number must not include a country code (e.g., +963 or 00963). Use local format starting with 0.")

    # Must start with 0 and be exactly 10 digits
    if not value.startswith('0'):
        raise ValidationError("Phone number must start with '0'.")
    if len(value) != 10:
        raise ValidationError("Phone number must be exactly 10 digits long.")

    # Passed all checks
    return


class SignInSchema(Schema):
    login = fields.String(required=True)
    password = fields.String(required=True)


class SignUpSchema(Schema):
    name = fields.String(
        required=True,
        validate=Length(min=2, error="Name must be at least 2 characters long.")
    )
    login = fields.String(
        required=True,
        validate=validate_phone_format
    )
    password = fields.String(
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

    @validates_schema
    def validate_login_uniqueness(self, data, **kwargs):
        # Optional: check if the login (email) already exists in the database
        existing_user = request.env['res.users'].sudo().search([('login', '=', data['login'])], limit=1)
        if existing_user:
            raise ValidationError("This phone is already registered.", field_name="login")


class OTPSchema(Schema):
    otp = fields.String(
        required=True,
        validate=validate.Length(equal=6),
        error_messages={
            "required": "OTP is required.",
            "validator_failed": "OTP must be exactly 6 characters."
        }
    )


class AffiliateLinkSchema:
    pass