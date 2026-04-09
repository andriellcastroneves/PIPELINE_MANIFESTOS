def clean_text(value):
    if value is None:
        return None

    if not isinstance(value, str):
        return value

    value = value.strip()

    if value == "":
        return None

    return value


def clean_record(record: dict) -> dict:
    cleaned = {}

    for key, value in record.items():
        cleaned[key] = clean_text(value)

    return cleaned