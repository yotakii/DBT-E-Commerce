from enum import Enum
import json
from odoo.http import Response


class ApiMessageResponse(Enum):
    # General responses
    SUCCESS = ("success", "Operation completed successfully.")
    FAILURE = ("failure", "An error occurred while processing the request.")

    # Authentication responses
    UNAUTHORIZED = ("unauthorized", "You are not authorized to perform this action.")
    INVALID_CREDENTIALS = ("invalid_credentials", "Invalid username or password.")
    TOKEN_EXPIRED = ("token_expired", "Your session has expired. Please log in again.")

    # Validation responses
    MISSING_PARAMETERS = ("missing parameters", "Required parameters are missing.")
    INVALID_DATA = ("invalid data", "Invalid data format.")

    # Record-related responses
    RECORD_NOT_FOUND = ("record_not_found", "Requested record does not exist.")
    DUPLICATE_RECORD = ("duplicate_record", "A record with the same data already exists.")

    # Permission responses
    FORBIDDEN = ("forbidden", "You do not have permission to perform this action.")

    # Internal Server Error
    SERVER_ERROR = ("server error", "An unexpected error occurred. Please try again later.")

    REGISTER_SUCCESSFULLY = ("success", "User registered successfully.")
    REGISTER_ERROR = ("failure", "Unexpected error during registration.")

    LOG_IN_SUCCESSFULLY = ("success", "Log-in successfully")

    WISHLIST_ADD_SUCCESS = ("success", "Product added to wishlist successfully")
    WISHLIST_REMOVE_SUCCESS = ("remove_successfully", "Product removed from wishlist successfully")
    WISHLIST_ITEMS_FETCHED = ("success", "Wishlist items fetched successfully")
    WISHLIST_ITEM_NOT_FOUND = ("failure", "Wishlist item not found")
    WISHLIST_ITEM_EXISTS = ("exists", "Wishlist Item Exists")

    MISSING_REQUIRED_FIELD = ("missing fields", "Missing Required Field")

    CART_FETCHED = ("success", "Cart retrieved successfully")
    CART_EMPTY = ("empty", "Cart is empty")
    CART_ITEM_ADDED = ("success", "Item added to cart successfully")
    CART_ITEM_UPDATED = ("success", "Cart item updated successfully")
    CART_ITEM_REMOVED = ("removed", "Item removed from cart successfully")
    CART_CLEARED = ("success", "Cart cleared successfully")
    CART_NOT_FOUND = ("record_not_found", "No active cart found")
    CART_ITEM_NOT_FOUND = ("record_not_found", "Cart item not found")
    INVALID_VARIANT = ("failure", "Invalid product variant configuration")

    COUNTRIES_FETCHED = ("success", "Countries list retrieved successfully")
    CURRENCIES_FETCHED = ("success", "Active currencies retrieved successfully")
    LANGUAGES_FETCHED = ("success", "Active languages retrieved successfully")
    PROFILE_UPDATED = ("success", "Profile updated successfully")

    TOO_MANY_REQUESTS = ("failure", "Too many requests. Please try again later.")

    IMAGE_UPDATED = ("success", "Profile image updated successfully")
    MISSING_IMAGE_FILE = ("failure", "No image file provided")
    INVALID_IMAGE = ("validation", "Invalid image file")
    REMOVE_IMAGE_SUCCESSFULLY = ("success", "Profile images removed")

    INVALID_QUANTITY = ("invalid", "Quantity must be a positive number")
    ADDRESSES_FETCHED = ("success", "Addresses retrieved successfully")
    INVALID_PASSWORD = ("failure", "Current password is incorrect")
    PASSWORD_CHANGE_FAILED = ("failure", "Password change failed")
    PASSWORD_UPDATE_SUCCESSFULLY = ("success", "Password updated successfully")
    # orders Messages
    ORDER_CONFIRMED = ("success", "Order Confirm successfully")
    ORDER_FETCHED = ("success", "Order fetached successfully")
    EMPTY_ORDER = ("failure", "there is no order yet.")

    def to_dict(self):
        """Return response as a dictionary."""
        return {"status": self.value[0], "message": self.value[1]}

    def __str__(self):
        """Return string representation of the message."""
        return f"{self.value[0]}: {self.value[1]}"


class StatusCode(Enum):
    """
    Enum that holds HTTP status codes for standardized API responses.

    Purpose:
        This Enum centralizes HTTP status codes used across the API, making it easier to maintain
        and reference codes consistently. Using this Enum allows for clear and readable status
        management, improving code clarity and reducing errors.
    """
    SUCCESS = 200
    CREATED = 201
    BAD_REQUEST = 400
    UNAUTHORIZED = 401
    FORBIDDEN = 403
    NOT_FOUND = 404
    VALIDATION_ERROR = 422
    INTERNAL_SERVER_ERROR = 500
    TOO_MANY_REQUESTS = 400


# Base response class
class ApiResponse:
    """Constructor for the API response class."""

    def __init__(self, status_code=StatusCode.SUCCESS, status=ApiMessageResponse.SUCCESS.to_dict()["status"],
                 message=ApiMessageResponse.SUCCESS.to_dict()["message"], data=None, errors=None):
        self.status = status
        self.status_code = status_code
        self.message = message
        self.data = data
        self.errors = errors

    def to_dict(self):
        """Convert response to a dictionary format."""
        return {
            "status": self.status,
            "message": self.message,
            "data": self.data,
            "errors": self.errors if self.errors else {}
        }

    def to_response(self):
        """Convert to  HTTP response format with JSON."""
        return Response(json.dumps(self.to_dict()), status=self.status_code.value, content_type="application/json")


# Success response class
class SuccessResponse(ApiResponse):
    def __init__(self, data=None, status=ApiMessageResponse.SUCCESS.value[0],
                 message=ApiMessageResponse.SUCCESS.value[1], status_code=StatusCode.SUCCESS):
        super().__init__(status_code=status_code, status=status, message=message, data=data)


# Error response class
class ErrorResponse(ApiResponse):
    def __init__(self, status=ApiMessageResponse.FAILURE.value[0],
                 message=ApiMessageResponse.FAILURE.value[1],
                 status_code=StatusCode.BAD_REQUEST, errors=None):
        super().__init__(status_code=status_code, status=status, message=message, errors=errors)
