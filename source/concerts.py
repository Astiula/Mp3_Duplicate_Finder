"""Conservative, offline concert identification and non-overwriting file moves."""
import errno
import os
import re
import shutil
import unicodedata
from pathlib import Path

LIVE = "live"
REVIEW = "review"
OTHER = "other"

# An explicit recording marker is stronger evidence than the word "live" on its own.
_STRONG = re.compile(
    r"\b(?:live\s+(?:at|in|from|on\s+stage|version|recording|concert)\b"
    r"|recorded\s+live\b|concert\s+(?:recording|version)\b"
    r"|na\s+żywo\b|wersja\s+koncertowa\b|nagranie\s+koncertowe\b"
    r"|liveaufnahme\b|en\s+vivo\b|ao\s+vivo\b|en\s+directo\b)"
    r"|[([{]\s*live(?:\s+\d{4})?\s*[)\]}]"
    r"|(?:^|\s[-–—]\s)live(?:\s+\d{4})?$", re.I)
_WEAK = re.compile(r"\b(?:live|concert|koncert\w*|bootleg|unplugged)\b", re.I)
_NEGATIVE = re.compile(r"\b(?:not\s+live|non[- ]live|fake\s+live|studio\s+version|studio\s+recording|wersja\s+studyjna)\b", re.I)


def classify(path, tags=None):
    """Return a heuristic category and the source of the evidence, not a probability."""
    tags = tags if isinstance(tags, dict) else {}
    fields = [("title", tags.get("TIT2")), ("album", tags.get("TALB")),
              ("comment", tags.get("COMM")), ("filename", Path(path).stem)]
    strong = []
    weak = []
    negative = False
    for field, raw in fields:
        value = unicodedata.normalize("NFC", str(raw or "")).replace("_", " ")
        if not value:
            continue
        negative |= bool(_NEGATIVE.search(value))
        if _STRONG.search(value) or (field in ("title", "album") and value.strip().casefold() == "live"):
            strong.append(field)
        elif _WEAK.search(value):
            weak.append(field)
    if strong:
        return (REVIEW if negative else LIVE, tuple(strong))
    if weak:
        return REVIEW, tuple(weak)
    return OTHER, ()


def excluded_directory(candidate, destination=None):
    candidate = Path(candidate)
    if candidate.name.casefold() in {"duplikaty", "duplicate", "duplicates", "koncertowe", "concerts"}:
        return True
    if destination:
        try:
            return candidate.resolve() == Path(destination).resolve()
        except OSError:
            pass
    return False


def safe_move(source, directory):
    """Move without overwriting existing names, including on another volume.

    The fallback reserves the destination exclusively and copies data before
    unlinking the source. When copying fails, the original is untouched.
    """
    source, directory = Path(source), Path(directory)
    if source.is_symlink() or not source.is_file():
        raise ValueError("Source must be a regular file")
    if source.resolve().parent == directory.resolve():
        raise ValueError("Source already in destination folder")
    directory.mkdir(parents=True, exist_ok=True)
    for index in range(100000):
        dest = directory / (source.name if index == 0 else f"{source.stem}_{index}{source.suffix}")
        if os.name == "nt":
            try:
                # On Windows rename never replaces an existing destination.
                source.rename(dest)
                return dest
            except FileExistsError:
                continue
            except OSError as exc:
                if exc.errno != errno.EXDEV and getattr(exc, "winerror", None) != 17:
                    raise
        else:
            try:
                os.link(source, dest)
            except FileExistsError:
                continue
            except OSError as exc:
                if exc.errno not in (errno.EXDEV, errno.EPERM, errno.EOPNOTSUPP, errno.EACCES):
                    raise
            else:
                try:
                    source.unlink()
                except OSError:
                    dest.unlink()
                    raise
                return dest
        # Cross-device move: reserve name, copy and close before removing source.
        try:
            output = dest.open("xb")
        except FileExistsError:
            continue
        try:
            with output, source.open("rb") as input_file:
                shutil.copyfileobj(input_file, output, length=1024 * 1024)
                output.flush()
                os.fsync(output.fileno())
            shutil.copystat(source, dest)
            source.unlink()
        except BaseException:
            # Never remove the destination after the source has been removed.
            if source.exists():
                dest.unlink(missing_ok=True)
            raise
        return dest
    raise FileExistsError("No unused destination name")


def normalized(value):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", str(value or "")).casefold()))


def assess_lookup(tags, matches):
    """Compare local ID3 title/artist with high-confidence AcoustID recordings.

    Multiple credible identities are ambiguous. A missing live marker does not
    establish that a recording is a studio version.
    """
    matches = sorted(matches, key=lambda match: match[0], reverse=True)
    if not matches or matches[0][0] < .85:
        return {"status": "unknown", "live": OTHER, "title": "", "artist": "", "score": 0}
    best_score, best = matches[0]
    def artist(recording):
        return " & ".join(str(a.get("name", "")) for a in recording.get("artists", []))
    title = best.get("title", "")
    performer = artist(best)
    identities = {(normalized(r.get("title")), normalized(artist(r)))
                  for score, r in matches if score >= max(.85, best_score - .03)}
    live, _ = classify(Path("track.mp3"), {"TIT2": title})
    if len(identities) != 1 or not title or not performer:
        status = "ambiguous"
        live = REVIEW if any(classify(Path("track.mp3"), {"TIT2": r.get("title")})[0] != OTHER
                             for score, r in matches if score >= max(.85, best_score - .03)) else OTHER
    elif not tags.get("TIT2") or not tags.get("TPE1"):
        status = "missing"
    elif (normalized(tags["TIT2"]), normalized(tags["TPE1"])) in identities:
        status = "match"
    else:
        status = "different"
    return {"status": status, "live": live, "title": title, "artist": performer,
            "score": best_score}


def item_category(item):
    state, evidence = classify(item["path"], item.get("tags"))
    online = item.get("verification") or {}
    if online.get("live") == LIVE:
        # Audio points to a live recording. Conflicting or absent local tags
        # are reviewed rather than silently treated as a confirmed live track.
        if online.get("status") == "match" and state != REVIEW:
            return LIVE, evidence + ("audio",)
        return REVIEW, evidence + ("audio",)
    if online.get("live") == REVIEW or (state != OTHER and online.get("status") in {"different", "ambiguous"}):
        return REVIEW, evidence + ("audio",)
    return state, evidence
