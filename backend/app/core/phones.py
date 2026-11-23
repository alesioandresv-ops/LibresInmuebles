"""Normalización de números de teléfono para la lista de inmobiliarias bloqueadas."""

import re


def normalize_phone(value: str | None) -> str | None:
    """Devuelve el número en formato local de 10 dígitos (área + número).

    Acepta formatos internacionales de Argentina (``+54 9 377 244-0937``),
    con ``54`` sin el ``9`` y números locales. Devuelve ``None`` si no hay
    dígitos.
    """
    if not value:
        return None
    digits = re.sub(r"\D", "", value)
    if not digits:
        return None
    if len(digits) == 13 and digits.startswith("549"):
        return digits[3:]
    if len(digits) == 12 and digits.startswith("54"):
        return digits[2:]
    if len(digits) > 10:
        return digits[-10:]
    return digits
