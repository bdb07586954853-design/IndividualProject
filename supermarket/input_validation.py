from supermarket.data_cleaner import MAX_MEMBER_NUMBER, normalise_item_name


def parse_integer(value: str, label: str, *, minimum: int = 1) -> int:
    text = value.strip()
    digits = text.lstrip("0") or "0"
    if text.isascii() and text.isdecimal() and len(digits) <= 19:
        number = int(digits)
        if minimum <= number <= MAX_MEMBER_NUMBER:
            return number
    requirement = "a positive integer" if minimum == 1 else "a non-negative integer"
    raise ValueError(f"{label} must be {requirement} within the SQLite integer range.")


def validate_product_name(value: str) -> str:
    name = normalise_item_name(value)
    if not name or "\0" in name:
        raise ValueError("Enter a valid product name.")
    return name
