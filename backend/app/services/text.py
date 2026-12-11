import unicodedata


def normalize_search(*parts: str | None) -> str:
    """Lowercase text without Vietnamese diacritics, for simple LIKE search.

    "Khám phá Đại dương" -> "kham pha dai duong"
    """
    text = " ".join(p for p in parts if p)
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return " ".join(text.lower().split())
