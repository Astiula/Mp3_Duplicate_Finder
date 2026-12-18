"""Plan and execute non-overwriting organization by the ID3 lead artist."""
from collections import defaultdict
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import unicodedata

from concerts import excluded_directory, safe_move


def artist_key(value):
    return " ".join(unicodedata.normalize("NFC", str(value or "")).split()).casefold()


def folder_name(artist):
    value = unicodedata.normalize("NFC", str(artist or "")).replace("\x00", " & ")
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", value)
    value = " ".join(value.split()).strip(" .")
    # Keep path lengths manageable, without silently merging truncated names.
    value = value[:120].rstrip(" .")
    if not value:
        return ""
    if re.match(r"^(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)", value, re.I):
        value = "_" + value
    return value


def linked(path):
    return path.is_symlink() or bool(getattr(path, "is_junction", lambda: False)())


def signature(path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns, stat.st_dev, stat.st_ino


@dataclass(frozen=True)
class CleanTask:
    source: Path
    directory: Path
    artist: str
    stamp: tuple
    tags: dict


@dataclass
class CleanPlan:
    root: Path
    excluded: Path | None
    tasks: list = field(default_factory=list)
    already: int = 0
    missing: int = 0
    ambiguous: int = 0
    errors: list = field(default_factory=list)
    cancelled: bool = False
    total: int = 0


def plan_clean(root, read_tags, destination=None, cancelled=lambda: False, progress=lambda a,b: None):
    root = Path(root).resolve(strict=True)
    excluded = Path(destination).resolve() if destination else None
    if not root.is_dir() or excluded_directory(root, excluded):
        raise ValueError("Selected folder is not a music library or is a reserved directory.")
    plan = CleanPlan(root, excluded)
    folders = defaultdict(list)
    files = []
    # Respect junctions/symlinks, so nothing outside the chosen library moves.
    for current, dirs, names in os.walk(root, followlinks=False, onerror=lambda e: plan.errors.append(str(e))):
        if cancelled():
            plan.cancelled = True
            return plan
        base = Path(current)
        dirs[:] = sorted(n for n in dirs if not linked(base / n) and not excluded_directory(base / n, excluded))
        for n in dirs:
            folders[artist_key(n)].append(base / n)
        files.extend(base / n for n in names if n.lower().endswith(".mp3") and not linked(base / n))
    files.sort(key=lambda p: str(p).casefold())
    plan.total = len(files)
    progress(0, plan.total)
    candidates, identities = [], defaultdict(set)
    for i, path in enumerate(files, 1):
        if cancelled():
            plan.cancelled = True
            return plan
        try:
            stamp = signature(path)
            tags = read_tags(path) or {}
            artist = str(tags.get("TPE1") or "").strip()
            name = folder_name(artist)
            if signature(path) != stamp:
                raise ValueError("File changed during planning")
            if not artist or not name:
                plan.missing += 1
            else:
                key = artist_key(name)
                identities[key].add(artist_key(artist))
                candidates.append((path, artist, name, key, stamp, tags))
        except (OSError, ValueError, TypeError) as exc:
            plan.errors.append(f"{path}: {exc}")
        progress(i, plan.total)
    for path, artist, name, key, stamp, tags in candidates:
        if cancelled():
            plan.cancelled = True
            plan.tasks.clear()
            return plan
        # A file already within an artist's directory (including albums) stays.
        if any(artist_key(parent.name) == key for parent in path.parents if parent != root and root in parent.parents):
            plan.already += 1
            continue
        if len(identities[key]) != 1:
            plan.ambiguous += 1
            continue
        matches = folders[key]
        direct = [f for f in matches if f.parent == root]
        if len(direct) == 1:
            target = direct[0]
        elif not direct and len(matches) == 1:
            target = matches[0]
        elif matches:
            plan.ambiguous += 1
            continue
        else:
            target = root / name
        if excluded_directory(target, excluded) or linked(target) or (target.exists() and not target.is_dir()):
            plan.ambiguous += 1
            continue
        # Different spellings with the same normalized name must share one
        # proposed directory even on case-sensitive test filesystems.
        plan.tasks.append(CleanTask(path, target, artist, stamp, tags))
        if not matches:
            folders[key].append(target)
    return plan


def _check_path(path, root, excluded):
    # Revalidate the directory chain immediately before moving. A folder may
    # have been replaced with a junction since the confirmation dialog.
    path = Path(path)
    if path == root or root not in path.parents:
        raise ValueError("Path outside library")
    for parent in (path, *path.parents):
        if parent == root:
            break
        if linked(parent) or excluded_directory(parent, excluded):
            raise ValueError("Reserved or linked directory")
    if path.resolve() != path:
        raise ValueError("Path changed after planning")


def execute_clean(plan, cancelled=lambda: False, progress=lambda a,b,c: None):
    moved, errors = [], []
    if plan.cancelled:
        return moved, errors, True
    for i, task in enumerate(plan.tasks, 1):
        if cancelled():
            return moved, errors, True
        try:
            _check_path(task.source, plan.root, plan.excluded)
            _check_path(task.directory, plan.root, plan.excluded)
            if signature(task.source) != task.stamp:
                raise ValueError("File changed after planning")
            new_path = safe_move(task.source, task.directory)
            moved.append((task, new_path))
        except Exception as exc:
            errors.append(f"{task.source}: {exc}")
        progress(i, len(plan.tasks), len(moved))
    return moved, errors, False
