from decimal import Decimal

CURRENCY_EXPONENTS: dict[str, int] = {
    "USD": 2,
    "EUR": 2,
    "GBP": 2,
    "INR": 2,
    "CAD": 2,
    "AUD": 2,
    "SGD": 2,
    "AED": 2,
    "CHF": 2,
    "JPY": 0,
    "KRW": 0,
    "KWD": 3,
    "BHD": 3,
    "OMR": 3,
}

CURRENCY_SYMBOLS: dict[str, str] = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "INR": "₹",
    "CAD": "CA$",
    "AUD": "A$",
    "SGD": "S$",
    "AED": "AED ",
    "CHF": "CHF ",
    "JPY": "¥",
    "KRW": "₩",
    "KWD": "KWD ",
    "BHD": "BHD ",
    "OMR": "OMR ",
}


def get_currency_exponent(currency: str) -> int:
    """Return minor-unit exponent for an ISO 4217 currency code."""
    return CURRENCY_EXPONENTS.get(currency.upper(), 2)


def get_currency_symbol(currency: str) -> str:
    """Return display symbol for an ISO 4217 currency code."""
    code = currency.upper()
    return CURRENCY_SYMBOLS.get(code, f"{code} ")


def minor_to_decimal(amount_minor: int, currency: str) -> Decimal:
    """Convert integer minor units to exact Decimal major units."""
    exponent = get_currency_exponent(currency)
    scale = Decimal(10) ** exponent
    return Decimal(amount_minor) / scale
