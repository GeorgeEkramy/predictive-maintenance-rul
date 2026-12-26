"""Turns validation failures into sentences a person can act on, never repeating what was typed."""

LABELS = {
    "air_c": "Air temperature",
    "asset": "Machine name",
    "failure_cost": "Cost when one fails",
    "history": "Record of parts",
    "look_ahead": "How far ahead to look",
    "planned_cost": "Cost of replacing one as planned",
    "ball_mm": "Ball diameter",
    "balls": "Number of balls",
    "bearing": "Bearing",
    "contact_deg": "Contact angle",
    "pitch_mm": "Pitch diameter",
    "rate": "Samples per second",
    "recording": "Vibration recording",
    "rpm": "Shaft speed",
    "errors": "Error log",
    "grade": "Quality grade",
    "healthy_percent": "Healthy part",
    "log": "Machine log",
    "machines": "Machine list",
    "maintenance": "Maintenance log",
    "process_c": "Process temperature",
    "report": "Disk report",
    "speed_rpm": "Rotation speed",
    "telemetry": "Sensor readings",
    "torque_nm": "Torque",
    "wear_min": "Tool wear",
    "size": "Machine size",
    "support": "How it is mounted",
    "velocity": "Vibration speed",
    "current_password": "Current password",  # nosec B105
    "name": "Name",
    "new_password": "New password",  # nosec B105
    "note": "Note",
    "password": "Password",  # nosec B105
    "recovery_code": "Recovery code",
    "role": "Role",
    "username": "Username",
    "window": "Smoothing",
}

# pydantic's error type -> (sentence, the name of the limit in its context)
SENTENCES: dict[str, tuple[str, str | None]] = {
    "missing": ("{field} is required.", None),
    "string_too_short": ("{field} is too short. It needs at least {limit} characters.", "min_length"),
    "string_too_long": ("{field} is too long. The most is {limit} characters.", "max_length"),
    "string_pattern_mismatch": ("{field} contains characters that are not allowed.", None),
    "greater_than_equal": ("{field} must be at least {limit}.", "ge"),
    "greater_than": ("{field} must be more than {limit}.", "gt"),
    "less_than_equal": ("{field} must be at most {limit}.", "le"),
    "less_than": ("{field} must be less than {limit}.", "lt"),
    "too_short": ("{field} needs at least {limit} entries.", "min_length"),
    "too_long": ("{field} has too many entries. The most is {limit}.", "max_length"),
    "float_type": ("{field} must be a number.", None),
    "float_parsing": ("{field} must be a number.", None),
    "finite_number": ("{field} must be a number.", None),
    "int_parsing": ("{field} must be a whole number.", None),
    "datetime_parsing": ("{field} is not a valid date and time.", None),
    "datetime_from_date_parsing": ("{field} is not a valid date and time.", None),
    "timezone_aware": ("{field} is not a valid date and time.", None),
    "literal_error": ("{field} is not one of the allowed choices.", None),
    "enum": ("{field} is not one of the allowed choices.", None),
    "extra_forbidden": ("{field} is not expected here.", None),
    "json_invalid": ("The request could not be read. Reload the page and try again.", None),
}


def explain(error: dict) -> dict:
    """One entry of pydantic's ``errors()`` as a field, a sentence and the values that fill it."""
    path = [str(part) for part in error["loc"][1:]]
    name = next((part for part in reversed(path) if not part.isdigit()), "request")
    sentence, limit = SENTENCES.get(error["type"], ("{field} is not valid.", None))
    values: dict[str, object] = {"field": LABELS.get(name, name)}
    if limit:
        value = error["ctx"][limit]
        values["limit"] = int(value) if float(value).is_integer() else value
    return {
        "field": ".".join(path),
        "message": sentence,
        "values": values,
        "detail": sentence.format(**values),
    }
