"""Answer normalization and hashing. Must match game/answer.js exactly."""
import hashlib
import re
from decimal import Decimal

# One explicit whitespace set, identical to game/answer.js.
_WS = " \t\n\r\f\v\u00a0"
_WS_RE = re.compile("[" + _WS + "]+")
_NUM = re.compile(r"-?[0-9]+(\.[0-9]+)?")
_LEADING_DOT = re.compile(r"(-?)(\.[0-9]+)")
_LEADING_ZEROS = re.compile(r"^(-?)0+(?=[0-9])")


def _trim_zeros(s: str) -> str:
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def _number(s: str) -> str:
    s = s.replace(" ", "").replace(",", "")
    m = _LEADING_DOT.fullmatch(s)
    if m:
        s = m.group(1) + "0" + m.group(2)
    if _NUM.fullmatch(s):
        return _trim_zeros(_LEADING_ZEROS.sub(r"\1", s))
    return s


def _round_to(s: str, d: int) -> str:
    """Round a canonical decimal string to d places, half away from zero, on
    the digits themselves (no binary floats). Non-numbers pass through."""
    if not _NUM.fullmatch(s):
        return s
    neg = s.startswith("-")
    if neg:
        s = s[1:]
    ip, _, fp = s.partition(".")
    if len(fp) <= d:
        return ("-" if neg and s != "0" else "") + s
    digits = list(ip + fp[:d])
    if fp[d] >= "5":
        k = len(digits) - 1
        while k >= 0 and digits[k] == "9":
            digits[k] = "0"
            k -= 1
        if k < 0:
            digits.insert(0, "1")
        else:
            digits[k] = str(int(digits[k]) + 1)
    cut = len(digits) - d
    out = "".join(digits[:cut]) + ("." + "".join(digits[cut:]) if d > 0 else "")
    out = _LEADING_ZEROS.sub(r"\1", _trim_zeros(out))
    return ("-" if neg and out != "0" else "") + out


def _check_decimals(decimals):
    if decimals is None:
        return None
    if isinstance(decimals, bool) or not isinstance(decimals, int) or decimals < 0:
        raise ValueError("decimals must be a whole number, 0 or more")
    return decimals


def normalize_answer(raw: str, mode: str, decimals=None) -> str:
    """decimals (optional, number and percent modes): round to that many
    places after any percent scaling. Leave it out for exact matching."""
    dec = _check_decimals(decimals)
    s = raw.strip(_WS).lower()
    if mode == "text":
        return s
    if mode == "number":
        s = _number(s)
        return s if dec is None else _round_to(s, dec)
    if mode == "percent":
        had_pct = s.endswith("%")
        if had_pct:
            s = s[:-1]
        s = _number(s)
        if not had_pct and _NUM.fullmatch(s) and not s.startswith("-"):
            d = Decimal(s)
            if 0 < d < 1:
                s = _trim_zeros(format(d.scaleb(2), "f"))
        return s if dec is None else _round_to(s, dec)
    if mode == "sorted-list":
        # Empty and repeated items are dropped: "A, B, A" is "A,B"
        items = {p for p in _WS_RE.sub("", raw.upper()).split(",") if p}
        return ",".join(sorted(items))
    raise ValueError(f"unknown mode: {mode}")


def hash_answer(salt: str, normalized: str) -> str:
    return hashlib.sha256((salt + normalized).encode("utf-8")).hexdigest()


def hash_item(salt: str, item: str) -> str:
    """Hash of one normalized (upper-case, no whitespace) list item, for
    partial credit on list answers. The "item:" prefix keeps it distinct from
    a one-item answer hash."""
    return hash_answer(salt, "item:" + item)
