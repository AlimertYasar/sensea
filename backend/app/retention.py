"""How long things kept against abuse stay, in days. The only place to change them: the code deletes by these numbers and the
legal pages say them (legal.py); tests/test_legal_texts.py fails when the app's privacy page or the store text says another."""

SECURITY_LOG_DAYS = 30  # who did what when, with the hashes of the network and the device
BLOCK_TRACE_DAYS = 365  # what stops a blocked person from opening a new account, counted from the day of the block
INVITE_TRACE_DAYS = 90  # what shows that an invited friend is the same person again, counted from the day they joined
GIFT_TRACE_DAYS = 90  # what shows that somebody had the first gifts of points already, counted from the day they deleted that account


def said(days: int, lang: str) -> str:
    if days % 365 == 0:
        n = days // 365
        return f"{n} yıl" if lang == "tr" else f"{n} year{'s' if n > 1 else ''}"
    return f"{days} gün" if lang == "tr" else f"{days} days"
