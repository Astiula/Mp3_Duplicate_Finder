"""Metadata is used only after an audio-based candidate is identified."""
import unicodedata


def tag_key(value):
    return " ".join(unicodedata.normalize("NFC", str(value or "")).split()).casefold()


def tag_identity(item):
    tags = item.get("tags") or {}
    return tag_key(tags.get("TIT2")), tag_key(tags.get("TPE1"))


def compare_tags(left, right):
    a, b = tag_identity(left), tag_identity(right)
    # A known disagreement is stronger evidence than a missing second field.
    if any(x and y and x != y for x, y in zip(a, b)):
        return "conflict"
    if all(a) and all(b):
        return "match"
    return "missing"
