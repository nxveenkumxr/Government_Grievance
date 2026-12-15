from rest_framework.views import exception_handler


def _extract_error_message(data):
    """Extract a concise human-readable message from DRF error payloads."""
    if isinstance(data, dict):
        if "detail" in data:
            return str(data["detail"])
        for key, value in data.items():
            if isinstance(value, list) and value:
                return f"{key}: {value[0]}"
            if isinstance(value, str):
                return f"{key}: {value}"
    elif isinstance(data, list) and data:
        return str(data[0])
    return "Request could not be processed."


def custom_exception_handler(exc, context):
    """Normalize DRF error responses for Web and Android API clients."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    original_data = response.data
    response.data = {
        "success": False,
        "status_code": response.status_code,
        "message": _extract_error_message(original_data),
        "errors": original_data,
    }
    return response
