import json
from odoo.http import request
from .responses import ErrorResponse, StatusCode


def parse_json_request():
    """
    Safely parse JSON from the request body.
    Returns a tuple (data_dict, error_response), where one of them is None.
    """
    raw_data = request.httprequest.data
    if isinstance(raw_data, bytes):
        raw_data = raw_data.decode("utf-8")

    try:
        json_data = json.loads(raw_data)
        return json_data
    except json.JSONDecodeError:
        return ErrorResponse(
            message="Invalid JSON format",
            status="error",
            status_code=StatusCode.BAD_REQUEST
        )