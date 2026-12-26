import os
import sys
import json
import hashlib
import subprocess
import threading
import queue
import shutil
import csv
import tempfile
import ctypes
import time
import math
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path
from concerts import LIVE, REVIEW, OTHER, item_category, classify, excluded_directory, safe_move, assess_lookup
from artist_clean import plan_clean, execute_clean
from tag_matching import compare_tags, tag_identity

try:
    import winsound
except ImportError:
    winsound = None
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

APP_TITLE = "MP3 Duplicate Finder"
APP_WM_CLASS = "Mp3-duplicate-finder"
UI_FONT = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"

def windows_language():
    """Read the desktop locale (Windows or POSIX)."""
    try:
        name = ctypes.create_unicode_buffer(85)
        if ctypes.windll.kernel32.GetUserDefaultLocaleName(name, len(name)):
            return name.value.replace("-", "_").split("_", 1)[0].lower()
    except Exception:
        pass
    try:
        import locale
        return (locale.getlocale()[0] or "en").split("_", 1)[0].lower()
    except Exception:
        return "en"


LANGUAGE = "pl" if windows_language() == "pl" else "en"
TRANSLATIONS = {
    "Narzędzia główne": "Home", "Analiza biblioteki": "Library analysis",
    "Biblioteka muzyczna": "Music library", "Folder do przeskanowania": "Folder to scan",
    "Skanowanie": "Scan", "Skanuj": "Scan", "Stop": "Stop", "Raport": "Report",
    "Odsłuch i pliki": "Preview & files", "Odsłuch 15 s": "Preview 15 sec",
    "Otwórz folder": "Open folder", "Zarządzanie": "Manage",
    "Przenieś do Duplikaty": "Move to Duplicates", "Wyniki analizy": "Analysis results",
    "Wyszukiwanie identycznych i podobnych nagrań na podstawie odcisku audio": "Find identical and similar audio tracks using audio fingerprints",
    "O programie": "About", "Tryb ciemny": "Dark mode", "Tryb jasny": "Light mode",
    "FOLDER Z MUZYKĄ": "MUSIC FOLDER", "Wybierz folder…": "Choose folder…",
    "USTAWIENIA ANALIZY": "SCAN SETTINGS", "Próg podobieństwa:": "Similarity threshold:",
    "▶  Rozpocznij skanowanie": "▶  Start scan", "■  Zatrzymaj": "■  Stop",
    "Eksportuj CSV": "Export CSV", "WYNIKI ANALIZY": "SCAN RESULTS",
    "RODZAJ DOPASOWANIA": "MATCH TYPE", "ZGODNOŚĆ": "SIMILARITY",
    "JAKOŚĆ MP3": "MP3 QUALITY", "ROZMIAR": "SIZE", "LOKALIZACJA PLIKU": "FILE LOCATION",
    "Otwórz lokalizację": "Open file location", "▶  Odsłuchaj 15 s": "▶  Play 15 sec",
    "■  Stop audio": "■  Stop audio",
    "Przenieś zaznaczone do „Duplikaty”": "Move selected to “Duplicates”",
    "Zaznacz sugerowane duplikaty": "Select suggested duplicates",
    "Zapisz raport CSV": "Save CSV report",
    "Najpierw wybierz prawidłowy folder.": "Please choose a valid folder first.",
    "Brak zeskanowanych plików MP3 do eksportu.": "There are no scanned MP3 files to export.",
    "Wybierz folder z plikami MP3": "Select a folder containing MP3 files",
    "Nazwa": "File name", "Lokalizacja": "Location", "Tagi MP3": "MP3 tags",
    "Duplikat": "Duplicate", "Tytuł": "Title", "Wykonawca": "Artist",
    "Numer utworu": "Track number", "Rok": "Year", "Gatunek": "Genre",
    "TAK — identyczny": "YES — identical", "TAK — podobny": "YES — similar", "Nie": "No",
    "Bitrate (kb/s)": "Bitrate (kb/s)",
    "Skanowanie zatrzymane przez użytkownika.": "Scan stopped by user.",
    "Nie można odczytać dźwięku": "Unable to decode audio",
    "Uzupełnij tagi MP3 z internetu": "Complete MP3 tags from internet",
    "Pobieranie danych muzycznych…": "Retrieving music metadata…",
    "Błąd fpcalc": "fpcalc error",
    "fpcalc nie zwrócił odcisku audio.": "fpcalc did not return an audio fingerprint.",
    "tytuł": "title", "Wyszukiwanie plików MP3…": "Searching for MP3 files…",
    "Skanowanie plików": "Scanning files", "Identyczna zawartość audio": "Identical audio content",
    "ORYGINAŁ — grupa duplikatów": "ORIGINAL — duplicate group",
    "DUPLIKAT — identyczna zawartość audio": "DUPLICATE — identical audio content",
    "DUPLIKAT — podobny utwór": "DUPLICATE — similar track",
    "Porównywanie odcisków audio…": "Comparing audio fingerprints…",
    "Błąd analizy": "Scan error",
    "Analiza w toku…": "Analysis in progress…", "Wystąpił błąd podczas analizy.": "An error occurred during the scan.",
    "Skanowanie zatrzymane. Wyświetlono dotychczasowe wyniki.": "Scan stopped. Results collected so far are displayed.",
    "ODCISK ZAPISANY — analiza przerwana": "FINGERPRINT SAVED — analysis interrupted",
    "Ustaw klucz AcoustID": "Set AcoustID key",
    "AcoustID odrzucił klucz aplikacji (kod 4). Ustaw prawidłowy klucz aplikacji w O programie → Ustaw klucz AcoustID. Operacja została przerwana.": "AcoustID rejected the application key (code 4). Enter a valid application key in About → Set AcoustID key. The operation has been stopped.",
    "AcoustID ograniczył liczbę zapytań (HTTP 429). Spróbuj ponownie później.": "AcoustID rate limit reached (HTTP 429). Try again later.",
    "Klucz AcoustID zaakceptowany.": "AcoustID key accepted.",
    "Klucz AcoustID zapisano lokalnie.": "AcoustID key saved locally.",
    "Zakończono. Sprawdź wyniki przed przenoszeniem.": "Finished. Review the results before moving files.",
    "Zakończono. Nie znaleziono dopasowań.": "Finished. No matches found.",
    "Odsłuch próbek jest dostępny w wersji Windows.": "Audio preview is available in the Windows version.",
    "Zaznacz plik MP3 na liście wyników.": "Select an MP3 file in the results list.",
    "Wybrany plik już nie istnieje.": "The selected file no longer exists.",
    "Odsłuch zakończony.": "Preview finished.", "Odsłuch zatrzymany.": "Preview stopped.",
    "Nie udało się przygotować próbki audio.": "Could not prepare the audio preview.",
    "Zaznacz plik na liście wyników.": "Select a file in the results list.",
    "Zaznacz pliki na liście.": "Select files in the list.",
    "Wszystkie": "All", "Duplikaty": "Duplicates", "Koncertowe": "Live",
    "Do weryfikacji": "Review", "Znajdź koncertowe": "Find live tracks",
    "Sprawdź LIVE z audio": "Verify live from audio", "Zaznacz koncertowe": "Select live tracks",
    "Przenieś koncertowe": "Move live tracks", "Folder koncertów": "Live tracks folder",
    "Wybierz": "Browse", "Pomoc": "Help", "Import CSV": "Import CSV",
    "Zmień nazwę z tagu": "Rename from tag", "Zaznacz kopie": "Select copies",
    "Przenieś do Duplikaty": "Move to Duplicates", "WERSJA / ŹRÓDŁO": "VERSION / SOURCE",
    "TAG ↔ AUDIO": "TAG ↔ AUDIO", "TAG MP3": "MP3 TAG",
    "Koncertowe (opis)": "Live (metadata)", "Możliwe live": "Possible live",
    "Brak oznaczenia": "Unmarked", "Tytuł i wykonawca zgodne": "Title and artist match",
    "Różnica — sprawdź": "Different — review", "Brak pełnego tagu": "Incomplete tag",
    "Niejednoznaczne": "Ambiguous", "Brak dopasowania": "No match",
    "Błąd weryfikacji": "Verification error", "Nie analizowano audio": "Audio not analyzed",
    "BRAK DUPLIKATÓW": "NO DUPLICATES", "ANALIZA W TOKU…": "ANALYSIS IN PROGRESS…",
    "Tytuł": "Title", "Album": "Album", "Komentarz": "Comment", "Nazwa pliku": "File name",
    "Odcisk audio": "Audio fingerprint",
    "Grupuj": "Group",
    "Grupuj — przygotowywanie listy plików…": "Group — preparing file list…",
    "Grupuj — odczyt tagów: {n}/{total}": "Group — reading tags: {n}/{total}",
    "Grupuj — przenoszenie: {n}/{total} · przeniesiono {count}": "Group — moving: {n}/{total} · moved {count}",
    "Zatrzymywanie porządkowania…": "Stopping cleanup…",
    "Błąd porządkowania.": "Cleanup error.",
    "Anulowano porządkowanie. Nie przeniesiono plików.": "Cleanup cancelled. No files moved.",
    "Pliki do przeniesienia: {moves}\nFoldery: {folders} (nowe: {new})\n"
    "Już uporządkowane: {already}\nBrak wykonawcy: {missing}\n"
    "Niejednoznaczny folder: {ambiguous}\nBłędy odczytu: {errors}":
    "Files to move: {moves}\nFolders: {folders} (new: {new})\n"
    "Already organized: {already}\nMissing artist: {missing}\n"
    "Ambiguous destination: {ambiguous}\nRead errors: {errors}",
    "Brak plików do przeniesienia.": "No files to move.",
    "Przenieść pliki według wykonawcy z tagu MP3? Istniejące pliki nie zostaną nadpisane.":
    "Move files by the artist in their MP3 tag? Existing files will not be overwritten.",
    "Przeniesiono: {moved}/{total} · błędy: {errors}.": "Moved: {moved}/{total} · errors: {errors}.",
    "Porządkowanie zatrzymane.": "Cleanup stopped.",
    "Raport przeniesień:": "Move report:",
    "Nie udało się zapisać raportu.": "Could not save report.",
    "PORÓWNANIE TAGÓW": "TAG COMPARISON",
    "Tagi zgodne": "Tags match",
    "Tagi różne — sprawdź": "Different tags — review",
    "Brak pełnych tagów": "Incomplete tags",
    "Wersja LIVE — sprawdź": "LIVE version — review",
    "Pośrednia zgodność audio — sprawdź": "Indirect audio match — review",
    "Tagi nieporównane": "Tags not compared",
    "DO WERYFIKACJI — podobny odcisk audio": "REVIEW — similar audio fingerprint",
    "Porównywanie tagów MP3…": "Comparing MP3 tags…",
    "Porównywanie tagów MP3: {current}/{total}": "Comparing MP3 tags: {current}/{total}",
}


def tr(value):
    return TRANSLATIONS.get(value, value) if LANGUAGE == "en" else value

APP_VERSION = "1.5.12"
# Publiczny klucz klienta aplikacji, zaakceptowany przez rzeczywisty serwer.
EMBEDDED_ACOUSTID_KEY = "uHnyVP2ok3"
REVOKED_ACOUSTID_KEY_SHA256 = "b33db839ce1227ba4fd94637581ff7e01363c62de9d04de6961dad7c7ac01523"
ACOUSTID_API_KEY = os.environ.get("ACOUSTID_API_KEY", "").strip() or EMBEDDED_ACOUSTID_KEY
UI_DESIGN = "glassy_modern"
AUTHOR = "Konrad Astachow (Kondar)"
COPYRIGHT = "© 2026 Konrad Astachow (Kondar). Wszelkie prawa zastrzeżone."
LICENSE_TEXT = """LICENCJA APLIKACJI
Kod aplikacji Mp3 Duplicate Finder: © 2026 Konrad Astachow (Kondar).
Kontakt: kondar@int.pl
Wszelkie prawa zastrzeżone. Brak zgody na sublicencjonowanie,
modyfikowanie i redystrybucję kodu aplikacji poza uprawnieniami
wynikającymi z bezwzględnie obowiązujących przepisów.

KOMPONENTY ZEWNĘTRZNE
• FFmpeg — GPL-3.0-or-later (konkretna kompilacja Windows essentials
  od Gyan Doshi; warunki i źródła: https://www.gyan.dev/ffmpeg/builds/)
• Chromaprint / fpcalc — LGPL-2.1
  https://github.com/acoustid/chromaprint

FFmpeg i Chromaprint są odrębnymi projektami. Ich licencje dotyczą
odpowiednich komponentów, a nie praw autorskich do kodu tej aplikacji.
Szczegóły dystrybucji komponentów znajdują się w pliku
THIRD_PARTY_NOTICES.txt dołączonym do paczki programu.
"""


if sys.platform.startswith("linux"):
    LICENSE_TEXT = LICENSE_TEXT.replace(
        "FFmpeg — GPL-3.0-or-later (konkretna kompilacja Windows essentials\n  od Gyan Doshi; warunki i źródła: https://www.gyan.dev/ffmpeg/builds/)",
        "FFmpeg / ffplay oraz Chromaprint pobierane z repozytorium dystrybucji.\n  Licencje i źródła: https://ffmpeg.org/ oraz https://acoustid.org/chromaprint")


def settings_path():
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home())) / "Mp3DuplicateFinder"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "Mp3DuplicateFinder"
    return base / "settings.json"


def read_settings():
    try:
        values = json.loads(settings_path().read_text(encoding="utf-8"))
        return values if isinstance(values, dict) else {}
    except (OSError, ValueError):
        return {}


def write_settings(values):
    """Atomic replacement, with permission restricted to the current user."""
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temp = tempfile.mkstemp(prefix=".settings-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(values, f, ensure_ascii=False)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def configured_acoustid_key():
    """Migrate only the verified rejected r3 default; retain custom keys."""
    values = read_settings()
    stored = str(values.get("acoustid_api_key") or "").strip()
    if stored and hashlib.sha256(stored.encode("utf-8")).hexdigest() != REVOKED_ACOUSTID_KEY_SHA256:
        return stored
    active = ACOUSTID_API_KEY
    if hashlib.sha256(active.encode("utf-8")).hexdigest() == REVOKED_ACOUSTID_KEY_SHA256:
        active = EMBEDDED_ACOUSTID_KEY
    if stored:
        values["acoustid_api_key"] = active
        try:
            write_settings(values)
        except OSError:
            pass  # Effective key still changes; no other settings are altered.
    return active


def save_acoustid_key(key):
    key = key.strip()
    if not key:
        raise ValueError("Empty AcoustID key")
    values = read_settings()
    values["acoustid_api_key"] = key
    write_settings(values)
    return key


def inventory_key(item):
    return os.path.normcase(os.path.abspath(os.fspath(item["path"])))


def interrupted_inventory(previous, streamed, final, folder=None, destination=None):
    """Keep actual scanned records and still-valid previous records for this folder.
    Partial duplicate groups must never become suggested copies.
    """
    collected = {inventory_key(item): dict(item) for item in streamed}
    collected.update((inventory_key(item), dict(item)) for item in final)
    if folder is not None:
        folder = Path(folder).absolute()
        for item in previous:
            key = inventory_key(item)
            if key in collected:
                continue
            path = Path(item["path"]).absolute()
            try:
                relative = path.relative_to(folder)
                if any(excluded_directory(folder.joinpath(*relative.parts[:i]), destination)
                       for i in range(1, len(relative.parts))):
                    continue
                stat = path.stat()
                if (stat.st_size, stat.st_mtime_ns) == (item.get("size"), item.get("mtime_ns")):
                    collected[key] = dict(item)
            except (OSError, ValueError):
                continue
    for item in collected.values():
        item.pop("duplicate_tag_status", None)
    return list(collected.values())


def logs_dir():
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Mp3DuplicateFinder"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "Mp3DuplicateFinder"


def external_env():
    """System programs must not inherit PyInstaller's bundled library path."""
    env = os.environ.copy()
    if sys.platform.startswith("linux") and getattr(sys, "frozen", False):
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if original is None:
            env.pop("LD_LIBRARY_PATH", None)
        else:
            env["LD_LIBRARY_PATH"] = original
    return env


def bundled_tool(name):
    if sys.platform != "win32" and name.endswith(".exe"):
        name = name[:-4]
    candidates = []
    if getattr(sys, "_MEIPASS", None):
        candidates.append(Path(sys._MEIPASS) / name)
    candidates.append(Path(sys.executable).resolve().parent / name)
    candidates.append(Path(__file__).resolve().parent / name)
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name) or (shutil.which(name + ".exe") if sys.platform == "win32" else None)


def run_cancellable(cmd, cancel_event, text=False):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=text, encoding="utf-8" if text else None,
                         errors="replace" if text else None,
                         env=external_env(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    while True:
        if cancel_event.is_set():
            p.terminate()
            try:
                p.wait(timeout=0.25)
            except subprocess.TimeoutExpired:
                p.kill()
            raise InterruptedError("Skanowanie zatrzymane przez użytkownika.")
        try:
            return p.communicate(timeout=0.25)
        except subprocess.TimeoutExpired:
            continue


def decode_audio(path, ffmpeg, cancel_event):
    cmd = [ffmpeg, "-v", "error", "-i", str(path), "-map", "0:a:0",
           "-ac", "1", "-ar", "11025", "-f", "s16le", "pipe:1"]
    stdout, stderr = run_cancellable(cmd, cancel_event)
    if not stdout:
        error = stderr.decode("utf-8", "ignore")[-400:]
        raise RuntimeError(error or "Nie można odczytać dźwięku")
    return stdout


def chromaprint_signature(path, fpcalc, cancel_event):
    cmd = [fpcalc, "-raw", "-length", "0", str(path)]
    stdout, stderr = run_cancellable(cmd, cancel_event, text=True)
    if stderr and not stdout:
        raise RuntimeError((stderr or "Błąd fpcalc")[-400:])
    duration, fingerprint = 0.0, None
    for line in stdout.splitlines():
        if line.startswith("DURATION="):
            try:
                duration = float(line.split("=", 1)[1])
            except ValueError:
                pass
        elif line.startswith("FINGERPRINT="):
            fingerprint = [int(v) for v in line.split("=", 1)[1].strip().split(",") if v.strip()]
    if not fingerprint:
        raise RuntimeError("fpcalc nie zwrócił odcisku audio.")
    return duration, fingerprint


def read_id3_tags(path):
    try:
        from mutagen.mp3 import MP3
        tags = MP3(path).tags or {}
        result = {}
        for key in ("TIT2", "TPE1", "TALB", "TRCK", "TDRC", "TCON"):
            value = tags.get(key)
            if value:
                result[key] = str(value).strip()
        comments = tags.getall("COMM")
        if comments:
            result["COMM"] = " | ".join(" ".join(map(str, c.text)) for c in comments)
        return result
    except Exception:
        return {}


def encoded_chromaprint(path, fpcalc):
    """AcoustID expects the encoded fingerprint string, not fpcalc's -raw integer list."""
    result = subprocess.run([fpcalc, "-length", "0", str(path)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        encoding="utf-8", errors="replace", timeout=120,
        env=external_env(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise RuntimeError((result.stderr or "Nie udało się wygenerować odcisku Chromaprint.")[-300:])
    for line in result.stdout.splitlines():
        if line.startswith("FINGERPRINT="):
            value = line.split("=", 1)[1].strip()
            if value:
                return value
    raise RuntimeError("fpcalc nie zwrócił zakodowanego odcisku audio.")


class AcoustIDInvalidKey(RuntimeError):
    def __init__(self):
        super().__init__(tr("AcoustID odrzucił klucz aplikacji (kod 4). Ustaw prawidłowy klucz aplikacji w O programie → Ustaw klucz AcoustID. Operacja została przerwana."))


class AcoustIDRateLimit(RuntimeError):
    def __init__(self):
        super().__init__(tr("AcoustID ograniczył liczbę zapytań (HTTP 429). Spróbuj ponownie później."))


_acoustid_lock = threading.Lock()
_acoustid_last_request = 0.0


def _acoustid_error(payload, http_status=None):
    """Distinguish a global authentication failure from a bad track."""
    error = payload.get("error", {}) if isinstance(payload, dict) else {}
    if isinstance(error, dict):
        if str(error.get("code")) == "4" or str(error.get("message", "")).strip().casefold() == "invalid api key":
            raise AcoustIDInvalidKey()
    if http_status == 401:
        raise AcoustIDInvalidKey()
    if http_status == 429:
        raise AcoustIDRateLimit()


def check_acoustid_key(key):
    # Fingerprint of a generated 20-second test tone, not a user's MP3.
    # An empty match list is fine: the service accepted the client key.
    acoustid_lookup(key, 20, "AQAAjEmUaEkSZSoAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
    return True


def acoustid_lookup(api_key, duration, fingerprint, all_matches=False):
    global _acoustid_last_request
    if not api_key or not api_key.strip():
        raise AcoustIDInvalidKey()
    # AcoustID permits about three requests per second per user.
    with _acoustid_lock:
        delay = 0.35 - (time.monotonic() - _acoustid_last_request)
        if delay > 0:
            time.sleep(delay)
        _acoustid_last_request = time.monotonic()
    # Fingerprints can be very long. POST avoids URL-length limits and is the
    # documented form-friendly way to submit the lookup parameters.
    form_data = urllib.parse.urlencode({
        "client": api_key,
        "duration": int(round(duration)),
        "fingerprint": fingerprint,
        "meta": "recordings"
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://api.acoustid.org/v2/lookup",
        data=form_data,
        headers={
            "User-Agent": f"{APP_TITLE}/{APP_VERSION} (kondar@int.pl)",
            "Content-Type": "application/x-www-form-urlencoded"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read(1000).decode("utf-8", "replace").strip()
        try:
            error_payload = json.loads(body)
        except ValueError:
            error_payload = {}
        _acoustid_error(error_payload, exc.code)
        raise RuntimeError(
            f"AcoustID HTTP {exc.code}: {body or exc.reason}"
        ) from exc
    if payload.get("status") != "ok":
        _acoustid_error(payload)
        raise RuntimeError("AcoustID: " + str(payload.get("error", "błąd usługi")))
    matches = [(float(result.get("score", 0)), recording)
               for result in payload.get("results", [])
               for recording in result.get("recordings", [])]
    if all_matches:
        return matches
    return max(matches, key=lambda x: x[0]) if matches else (0.0, None)


_musicbrainz_lock = threading.Lock()
_musicbrainz_last_request = 0.0


def musicbrainz_recording(mbid):
    global _musicbrainz_last_request
    url = f"https://musicbrainz.org/ws/2/recording/{urllib.parse.quote(mbid)}?inc=artists+releases+genres&fmt=json"
    headers = {"User-Agent": f"{APP_TITLE}/{APP_VERSION} (kondar@int.pl)"}

    # MusicBrainz asks clients to stay at or below one request per second.
    # Serialize requests and retry temporary 503/429 responses.
    for attempt in range(4):
        with _musicbrainz_lock:
            wait = 1.1 - (time.monotonic() - _musicbrainz_last_request)
            if wait > 0:
                time.sleep(wait)
            _musicbrainz_last_request = time.monotonic()
            request = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    return json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                if exc.code not in (429, 503) or attempt == 3:
                    body = exc.read(1000).decode("utf-8", "replace").strip()
                    raise RuntimeError(
                        f"MusicBrainz HTTP {exc.code}: {body or exc.reason}"
                    ) from exc
                retry_after = exc.headers.get("Retry-After", "")
                try:
                    delay = max(float(retry_after), 1.1)
                except (TypeError, ValueError):
                    delay = 2 ** (attempt + 1)
        time.sleep(min(delay, 30))
    raise RuntimeError("MusicBrainz: przekroczono limit ponowień.")


def fetch_cover_art(release_id):
    if not release_id:
        return None, None
    request = urllib.request.Request(
        f"https://coverartarchive.org/release/{urllib.parse.quote(release_id)}/front",
        headers={"User-Agent": f"{APP_TITLE}/{APP_VERSION} (kondar@int.pl)"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            mime = response.headers.get("Content-Type", "image/jpeg").split(";", 1)[0]
            data = response.read(8 * 1024 * 1024 + 1)
        if len(data) > 8 * 1024 * 1024 or not mime.startswith("image/"):
            return None, None
        return data, mime
    except Exception:
        return None, None


def metadata_from_recording(recording):
    def artist_text(credit):
        return "".join(part.get("name", part.get("artist", {}).get("name", ""))
                       for part in credit if isinstance(part, dict))
    releases = recording.get("releases", [])
    release = releases[0] if releases else {}
    track = ""
    for medium in release.get("media", []):
        for item in medium.get("tracks", []):
            if item.get("recording", {}).get("id") == recording.get("id"):
                track = item.get("number", "")
                break
        if track:
            break
    genres = recording.get("genres", [])
    return {"title": recording.get("title", ""),
            "artist": artist_text(recording.get("artist-credit", [])),
            "album": release.get("title", ""), "track": track,
            "date": (release.get("date", "") or "")[:4],
            "genre": genres[0].get("name", "") if genres else "",
            "release_id": release.get("id", "")}


def fill_missing_id3_tags(path, metadata, cover_data=None, cover_mime=None):
    from mutagen.mp3 import MP3
    from mutagen.id3 import ID3, TIT2, TPE1, TALB, TRCK, TDRC, TCON, APIC
    audio = MP3(path)
    if audio.tags is None:
        audio.add_tags()
    tags = audio.tags
    frame_map = {
        "TIT2": ("title", TIT2), "TPE1": ("artist", TPE1),
        "TALB": ("album", TALB), "TRCK": ("track", TRCK),
        "TDRC": ("date", TDRC), "TCON": ("genre", TCON)}
    changed = []
    for key, (field, frame_type) in frame_map.items():
        value = metadata.get(field)
        if value and not tags.getall(key):
            tags.add(frame_type(encoding=3, text=value))
            changed.append(key)
    if cover_data and not tags.getall("APIC"):
        tags.add(APIC(encoding=3, mime=cover_mime or "image/jpeg",
                      type=3, desc="Cover", data=cover_data))
        changed.append("APIC")
    if changed:
        audio.save()
    return changed



def rename_mp3_to_title(path, title):
    """Rename an MP3 to its ID3 title without overwriting an existing file."""
    path = Path(path)
    title = str(title or "").strip()
    if not title:
        return path
    # Remove characters forbidden by Windows and collapse whitespace.
    safe = "".join(ch for ch in title if ch not in '<>:"/\\|?*' and ord(ch) >= 32)
    safe = " ".join(safe.split()).strip(" .")[:180].rstrip(" .")
    if not safe or safe in {".", ".."}:
        return path
    if safe.casefold() == path.stem.casefold():
        return path
    candidate = path.with_name(safe + path.suffix)
    if candidate.exists() and candidate.resolve() != path.resolve():
        artist = str((read_id3_tags(path).get("TPE1") or "")).strip()
        artist_safe = "".join(ch for ch in artist if ch not in '<>:"/\\|?*' and ord(ch) >= 32).strip(" .")[:60]
        if artist_safe:
            candidate = path.with_name(f"{safe} - {artist_safe}{path.suffix}")
        base = candidate.stem
        number = 2
        while candidate.exists() and candidate.resolve() != path.resolve():
            candidate = path.with_name(f"{base} ({number}){path.suffix}")
            number += 1
    if candidate.resolve() == path.resolve():
        return path
    path.rename(candidate)
    return candidate


def tag_summary(item):
    tags = item.get("tags", {}) or {}
    labels = (("TIT2", "Tytuł"), ("TPE1", "Wykonawca"), ("TALB", "Album"),
              ("TRCK", "Utwór"), ("TDRC", "Rok"), ("TCON", "Gatunek"))
    return " | ".join("{}: {}".format(label, tags[key]) for key, label in labels if tags.get(key))


def read_mp3_quality(path):
    try:
        from mutagen.mp3 import MP3
        info = MP3(path).info
        return {"bitrate": int(getattr(info, "bitrate", 0) or 0),
                "sample_rate": int(getattr(info, "sample_rate", 0) or 0),
                "length": float(getattr(info, "length", 0) or 0)}
    except Exception:
        return {"bitrate": 0, "sample_rate": 0, "length": 0.0}


def quality_key(item):
    q = item.get("quality", {})
    return (q.get("bitrate", 0), q.get("sample_rate", 0), item.get("size", 0))


def quality_label(item):
    q = item.get("quality", {})
    bitrate, sample_rate = q.get("bitrate", 0), q.get("sample_rate", 0)
    if bitrate and sample_rate:
        return f"{bitrate // 1000} kb/s · {sample_rate / 1000:.1f} kHz"
    return f"{bitrate // 1000} kb/s" if bitrate else "brak danych"


def comparison_notes(a, b):
    notes = []
    if a.get("size") == b.get("size"):
        notes.append("ten sam rozmiar pliku")
    da, db = a.get("fp", (0, []))[0], b.get("fp", (0, []))[0]
    if da and db and abs(da - db) <= 2:
        notes.append("czas trwania ±2 s")
    tag_labels = (("TIT2", "tytuł"), ("TPE1", "wykonawca"), ("TALB", "album"),
                  ("TRCK", "numer utworu"), ("TDRC", "rok"), ("TCON", "gatunek"))
    for key, label in tag_labels:
        va, vb = a.get("tags", {}).get(key), b.get("tags", {}).get(key)
        if va and vb and va.casefold() == vb.casefold():
            notes.append("ten sam " + label)
    return ", ".join(notes)


def _load_native_similarity():
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    name = "mp3finder_core.dll" if sys.platform == "win32" else "libmp3finder_core.so"
    lib = base / name
    if not lib.is_file():
        return None
    library = ctypes.CDLL(str(lib))
    fn = library.finder_similarity
    ptr = ctypes.POINTER(ctypes.c_uint32)
    fn.argtypes = [ctypes.c_double, ptr, ctypes.c_int, ctypes.c_double, ptr, ctypes.c_int]
    fn.restype = ctypes.c_double
    return fn


_native_similarity = _load_native_similarity()


def fingerprint_similarity(a, b):
    if _native_similarity is None:
        return _python_fingerprint_similarity(a, b)
    da, fa = a
    db, fb = b
    if not fa or not fb:
        return 0.0
    aa = (ctypes.c_uint32 * len(fa))(*fa)
    bb = (ctypes.c_uint32 * len(fb))(*fb)
    return _native_similarity(da, aa, len(fa), db, bb, len(fb))


def _python_fingerprint_similarity(a, b):
    da, fa = a
    db, fb = b
    if not fa or not fb:
        return 0.0
    if da > 0 and db > 0 and min(da, db) / max(da, db) < 0.72:
        return 0.0
    shorter = min(len(fa), len(fb))
    max_shift = min(8, max(len(fa), len(fb)) - 1)
    best = 0.0
    for shift in range(-max_shift, max_shift + 1):
        start_a, start_b = max(0, shift), max(0, -shift)
        count = min(len(fa) - start_a, len(fb) - start_b)
        if count <= 0 or count < max(8, int(shorter * 0.70)):
            continue
        matching = sum(32 - (fa[start_a + k] ^ fb[start_b + k]).bit_count() for k in range(count))
        best = max(best, matching / (32.0 * count))
    return best



class GlassButton(ttk.Button):
    """Native ttk interaction with a custom, scalable glass bevel."""
    def __init__(self, master, **kw):
        original = kw.pop("style", "")
        self._tile = original == "Desktop.TButton"
        self._busy = False
        self._flash = None
        self._icon = ""
        self._glass_prefix = "Glass"
        if self._tile:
            label = kw.get("text", "")
            self._icon = label.split(" ", 1)[0]
            self._glass_prefix = {"▶": "GlassTileBlue", "♫": "GlassTileTeal",
                                  "✓": "GlassTileGold", "◎": "GlassTileViolet",
                                  "✎": "GlassTileViolet", "☑": "GlassTileTeal",
                                  "→": "GlassTileGold", "↑": "GlassTileBlue",
                                  "↓": "GlassTileBlue"}.get(self._icon, "GlassTile")
            kw["text"] = self._format(label)
            kw["width"] = 17
        kw["style"] = self._glass_prefix + ".TButton"
        super().__init__(master, **kw)

    def _format(self, label):
        if not self._tile:
            return label
        parts = label.split(" ", 1)
        if len(parts) == 2 and parts[0] in ("◎", "✎", "▶", "▣", "↑", "↓", "☑", "→", "■", "♫", "✓"):
            import textwrap
            return parts[0] + "\n" + "\n".join(textwrap.wrap(parts[1].strip(), 17))
        return label

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = dict(cnf, **kw)
            cnf = None
        if "text" in kw:
            label = kw["text"]
            busy = label.startswith("■") or label.startswith("Zatrzymywanie")
            was_busy = self._busy
            self._busy = busy
            if self._flash is not None:
                self.after_cancel(self._flash)
                self._flash = None
            kw["style"] = ("GlassTileBusy" if self._tile else "GlassBusy") + ".TButton" if busy else self._glass_prefix + ".TButton"
            kw["text"] = self._format(label)
            if was_busy and not busy:
                self._flash = self.after(900, self._reset_style)
        return super().configure(cnf, **kw)

    config = configure

    def _reset_style(self):
        self._flash = None
        if not self._busy:
            super().configure(style=self._glass_prefix + ".TButton")


def install_glass_styles(app, palette):
    """Native raised surfaces: solid color, no tiled gradients or striping."""
    style = app.style
    dark = app.theme_name == "dark"
    neutral = ("#293F55", "#39546C", "#1A2C40", "#6F91AE", "#F8FCFF") if dark else (
        "#E3EDF7", "#D1E2F2", "#B6CEE1", "#FFFFFF", "#163149")
    colors = {
        "normal": neutral,
        "blue": ("#245A87", "#326C99", "#194260", "#8BC3E8", "#FFFFFF"),
        "teal": ("#23675F", "#2B786D", "#174A44", "#9CE0D5", "#FFFFFF"),
        "gold": ("#805215", "#94631F", "#5C390A", "#E6BD78", "#FFFFFF"),
        "violet": ("#65478D", "#7556A0", "#473167", "#C8B2EB", "#FFFFFF"),
        "busy": ("#943A48", "#A74C59", "#692631", "#F1A2AB", "#FFFFFF"),
        "done": ("#26664D", "#307D5F", "#194C39", "#9BDCC1", "#FFFFFF"),
    }
    surfaces = (("Glass", "normal"), ("GlassBusy", "busy"), ("GlassDone", "done"),
                ("GlassTile", "normal"), ("GlassTileBusy", "busy"), ("GlassTileDone", "done"),
                ("GlassTileBlue", "blue"), ("GlassTileTeal", "teal"),
                ("GlassTileGold", "gold"), ("GlassTileViolet", "violet"))
    disabled_bg, disabled_fg = ("#3B4652", "#BDC7D2") if dark else ("#E5E8ED", "#697583")
    native_layout = style.layout("TButton")
    for prefix, color in surfaces:
        tile = prefix.startswith("GlassTile")
        base, hover, pressed, highlight, fg = colors[color]
        name = prefix + ".TButton"
        style.layout(name, native_layout)
        style.configure(name, background=base, foreground=fg, bordercolor=pressed,
                        lightcolor=highlight, darkcolor=pressed, relief="raised", borderwidth=2,
                        font=(UI_FONT, 10, "bold"), padding=(7, 7 if tile else 5),
                        anchor="center", justify="center")
        style.map(name,
                  background=[("disabled", disabled_bg), ("pressed", pressed), ("active", hover)],
                  foreground=[("disabled", disabled_fg), ("pressed", fg), ("active", fg)],
                  relief=[("pressed", "sunken"), ("!pressed", "raised")],
                  lightcolor=[("pressed", pressed), ("!pressed", highlight)],
                  darkcolor=[("pressed", highlight), ("!pressed", pressed)])


class App:
    # Column title, initial width, readable minimum, auto-fit maximum.
    # All columns are non-stretching, so resizing the window never crushes
    # paths or tags. The always-visible scrollbar handles overflow.
    COLUMN_SPECS = (
        ("kind", "RODZAJ DOPASOWANIA", 255, 170, 320),
        ("similarity", "ZGODNOŚĆ", 95, 78, 115),
        ("quality", "JAKOŚĆ MP3", 115, 100, 150),
        ("size", "ROZMIAR", 85, 72, 110),
        ("path", "LOKALIZACJA PLIKU", 390, 340, 640),
        ("tags", "TAG MP3", 400, 340, 680),
        ("tag_comparison", "PORÓWNANIE TAGÓW", 185, 155, 280),
        ("version", "WERSJA / ŹRÓDŁO", 170, 145, 300),
        ("verification", "TAG ↔ AUDIO", 180, 155, 320),
    )
    PALETTES = {
        "light": {"bg": "#F3F6FA", "surface": "#FFFFFF", "text": "#172033",
                  "muted": "#64748B", "accent": "#2563EB", "accent_hover": "#1D4ED8",
                  "border": "#DCE3EC", "tree": "#FFFFFF", "selected": "#DBEAFE",
                  "success": "#15803D"},
        "dark": {"bg": "#111827", "surface": "#1F2937", "text": "#F3F4F6",
                 "muted": "#A7B0C0", "accent": "#60A5FA", "accent_hover": "#3B82F6",
                 "border": "#374151", "tree": "#182231", "selected": "#263F60",
                 "success": "#4ADE80"}
    }

    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry(f"{min(1440, root.winfo_screenwidth()-50)}x{min(900, root.winfo_screenheight()-90)}")
        # Minimalny rozmiar chroni stałe sekcje sterujące przed obcięciem.
        self.root.minsize(980, 620)
        self.events = queue.Queue()
        self.results = []
        self.scanned_items = []
        self.cache_items = {}
        self.filter_name = "all"
        self.filter_buttons = {}
        self._manual_tree_widths = {}
        self._tree_resize_column = None
        self._cell_tip = None
        self._cell_tip_after = None
        self._cell_tip_target = None
        self.scan_mode = None
        self.inventory_folder = None
        self.duplicate_scan_valid = False
        self.scan_incomplete = False
        self._scan_previous_items = []
        self.concert_destination = tk.StringVar()
        self.folder = tk.StringVar()
        self.status = tk.StringVar(value="Wybierz folder z muzyką, aby rozpocząć.")
        self.threshold = tk.DoubleVar(value=0.82)
        self.cancel_event = threading.Event()
        self.is_scanning = False
        self.playback_stop_event = threading.Event()
        self.playback_process = None
        self.playback_lock = threading.Lock()
        self.tag_job_running = False
        self.tag_cancel = threading.Event()
        self.tag_mode = None
        self.acoustid_api_key = configured_acoustid_key()
        self._acoustid_key_rejected = False
        self.design = UI_DESIGN
        self.theme_name = "dark" if self.design == "dark_pro" else self.load_theme()
        self.last_folder = self.load_last_folder()
        if self.last_folder:
            self.folder.set(self.last_folder)
        try:
            self.concert_destination.set(json.loads(settings_path().read_text(encoding="utf-8")).get("concert_destination", ""))
        except Exception:
            pass
        self.reset_concert_destination(only_empty=True)
        self._build()
        self.apply_theme()
        self._fit_tree_columns()
        if self.design == "glassy_modern":
            self._animate_equalizer()
        self.root.after(100, self._poll)

    def load_theme(self):
        try:
            return json.loads(settings_path().read_text(encoding="utf-8")).get("theme", "light")
        except Exception:
            return "light"

    def load_last_folder(self):
        try:
            return json.loads(settings_path().read_text(encoding="utf-8")).get("last_folder", "")
        except Exception:
            return ""

    def save_settings(self):
        try:
            current = read_settings()
            current.update({"theme": self.theme_name, "last_folder": self.folder.get().strip(), "concert_destination": self.concert_destination.get()})
            if getattr(self, "acoustid_api_key", ""):
                current["acoustid_api_key"] = self.acoustid_api_key
            write_settings(current)
        except Exception:
            pass

    def configure_acoustid_key(self, parent=None):
        if self.tag_job_running or self.is_scanning:
            return False
        key = simpledialog.askstring(APP_TITLE, tr("Ustaw klucz AcoustID"), show="*",
                                     parent=parent or self.root)
        if not key or not key.strip():
            return False
        try:
            self.acoustid_api_key = save_acoustid_key(key)
        except (OSError, ValueError) as exc:
            messagebox.showerror(APP_TITLE, str(exc), parent=parent or self.root)
            return False
        self._acoustid_key_rejected = False
        self.status.set(tr("Klucz AcoustID zapisano lokalnie."))
        return True

    def save_theme(self):
        self.save_settings()

    def _build(self):
        self.style = ttk.Style()
        self.style.theme_use("clam")

        # Office-inspired ribbon: fixed command area, expandable results table.
        self.root.grid_rowconfigure(0, weight=0)
        self.root.grid_rowconfigure(1, weight=0)
        self.root.grid_rowconfigure(2, weight=0)
        self.root.grid_rowconfigure(3, weight=1)
        self.root.grid_rowconfigure(4, weight=0)
        self.root.grid_columnconfigure(0, weight=1)

        titlebar = ttk.Frame(self.root, style="App.TFrame", padding=(14, 8, 14, 6))
        titlebar.grid(row=0, column=0, sticky="ew")
        titlebar.grid_columnconfigure(0, weight=1)
        ttk.Label(titlebar, text="MP3 DUPLICATE FINDER",
                  style="RibbonTitle.TLabel").grid(row=0, column=0, sticky="w")
        if self.design == "glassy_modern":
            titlebar.grid_columnconfigure(0, weight=0)
            titlebar.grid_columnconfigure(1, weight=1)
            self.equalizer = tk.Canvas(titlebar, width=180, height=34,
                                       highlightthickness=0, borderwidth=0)
            self.equalizer.grid(row=0, column=1, sticky="ew", padx=12)
            self.equalizer_bars = [self.equalizer.create_rectangle(0, 0, 0, 0, outline="")
                                   for _ in range(25)]
            self.equalizer_was_scanning = False
            self.equalizer_success_until = 0.0
        offset = 1 if self.design == "glassy_modern" else 0
        ttk.Label(titlebar, text=f"v{APP_VERSION}", style="RibbonVersion.TLabel").grid(row=0, column=1 + offset, padx=(8, 16))
        self.theme_btn = GlassButton(titlebar, text="🌙  " + tr("Tryb ciemny"),
                                    command=self.toggle_theme, width=15, style="RibbonSmall.TButton")
        self.theme_btn.grid(row=0, column=2 + offset, padx=(0, 6))
        GlassButton(titlebar, text=tr("O programie"), command=self.show_about,
                   width=12, style="RibbonSmall.TButton").grid(row=0, column=3 + offset, padx=(0, 6))
        GlassButton(titlebar, text="❔  " + tr("Pomoc"), command=self.show_help,
                   width=10, style="RibbonSmall.TButton").grid(row=0, column=4 + offset)

        tabs = ttk.Frame(self.root, style="RibbonTabs.TFrame", padding=(14, 0, 14, 0))
        tabs.grid(row=1, column=0, sticky="ew")
        ttk.Label(tabs, text=tr("Narzędzia główne"), style="RibbonTabActive.TLabel",
                  padding=(0, 5)).pack(side="left")

        ribbon = ttk.Frame(self.root, style="Ribbon.TFrame", padding=(10, 9, 10, 7))
        ribbon.grid(row=2, column=0, sticky="ew")
        ribbon.grid_columnconfigure(0, weight=3)
        ribbon.grid_columnconfigure(1, weight=2)
        ribbon.grid_columnconfigure(2, weight=1)
        ribbon.grid_columnconfigure(3, weight=2)
        ribbon.grid_columnconfigure(4, weight=2)

        # Folder and threshold stay above the two equal-height command rows.
        ribbon.grid_columnconfigure(0, weight=1)
        for col in range(1, 5):
            ribbon.grid_columnconfigure(col, weight=0)
        library = ttk.Frame(ribbon, style="RibbonGroup.TFrame", padding=(7, 2))
        library.grid(row=0, column=0, sticky="ew", padx=(0, 7))
        ttk.Label(library, text=tr("Folder do przeskanowania"), style="RibbonGroupTitle.TLabel").pack(anchor="w")
        folder_row = ttk.Frame(library, style="RibbonGroup.TFrame")
        folder_row.pack(fill="x")
        self.folder_entry = ttk.Entry(folder_row, textvariable=self.folder, style="App.TEntry")
        self.folder_entry.pack(side="left", fill="x", expand=True)
        self.folder_entry.bind("<Return>", lambda _: self.reset_concert_destination())
        GlassButton(folder_row, text="…", width=4, command=self.choose,
                   style="RibbonSmall.TButton").pack(side="left", padx=(5, 0))
        self.clean_btn = GlassButton(folder_row, text=tr("Grupuj"), width=11, command=self.start_clean,
                                     style="RibbonSmall.TButton")
        self.clean_btn.pack(side="left", padx=(6, 0))

        scan = ttk.Frame(ribbon, style="RibbonGroup.TFrame", padding=(7, 2))
        scan.grid(row=0, column=1, columnspan=4, sticky="ew")
        threshold_row = ttk.Frame(scan, style="RibbonGroup.TFrame")
        threshold_row.pack(fill="x", pady=(1, 2))
        ttk.Label(threshold_row, text=tr("Próg podobieństwa:"), style="RibbonHint.TLabel").pack(side="left")
        self.th_label = ttk.Label(threshold_row, text="82%", style="RibbonValue.TLabel")
        self.th_label.pack(side="right")
        self.threshold_scale = ttk.Scale(scan, from_=0.65, to=0.98, variable=self.threshold,
                                         orient="horizontal", length=240)
        self.threshold_scale.pack(fill="x", pady=(0, 2))
        self.threshold.trace_add("write", lambda *_: self.th_label.config(text=f"{self.threshold.get():.0%}"))
        tools = ttk.Frame(ribbon, style="RibbonGroup.TFrame", padding=(3, 5))
        tools.grid(row=1, column=0, columnspan=5, sticky="ew")
        for col in range(6):
            tools.columnconfigure(col, weight=1, uniform="desktop_tools")
        def tile(icon, label, command, row, col):
            button = GlassButton(tools, text=icon + " " + tr(label), command=command, style="Desktop.TButton")
            button.grid(row=row, column=col, sticky="nsew", padx=3, pady=3)
            return button
        self.scan_btn = tile("▶", "Skanuj", self.start_scan, 0, 0)
        self.concert_btn = tile("♫", "Znajdź koncertowe", self.start_concert_scan, 0, 1)
        self.verify_btn = tile("✓", "Sprawdź LIVE z audio", self.start_verification, 0, 2)
        self.tag_btn = tile("◎", "Uzupełnij tagi z internetu", self.start_tag_completion, 0, 3)
        self.rename_btn = tile("✎", "Zmień nazwę z tagu", lambda: self.start_tag_completion(rename=True), 0, 4)
        self.play_btn = tile("▶", "Odsłuch 15 s", self.play_selected, 0, 5)
        tile("↑", "Import CSV", self.import_csv, 1, 0)
        tile("↓", "Eksport CSV", self.export_csv, 1, 1)
        tile("☑", "Zaznacz kopie", self.select_suggested_duplicates, 1, 2)
        tile("→", "Przenieś do Duplikaty", self.move_selected, 1, 3)
        tile("☑", "Zaznacz koncertowe", self.select_concerts, 1, 4)
        tile("▣", "Otwórz folder", self.open_location, 1, 5)
        self.stop_btn = GlassButton(tools, state="disabled")
        self.stop_play_btn = GlassButton(tools, state="disabled")
        # Short explanatory line under the ribbon.
        hint = ttk.Frame(self.root, style="App.TFrame", padding=(14, 2, 14, 7))
        hint.grid(row=3, column=0, sticky="nsew")
        hint.grid_rowconfigure(2, weight=1)
        hint.grid_columnconfigure(0, weight=1)
        results_head = ttk.Frame(hint, style="App.TFrame")
        results_head.grid(row=0, column=0, sticky="ew", pady=(0, 7))
        results_head.grid_columnconfigure(0, weight=1)
        ttk.Label(results_head, text=tr("Wyniki analizy"), style="ResultsTitle.TLabel").grid(
            row=0, column=0, sticky="w")
        self.count_label = ttk.Label(results_head, text="Gotowe do skanowania",
                                     style="ResultsCount.TLabel")
        self.count_label.grid(row=0, column=1, sticky="e")

        filters = ttk.Frame(hint, style="App.TFrame")
        filters.grid(row=1, column=0, sticky="ew", pady=(0, 5))
        self.filter_labels = {"all": "Wszystkie", "duplicates": "Duplikaty",
                              "live": "Koncertowe", "review": "Do weryfikacji"}
        for name, label in self.filter_labels.items():
            button = ttk.Button(filters, text=tr(label), command=lambda n=name: self.set_filter(n),
                                style="Filter.TButton", width=18)
            button.pack(side="left", padx=(0, 5))
            self.filter_buttons[name] = button
        table_wrap = ttk.Frame(hint, style="Card.TFrame", padding=7)
        table_wrap.grid(row=2, column=0, sticky="nsew")
        table_wrap.grid_rowconfigure(0, weight=1)
        table_wrap.grid_columnconfigure(0, weight=1)
        cols = tuple(spec[0] for spec in self.COLUMN_SPECS)
        self.tree = ttk.Treeview(table_wrap, columns=cols, show="headings", selectmode="extended")
        for column, title, width, minimum, _maximum in self.COLUMN_SPECS:
            self.tree.heading(column, text=tr(title))
            self.tree.column(column, width=width, minwidth=minimum, stretch=False, anchor="w")
        yscroll = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        xscroll = ttk.Scrollbar(hint, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=3, column=0, sticky="ew", padx=(7, 0))
        self.tree.tag_configure("lower_quality", foreground="#DC2626")
        self.tree.bind("<ButtonPress-1>", self._tree_press)
        self.tree.bind("<ButtonRelease-1>", self._tree_release)
        self.tree.bind("<Double-1>", self._tree_double_click)
        self.tree.bind("<Motion>", self._tree_motion)
        self.tree.bind("<Leave>", self._hide_cell_tooltip)
        self.tree.bind("<MouseWheel>", self._hide_cell_tooltip, add="+")
        self.tree.bind("<Button-4>", self._hide_cell_tooltip, add="+")
        self.tree.bind("<Button-5>", self._hide_cell_tooltip, add="+")

        destination = ttk.Frame(hint, style="RibbonGroup.TFrame", padding=(8, 6))
        destination.grid(row=4, column=0, sticky="ew", pady=(7, 0))
        destination.columnconfigure(1, weight=1)
        ttk.Label(destination, text=tr("Folder koncertów"), style="RibbonGroupTitle.TLabel").grid(row=0, column=0, padx=(0, 8))
        ttk.Entry(destination, textvariable=self.concert_destination, style="App.TEntry",
                  state="readonly").grid(row=0, column=1, sticky="ew")
        GlassButton(destination, text=tr("Wybierz"), command=self.choose_concert_destination).grid(row=0, column=2, padx=6)
        self.move_live_btn = GlassButton(destination, text="→ " + tr("Przenieś koncertowe"),
                                        command=self.move_concerts, width=23)
        self.move_live_btn.grid(row=0, column=3)
        statusbar = ttk.Frame(self.root, style="StatusBar.TFrame", padding=(12, 6))
        statusbar.grid(row=4, column=0, sticky="ew")
        statusbar.grid_columnconfigure(0, weight=1)
        self.status_label = ttk.Label(statusbar, textvariable=self.status, style="Status.TLabel", anchor="w")
        self.status_label.grid(row=0, column=0, sticky="ew")
        self.scan_counts = tk.StringVar(value="Znalezione pliki: 0  |  Przeskanowane: 0/0")
        self.counts_label = ttk.Label(statusbar, textvariable=self.scan_counts, style="Status.TLabel", anchor="e")
        self.counts_label.grid(row=0, column=1, padx=(10, 10))
        self.progress = ttk.Progressbar(statusbar, mode="determinate", length=135, maximum=1)
        self.progress.grid(row=0, column=2)

    def apply_theme(self):
        p = dict(self.PALETTES[self.theme_name])
        design_colors = {
            "fluent": {},
            "classic": {"bg": "#E9EDF2", "surface": "#F8FAFC", "text": "#1F2937", "muted": "#526273", "accent": "#075985", "accent_hover": "#0C4A6E", "border": "#B8C4D1", "tree": "#FFFFFF", "selected": "#D7E7F5"},
            "dark_pro": {"muted": "#91A4BC", "accent": "#0891B2", "accent_hover": "#0E7490", "border": "#26364D"},
            "dashboard": {"bg": "#F4F2FA", "surface": "#FFFFFF", "text": "#24213A", "muted": "#716B87", "accent": "#6D4AFF", "accent_hover": "#5636D9", "border": "#E1DDF0", "tree": "#FFFFFF", "selected": "#E9E3FF"},
            "explorer": {"bg": "#F1F4F6", "surface": "#FFFFFF", "text": "#202B36", "muted": "#657482", "accent": "#0F766E", "accent_hover": "#115E59", "border": "#D5DDE3", "tree": "#FFFFFF", "selected": "#D9F0EC"},
            "glassy_modern": ({"bg": "#EAF4FC", "surface": "#F8FCFF", "text": "#17324D", "muted": "#5D7892", "accent": "#168BDB", "accent_hover": "#0874BD", "border": "#C5DCEF", "tree": "#FFFFFF", "selected": "#D8EEFF", "success": "#0EAD83"} if self.theme_name == "light" else {"bg": "#101F32", "surface": "#1B3048", "text": "#EAF5FF", "muted": "#A5C0D8", "accent": "#45B8F5", "accent_hover": "#2196D2", "border": "#34516D", "tree": "#14263A", "selected": "#244D6D", "success": "#48D6B0"})
        }
        p.update(design_colors.get(self.design, {}))
        self.root.configure(bg=p["bg"])
        if hasattr(self, "equalizer"):
            self.equalizer.configure(background=p["bg"])
        base_font = "Arial" if self.design == "classic" else UI_FONT
        self.style.configure(".", font=(base_font, 10))
        self.style.configure("App.TFrame", background=p["bg"])
        self.style.configure("Card.TFrame", background=p["surface"], borderwidth=1, relief="solid",
                             bordercolor=p["border"])
        self.style.configure("Title.TLabel", background=p["bg"], foreground=p["text"],
                             font=(UI_FONT, 20, "bold"))
        self.style.configure("Subtitle.TLabel", background=p["bg"], foreground=p["muted"], font=(UI_FONT, 9))
        self.style.configure("Section.TLabel", background=p["surface"], foreground=p["muted"],
                             font=(UI_FONT, 9, "bold"))
        self.style.configure("Body.TLabel", background=p["surface"], foreground=p["text"])
        self.style.configure("Value.TLabel", background=p["surface"], foreground=p["accent"],
                             font=(UI_FONT, 11, "bold"))
        self.style.configure("Hint.TLabel", background=p["surface"], foreground=p["muted"], font=(UI_FONT, 8))
        self.style.configure("Status.TLabel", background=p["bg"], foreground=p["muted"], font=(UI_FONT, 9))
        self.style.configure("RibbonTabs.TFrame", background=p["surface"])
        self.style.configure("Ribbon.TFrame", background=p["surface"], relief="solid" if self.design == "glassy_modern" else "flat", borderwidth=1 if self.design == "glassy_modern" else 0)
        self.style.configure("RibbonGroup.TFrame", background=p["surface"] if self.design == "glassy_modern" else p["bg"])
        self.style.configure("ResultsCount.TLabel", background=p["bg"], foreground=p["muted"],
                             font=(UI_FONT, 9))
        self.style.configure("StatusBar.TFrame", background=p["surface"], relief="solid", borderwidth=1)
        self.style.configure("RibbonTitle.TLabel", background=p["bg"], foreground=p["text"],
                             font=(UI_FONT, 15, "bold"))
        self.style.configure("RibbonVersion.TLabel", background=p["bg"], foreground=p["muted"],
                             font=(UI_FONT, 9))
        self.style.configure("RibbonTabActive.TLabel", background=p["surface"], foreground=p["accent"],
                             font=(UI_FONT, 9, "bold"))
        self.style.configure("RibbonTab.TLabel", background=p["surface"], foreground=p["muted"],
                             font=(UI_FONT, 9))
        self.style.configure("RibbonGroupTitle.TLabel", background=p["surface"], foreground=p["muted"],
                             font=(UI_FONT, 8, "bold"))
        self.style.configure("RibbonHint.TLabel", background=p["surface"], foreground=p["muted"],
                             font=(UI_FONT, 8))
        self.style.configure("RibbonValue.TLabel", background=p["surface"], foreground=p["accent"],
                             font=(UI_FONT, 9, "bold"))
        self.style.configure("ResultsTitle.TLabel", background=p["bg"], foreground=p["text"],
                             font=(UI_FONT, 11, "bold"))
        button_pad = (5, 4) if self.design in ("classic", "explorer") else ((12, 9) if self.design == "glassy_modern" else (9, 7))
        self.style.configure("Desktop.TButton", background=p["surface"], foreground=p["text"], padding=(8, 12), font=(UI_FONT, 10))
        self.style.map("Desktop.TButton", background=[("pressed", "#65CFFF"), ("active", "#9BE5FF")], foreground=[("pressed", "#10243A"), ("active", "#10243A")])
        self.style.configure("RibbonSmall.TButton", background=p["surface"], foreground=p["text"],
                             padding=button_pad, borderwidth=1, bordercolor=p["border"],
                             font=(base_font, 9))
        self.style.map("RibbonSmall.TButton", background=[("active", p["border"])])
        self.style.configure("RibbonLarge.TButton", background=p["surface"], foreground=p["text"],
                             padding=(5, 6), borderwidth=1, bordercolor=p["border"],
                             font=(UI_FONT, 8))
        self.style.map("RibbonLarge.TButton", background=[("active", p["selected"])])
        self.style.configure("RibbonLargeDanger.TButton", background=p["surface"], foreground="#DC2626",
                             padding=(5, 6), borderwidth=1, bordercolor=p["border"],
                             font=(UI_FONT, 8, "bold"))
        self.style.map("RibbonLargeDanger.TButton", background=[("active", p["border"])])
        self.style.configure("App.TEntry", fieldbackground=p["tree"], foreground=p["text"],
                             insertcolor=p["text"], bordercolor=p["border"], padding=8)
        self.style.configure("TScale", background=p["surface"], troughcolor=p["border"])
        self.style.configure("TProgressbar", troughcolor=p["border"], background=p["accent"])
        row_height = 24 if self.design in ("classic", "explorer") else (34 if self.design == "dashboard" else 30)
        self.style.configure("Treeview", background=p["tree"], fieldbackground=p["tree"],
                             foreground=p["text"], rowheight=row_height, bordercolor=p["border"],
                             font=(base_font, 9))
        heading_pad = 5 if self.design in ("classic", "explorer") else 9
        self.style.configure("Treeview.Heading", background=p["surface"], foreground=p["muted"],
                             font=(base_font, 8, "bold"), padding=heading_pad, relief="flat")
        self.style.map("Treeview", background=[("selected", p["selected"])],
                       foreground=[("selected", p["text"])])
        primary_pad = (10, 6) if self.design in ("classic", "explorer") else (15, 10)
        self.style.configure("Primary.TButton", background="#16A36A" if self.design == "glassy_modern" else p["accent"], foreground="#FFFFFF",
                             padding=primary_pad, borderwidth=0, font=(base_font, 9, "bold"))
        if self.design == "glassy_modern":
            colors = {"Scan": "#16A36A", "Stop": "#E34B5B", "Play": "#168BDB",
                      "Export": "#8056D9", "Folder": "#0F9DAD", "Manage": "#E58A27"}
            for name, color in colors.items():
                self.style.configure(name + ".TButton", background=color, foreground="#FFFFFF",
                                     padding=(10, 8), borderwidth=0, font=(base_font, 9, "bold"))
                self.style.map(name + ".TButton",
                               background=[("disabled", p["border"]),
                                           ("pressed", "!disabled", "#65CFFF"),
                                           ("active", "!disabled", "#9BE5FF")],
                               foreground=[("disabled", p["muted"]),
                                           ("pressed", "!disabled", "#10243A"),
                                           ("active", "!disabled", "#10243A")])
        self.style.map("Primary.TButton", background=[("active", p["accent_hover"]), ("disabled", p["border"])])
        self.style.configure("Secondary.TButton", background=p["surface"], foreground=p["text"],
                             padding=(10, 8), borderwidth=1, bordercolor=p["border"])
        self.style.map("Secondary.TButton", background=[("active", p["border"])])
        self.style.configure("Danger.TButton", background=p["surface"], foreground="#DC2626",
                             padding=(10, 8), borderwidth=1, bordercolor=p["border"])
        self.style.map("Danger.TButton", background=[("active", p["border"])])
        self.style.configure("Filter.TButton", background=p["surface"], foreground=p["text"], padding=(6, 5))
        self.style.configure("ActiveFilter.TButton", background=p["accent"], foreground="#10243A" if self.theme_name == "dark" else "#FFFFFF", padding=(6, 5))
        self.style.map("Filter.TButton", background=[("active", p["selected"])])
        self.style.map("ActiveFilter.TButton", background=[("active", p["accent_hover"])])
        self.style.map("App.TEntry", fieldbackground=[("readonly", p["tree"])])
        self.tree.tag_configure("live", foreground="#0E8265" if self.theme_name == "light" else "#68E7C3")
        self.tree.tag_configure("review", foreground="#9B5800" if self.theme_name == "light" else "#FFCC80")
        self.tree.tag_configure("lower_quality", foreground="#B91C1C" if self.theme_name == "light" else "#FDA4AF")
        self.update_filter_labels()
        install_glass_styles(self, p)
        self.theme_btn.configure(text=("☀️  " + tr("Tryb jasny")) if self.theme_name == "dark" else ("🌙  " + tr("Tryb ciemny")))

    def _animate_equalizer(self):
        """Decorative activity indicator; not a measured audio spectrum."""
        canvas = self.equalizer
        now = time.monotonic()
        scanning = self.is_scanning
        if self.equalizer_was_scanning and not scanning and not self.cancel_event.is_set():
            self.equalizer_success_until = now + 1.2
        self.equalizer_was_scanning = scanning
        playing = not self.stop_play_btn.instate(("disabled",))
        active = scanning or playing or self.tag_job_running
        speed = 5.5 if playing else (3.8 if active else 1.7)
        amplitude = 1.0 if active else 0.55
        width, height = canvas.winfo_width(), canvas.winfo_height()
        step = min(7.0, max(0.0, (width - 4) / 25))
        dark = self.theme_name == "dark"
        for i, bar in enumerate(self.equalizer_bars):
            envelope = 0.45 + 0.55 * math.sin(math.pi * (i + 1) / 26)
            wave = 0.5 + 0.5 * math.sin(now * speed + i * 0.65 + 0.8 * math.sin(now * 1.3 + i))
            h = min(height, 3 + max(0, height - 5) * envelope * amplitude * wave)
            x = width / 2 + (i - 12) * step
            color = ("#48D6B0" if dark else "#16A36A") if now < self.equalizer_success_until else (
                ("#58D8F5" if i < 12 else "#65AFFF") if dark else
                ("#0F9DAD" if i < 12 else "#168BDB"))
            canvas.coords(bar, x - step * 0.29, (height - h) / 2,
                          x + step * 0.29, (height + h) / 2)
            canvas.itemconfigure(bar, fill=color, state="normal" if step >= 2 else "hidden")
        self.root.after(50 if active else 100, self._animate_equalizer)

    def toggle_theme(self):
        self._hide_cell_tooltip()
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        self.save_theme()
        self.apply_theme()

    def show_help(self):
        """Display practical instructions for using MP3 Duplicate Finder."""
        win = tk.Toplevel(self.root)
        win.title("Pomoc — MP3 Duplicate Finder")
        win.transient(self.root)
        win.geometry("760x680")
        win.minsize(600, 480)
        p = self.PALETTES[self.theme_name]
        win.configure(bg=p["bg"])

        frame = ttk.Frame(win, padding=18, style="App.TFrame")
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Pomoc — jak korzystać z programu",
                  style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame, text="Instrukcja obsługi MP3 Duplicate Finder",
                  style="Subtitle.TLabel").pack(anchor="w", pady=(3, 12))

        content = tk.Frame(frame, bg=p["surface"], highlightthickness=1,
                           highlightbackground=p["border"])
        content.pack(fill="both", expand=True)
        scrollbar = ttk.Scrollbar(content, orient="vertical")
        help_text = tk.Text(content, wrap="word", yscrollcommand=scrollbar.set,
                            relief="flat", padx=14, pady=12, spacing1=2,
                            spacing3=5, bg=p["tree"], fg=p["text"],
                            insertbackground=p["text"], selectbackground=p["selected"],
                            font=(UI_FONT, 10), borderwidth=0,
                            highlightthickness=0)
        scrollbar.configure(command=help_text.yview)
        scrollbar.pack(side="right", fill="y")
        help_text.pack(side="left", fill="both", expand=True)

        help_text.tag_configure("heading", font=(UI_FONT, 11, "bold"),
                                 foreground=p["accent"], spacing1=9, spacing3=3)
        help_text.tag_configure("body", foreground=p["text"])
        sections = [
            ("1. Rozpoczęcie pracy",
             "W polu „Folder do przeskanowania” wskaż folder zawierający muzykę MP3. "
             "Program przeszukuje również podfoldery. Następnie kliknij „Skanuj”. "
             "Narzędzia FFmpeg i fpcalc analizują dźwięk. "
             "Nie zmieniaj ani nie przenoś plików podczas skanowania."),
            ("2. Próg podobieństwa",
             "Suwak określa minimalny poziom podobieństwa odcisków audio. Domyślna wartość "
             "to 82%, a dostępny zakres wynosi 65–98%. Niższy próg może wykryć więcej "
             "zmienionych wersji nagrania, ale zwiększa ryzyko nietrafionych dopasowań. "
             "Wyższy próg jest bardziej rygorystyczny i może pominąć część podobnych wersji. "
             "Wynik procentowy jest miarą podobieństwa odcisków, a nie gwarancją identyczności."),
            ("3. Odczytywanie wyników",
             "Tabela pokazuje rodzaj dopasowania, zgodność, orientacyjną jakość MP3, "
             "rozmiar oraz lokalizację pliku. Program rozpoznaje identyczną zawartość audio "
             "i podobne nagrania. Najpierw porównuje dźwięk, następnie tytuł i wykonawcę z tagów MP3. "
             "Różne lub niepełne tagi wymagają ręcznej weryfikacji. Ocena jakości jest heurystyczna — uwzględnia m.in. bitrate, "
             "częstotliwość próbkowania i rozmiar; nie jest oceną odsłuchową. "
             "Czerwone oznaczenie wskazuje plik o niższej jakości w danej parze."),
            ("4. Zaznaczanie sugerowanych duplikatów",
             "Po zakończeniu analizy program zaznacza jedynie sugerowane kopie po weryfikacji audio i tagów. "
             "Oryginały, różne lub niepełne tagi i niejednoznaczne wersje pozostają niezaznaczone. "
             "Możesz też zaznaczać i odznaczać pozycje ręcznie, używając Ctrl lub Shift."),
            ("5. Odsłuch i lokalizacja",
             "Zaznacz jeden lub więcej wierszy, a następnie użyj „Odsłuch 15 s”, aby "
             "odtworzyć maksymalnie 15 sekund pierwszego zaznaczonego pliku. „Stop audio” "
             "przerywa odsłuch. „Otwórz folder” otwiera lokalizację pierwszego zaznaczonego pliku. "
             "Dwukrotne kliknięcie wiersza również otwiera jego folder."),
            ("6. Przenoszenie plików",
             "Przycisk „Przenieś do Duplikaty” przenosi zaznaczone pliki do podfolderu "
             "„Duplikaty” w ich bieżących lokalizacjach. Przed operacją program prosi o "
             "potwierdzenie. Jeśli nazwa pliku już istnieje, dodaje numer do nazwy. "
             "Operacja przenosi pliki — nie usuwa ich. Przed przenoszeniem sprawdź "
             "zaznaczenie i upewnij się, że masz kopię zapasową ważnych nagrań."),
            ("7. Raport CSV i ponowne użycie skanu",
             "„Eksportuj CSV” zapisuje raport całej przeskanowanej biblioteki, nie tylko "
             "duplikatów. Raport zawiera nazwy, lokalizacje, odczytane tagi MP3, bitrate, "
             "status duplikatu oraz techniczne dane odcisków audio. „Wczytaj CSV” odtwarza "
             "zapisane wyniki i bazę. Przy kolejnym skanowaniu program może pominąć ponowną "
             "analizę audio plików, których ścieżka, rozmiar i czas modyfikacji nie uległy zmianie. "
             "Pliki nowe lub zmienione są analizowane ponownie. Starsze raporty bez danych "
             "odcisków służą do odtworzenia informacji, ale nie przyspieszają analizy."),
            ("8. Nagrania koncertowe (LIVE)",
             "Znajdź koncertowe przeszukuje nazwy i tagi MP3, bez ponownego liczenia odcisków audio. "
             "Koncertowe to nagrania z wyraźnym oznaczeniem LIVE; Do weryfikacji zawiera niejednoznaczne opisy. "
             "Sprawdź LIVE z audio używa AcoustID do porównania rozpoznanego nagrania z tytułem i wykonawcą w ID3; "
             "wymaga internetu i klucza API. Brak wyniku nie oznacza, że utwór nie jest koncertowy. "
             "Nie wykrywamy publiczności na podstawie dźwięku. Po odsłuchu zaznacz pliki i wybierz folder koncertów, "
             "a następnie potwierdź przenoszenie. Nie nadpisujemy istniejących plików."),
            ("9. Czyść / Group — porządkowanie wykonawców",
             "Przycisk Grupuj obok folderu muzyki odczytuje wykonawcę z tagu MP3 (ID3 TPE1). "
             "Korzysta z istniejącego folderu wykonawcy albo tworzy go w głównym folderze biblioteki. "
             "Podfoldery albumów we właściwym folderze wykonawcy pozostają bez zmian. "
             "Brak tagu i niejednoznaczna lokalizacja oznaczają pominięcie pliku. "
             "Foldery koncertów i duplikatów są pomijane. Lista przeniesień wymaga potwierdzenia. "
             "Program nie nadpisuje plików i zapisuje lokalny raport CSV z przeniesień."),
            ("10. Szerokość kolumn",
             "Lokalizacja pliku i Tag MP3 mają większą minimalną szerokość. "
             "Kolejne kolumny można zobaczyć, przesuwając poziomy pasek przewijania. "
             "Przeciągnij krawędź nagłówka, by zmienić szerokość, lub kliknij ją dwukrotnie, "
             "żeby dopasować kolumnę do treści. Po zatrzymaniu kursora nad skróconą lokalizacją "
             "lub tagiem pojawia się pełny tekst."),
            ("11. Zatrzymywanie i ustawienia",
             "„Stop” zatrzymuje bieżące skanowanie, odcisk audio i tagi już przeczytanych plików pozostają na liście Wszystkie. "
             "Program zapamiętuje ostatnio używany folder oraz wybrany motyw jasny lub ciemny. "
             "Pasek stanu pokazuje postęp i liczbę znalezionych oraz przeskanowanych plików."),
        ]
        for heading, body in sections:
            help_text.insert("end", heading + "\n", "heading")
            help_text.insert("end", body + "\n\n", "body")
        help_text.configure(state="disabled")
        GlassButton(frame, text="Zamknij", command=win.destroy,
                   style="Primary.TButton").pack(anchor="e", pady=(12, 0))

    def show_about(self):
        win = tk.Toplevel(self.root)
        win.title("O programie i licencja")
        win.transient(self.root)
        win.grab_set()
        win.geometry("590x510")
        win.minsize(500, 420)
        p = self.PALETTES[self.theme_name]
        win.configure(bg=p["bg"])
        frame = ttk.Frame(win, padding=20, style="App.TFrame")
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=APP_TITLE, style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame, text=f"Wersja {APP_VERSION}", style="Subtitle.TLabel").pack(anchor="w", pady=(2, 12))
        ttk.Label(frame, text="AUTOR", style="Section.TLabel").pack(anchor="w")
        ttk.Label(frame, text=AUTHOR, style="Body.TLabel", font=(UI_FONT, 11, "bold")).pack(anchor="w", pady=(4, 12))
        ttk.Label(frame, text="INFORMACJE O LICENCJI", style="Section.TLabel").pack(anchor="w")
        box = tk.Text(frame, wrap="word", height=15, relief="flat", padx=10, pady=10,
                      bg=p["tree"], fg=p["text"], insertbackground=p["text"],
                      font=(UI_FONT, 9), borderwidth=1, highlightthickness=1,
                      highlightbackground=p["border"])
        box.pack(fill="both", expand=True, pady=(6, 12))
        box.insert("1.0", COPYRIGHT + "\n\n" + LICENSE_TEXT)
        box.configure(state="disabled")
        bottom = ttk.Frame(frame, style="App.TFrame")
        bottom.pack(fill="x")
        GlassButton(bottom, text=tr("Ustaw klucz AcoustID"), command=lambda: self.configure_acoustid_key(win),
                    style="Primary.TButton").pack(side="left")
        GlassButton(bottom, text="Zamknij", command=win.destroy, style="Primary.TButton").pack(side="right")

    def choose(self):
        if self.is_scanning or self.tag_job_running:
            return
        path = filedialog.askdirectory(title=tr("Wybierz folder z plikami MP3"), initialdir=self.folder.get() if Path(self.folder.get()).is_dir() else None)
        if path:
            self.folder.set(path)
            self.reset_concert_destination()
            self.save_settings()

    def reset_concert_destination(self, only_empty=False):
        if not only_empty or not self.concert_destination.get():
            folder = self.folder.get().strip()
            self.concert_destination.set(str(Path(folder) / "Koncertowe") if folder else "")

    def choose_concert_destination(self):
        if self.is_scanning or self.tag_job_running:
            return
        path = filedialog.askdirectory(title=tr("Folder koncertów"),
                                       initialdir=self.folder.get() or str(Path.home()))
        if path:
            self.concert_destination.set(path)
            self.save_settings()

    def version_text(self, item):
        state, sources = item_category(item)
        label = {LIVE: "Koncertowe (opis)", REVIEW: "Możliwe live", OTHER: "Brak oznaczenia"}[state]
        names = {"title": "Tytuł", "album": "Album", "comment": "Komentarz",
                 "filename": "Nazwa pliku", "audio": "Odcisk audio"}
        return tr(label) + (" · " + ", ".join(tr(names[x]) for x in sources) if sources else "")

    def verification_text(self, item):
        result = item.get("verification") or {}
        status = result.get("status")
        if not status:
            return "—"
        label = {"match": "Tytuł i wykonawca zgodne", "different": "Różnica — sprawdź",
                 "missing": "Brak pełnego tagu", "ambiguous": "Niejednoznaczne",
                 "unknown": "Brak dopasowania", "error": "Błąd weryfikacji"}.get(status, "Niejednoznaczne")
        detail = " — ".join(str(result.get(key, "")) for key in ("artist", "title") if result.get(key))
        return tr(label) + (" · " + detail if detail else "")

    def duplicate_tag_text(self, item):
        status = item.get("duplicate_tag_status")
        return tr({"match": "Tagi zgodne", "conflict": "Tagi różne — sprawdź",
                   "missing": "Brak pełnych tagów", "live": "Wersja LIVE — sprawdź",
                   "indirect": "Pośrednia zgodność audio — sprawdź",
                   "unverified": "Tagi nieporównane"}.get(status, "—"))

    def needs_tag_review(self, item):
        return item.get("duplicate_tag_status") in ("conflict", "missing", "live", "indirect", "unverified")

    def is_suggested(self, item, kind, is_duplicate):
        if not is_duplicate or item.get("duplicate_tag_status") != "match":
            return False
        # Older CSV results may contain approximate matches of live tracks.
        # Such tracks must not be automatically selected as duplicate copies.
        if item_category(item)[0] != OTHER:
            return False
        # Verify-only scans can uncover live tracks in an old duplicate group;
        # the worker invalidates approximate suggestions after such a change.
        return True

    def category_counts(self):
        counts = {LIVE: 0, REVIEW: 0, OTHER: 0}
        for item in self.scanned_items:
            counts[item_category(item)[0]] += 1
        return counts

    def update_filter_labels(self):
        counts = self.category_counts()
        duplicate_count = sum(1 for _, _, _, is_duplicate in self.results if is_duplicate)
        review_count = sum(item_category(i)[0] == REVIEW or self.needs_tag_review(i) for i in self.scanned_items)
        numbers = {"all": len(self.scanned_items), "duplicates": duplicate_count,
                   "live": counts[LIVE], "review": review_count}
        for key, btn in self.filter_buttons.items():
            btn.configure(text=f"{tr(self.filter_labels[key])}  {numbers[key]}",
                          style="ActiveFilter.TButton" if key == self.filter_name else "Filter.TButton")

    def matches_filter(self, item, result):
        state = item_category(item)[0]
        if self.filter_name == "duplicates":
            return result is not None
        if self.filter_name == "live":
            return state == LIVE
        if self.filter_name == "review":
            return state == REVIEW or self.needs_tag_review(item)
        return True

    def insert_result(self, item, result, pending=False):
        state = item_category(item)[0]
        if result:
            kind, score, duplicate = result
        else:
            kind = "ANALIZA W TOKU…" if pending and self.scan_mode == "duplicates" else (
                "ODCISK ZAPISANY — analiza przerwana" if item.get("hash") and getattr(self, "scan_incomplete", False) else
                "BRAK DUPLIKATÓW" if item.get("hash") and not pending and getattr(self, "duplicate_scan_valid", False)
                else "Nie analizowano audio")
            score, duplicate = "—", False
        tags = []
        if self.is_suggested(item, kind, duplicate):
            tags.append("lower_quality")
        if self.needs_tag_review(item):
            tags.append(REVIEW)
        elif state in (LIVE, REVIEW):
            tags.append(state)
        return self.tree.insert("", "end", values=(
            tr(kind), score, quality_label(item), f'{item.get("size", 0) / 1024 / 1024:.1f} MB',
            str(item["path"]), tag_summary(item), self.duplicate_tag_text(item), self.version_text(item), self.verification_text(item)), tags=tags)

    def render_inventory(self, auto_select=False):
        self._hide_cell_tooltip()
        self.tree.delete(*self.tree.get_children())
        by_path = {str(item["path"]): (kind, score, duplicate)
                   for item, kind, score, duplicate in self.results}
        suggestions = []
        visible = 0
        # When scanning, a filter switch shows the already collected results.
        for item in sorted(self.scanned_items, key=lambda x: str(x["path"]).casefold()):
            result = by_path.get(str(item["path"]))
            if self.matches_filter(item, result):
                iid = self.insert_result(item, result, pending=self.is_scanning)
                visible += 1
                if auto_select and result and self.is_suggested(item, result[0], result[2]):
                    suggestions.append(iid)
        if suggestions:
            self.tree.selection_set(suggestions)
        self._fit_tree_columns()
        self.update_filter_labels()
        self.count_label.configure(text=f"{visible} / {len(self.scanned_items)}")

    def set_filter(self, name):
        self.filter_name = name
        self.render_inventory()

    def select_concerts(self):
        if self.is_scanning or self.tag_job_running:
            return
        self.set_filter("live")
        children = self.tree.get_children("")
        if children:
            self.tree.selection_set(children)
            self.tree.focus(children[0])
        self.status.set(f"Zaznaczono koncertowe: {len(children)}. Niejednoznaczne nagrania nie zostały zaznaczone.")

    def start_concert_scan(self):
        if self.is_scanning:
            if self.scan_mode == "concerts":
                self.stop_scan()
            return
        if self.tag_job_running:
            return
        folder = self.folder.get().strip()
        if not folder or not Path(folder).is_dir():
            messagebox.showwarning(APP_TITLE, tr("Najpierw wybierz prawidłowy folder."))
            return
        self.reset_concert_destination(only_empty=True)
        self.save_settings()
        prior = {str(Path(item["path"]).resolve()): item for item in self.scanned_items}
        prior_results = list(self.results)
        self.prior_duplicate_valid = self.duplicate_scan_valid
        self._remember_scan_inventory(folder)
        self.duplicate_scan_valid = False
        self.inventory_folder = Path(folder).resolve()
        self.cancel_event.clear()
        self.is_scanning = True
        self.scan_mode = "concerts"
        self.results = []
        self.scanned_items = []
        self.set_filter("live")
        self.concert_btn.configure(text="■ Zatrzymaj")
        self.progress.configure(maximum=1, value=0)
        self.stop_btn.configure(state="normal")
        threading.Thread(target=self._concert_worker,
                         args=(Path(folder), self.concert_destination.get(), prior, prior_results),
                         daemon=True).start()

    def _concert_worker(self, folder, destination, prior, prior_results):
        items = []
        try:
            files = []
            for root, dirs, names in os.walk(folder):
                if self.cancel_event.is_set():
                    break
                dirs[:] = [name for name in dirs if not excluded_directory(Path(root) / name, destination)]
                files.extend(Path(root) / name for name in names if name.lower().endswith(".mp3"))
            files.sort(key=lambda p: str(p).casefold())
            self.events.put(("progress_init", len(files)))
            unchanged = True
            for index, path in enumerate(files, 1):
                if self.cancel_event.is_set():
                    break
                self.events.put(("file_progress", str(path)))
                try:
                    stat = path.stat()
                    old = prior.get(str(path.resolve()))
                    if old and (old.get("size"), old.get("mtime_ns")) == (stat.st_size, stat.st_mtime_ns):
                        item = dict(old)
                    else:
                        unchanged = False
                        item = {"hash": "", "fp": (0, []), "quality": read_mp3_quality(path)}
                    fresh = read_id3_tags(path)
                    if old and fresh != old.get("tags"):
                        unchanged = False
                        item.pop("verification", None)
                    item.update(path=path, size=stat.st_size, mtime_ns=stat.st_mtime_ns, tags=fresh)
                    items.append(item)
                    self.events.put(("file_scanned", item.copy()))
                except OSError:
                    unchanged = False
                self.events.put(("progress", "Wyszukiwanie wersji koncertowych", index, len(files)))
            # Retain duplicate results only when the file set and its metadata
            # have not changed. Guard newly recognized LIVE files from suggestions.
            same = unchanged and len(items) == len(prior) == len(files) and not self.cancel_event.is_set()
            output = []
            if same:
                by_path = {str(Path(item["path"]).resolve()): item for item in items}
                output = [(by_path[str(Path(old["path"]).resolve())], kind, score, dup)
                          for old, kind, score, dup in prior_results
                          if str(Path(old["path"]).resolve()) in by_path]
            if not same:
                for item in items:
                    item.pop("duplicate_tag_status", None)
            self.events.put(("concert_valid", same and self.prior_duplicate_valid))
            self.events.put(("done", output, items, len(files), len(items), None, self.cancel_event.is_set()))
        except Exception as exc:
            self.events.put(("done", [], items, len(items), len(items), str(exc), False))

    def start_verification(self):
        if self.tag_job_running:
            if self.tag_mode == "verify":
                self.tag_cancel.set()
                self.status.set("Zatrzymywanie weryfikacji…")
            return
        if self.is_scanning:
            return
        if not self.scanned_items:
            messagebox.showinfo(APP_TITLE, "Najpierw wybierz folder i kliknij Znajdź koncertowe.")
            return
        selected = set(self.selected_paths())
        if selected:
            choice = messagebox.askyesnocancel(APP_TITLE,
                "Sprawdzić tylko zaznaczone pliki?\nTak — zaznaczone. Nie — cała wczytana biblioteka.\nAnuluj — nie rozpoczynaj.")
            if choice is None:
                return
        else:
            choice = False
        candidates = [item for item in self.scanned_items
                      if (not choice or Path(item["path"]) in selected) and Path(item["path"]).is_file()]
        if not candidates:
            return
        fpcalc = bundled_tool("fpcalc.exe") or bundled_tool("fpcalc")
        if not fpcalc:
            messagebox.showerror(APP_TITLE, "Nie znaleziono fpcalc (Chromaprint).")
            return
        api_key = self.acoustid_api_key.strip()
        if not api_key or self._acoustid_key_rejected:
            if not self.configure_acoustid_key():
                return
            api_key = self.acoustid_api_key
        if not messagebox.askyesno(APP_TITLE, f"Porównać nagrania z tagami MP3 ({len(candidates)} plików)?\n"
                                  "Do AcoustID trafią wyłącznie odciski audio i czasy trwania, nie pliki MP3. "
                                  "Operacja wymaga internetu i może długo potrwać. Tagi pozostaną bez zmian."):
            return
        self.tag_cancel.clear()
        self.tag_mode, self.tag_job_running = "verify", True
        self.scan_btn.configure(state="disabled")
        self.verify_btn.configure(text="■ Zatrzymaj")
        self.progress.configure(maximum=len(candidates), value=0)
        threading.Thread(target=self._verify_worker, args=(candidates, api_key.strip(), fpcalc), daemon=True).start()

    def _verify_worker(self, candidates, api_key, fpcalc):
        checked = found = errors = 0
        changed = False
        fatal = None
        for item in candidates:
            if self.tag_cancel.is_set():
                break
            try:
                path = Path(item["path"])
                stat = path.stat()
                if (item.get("size"), item.get("mtime_ns")) != (stat.st_size, stat.st_mtime_ns):
                    changed = True
                    item.update(size=stat.st_size, mtime_ns=stat.st_mtime_ns, hash="", fp=(0, []),
                                quality=read_mp3_quality(path))
                tags = read_id3_tags(path)
                item["tags"] = tags
                stdout, _ = run_cancellable([fpcalc, "-length", "0", str(path)], self.tag_cancel, text=True)
                fields = dict(line.split("=", 1) for line in stdout.splitlines() if "=" in line)
                duration = float(fields.get("DURATION", 0))
                fingerprint = fields.get("FINGERPRINT", "")
                if not fingerprint or duration <= 0:
                    raise ValueError("Brak fingerprintu")
                if self.tag_cancel.is_set():
                    break
                before = item_category(item)[0]
                matches = acoustid_lookup(api_key, duration, fingerprint, all_matches=True)
                verification = assess_lookup(tags, matches)
                # The recording's MusicBrainz disambiguation can explicitly
                # identify a live performance even when its title has no marker.
                if matches and verification["status"] not in ("unknown", "ambiguous"):
                    top = max(score for score, _ in matches)
                    ids = {r.get("id") for score, r in matches if score >= max(.85, top - .03)}
                    if len(ids) == 1 and None not in ids and not self.tag_cancel.is_set():
                        try:
                            recording = musicbrainz_recording(next(iter(ids)))
                        except Exception:
                            recording = {}
                        description = str(recording.get("disambiguation", ""))
                        if classify(Path("track.mp3"), {"TIT2": "(" + description + ")"})[0] == LIVE or description.casefold().startswith(("live,", "live at ", "live in ", "live recording")):
                            verification["live"] = LIVE
                if self.tag_cancel.is_set():
                    break
                item["verification"] = verification
                if item_category(item)[0] != before:
                    changed = True
                found += verification["status"] not in ("unknown", "ambiguous")
                self.tag_cancel.wait(.4)
            except InterruptedError:
                break
            except (AcoustIDInvalidKey, AcoustIDRateLimit) as exc:
                errors += 1
                checked += 1
                fatal = (isinstance(exc, AcoustIDInvalidKey), str(exc))
                break
            except Exception:
                item["verification"] = {"status": "error"}
                errors += 1
            checked += 1
            self.events.put(("verify_progress", checked, len(candidates), found))
        self.events.put(("verify_done", checked, found, errors, changed, fatal))

    def move_concerts(self):
        if self.is_scanning or self.tag_job_running:
            return
        chosen = set(self.selected_paths())
        by_path = {Path(item["path"]): item for item in self.scanned_items}
        paths = [path for path in chosen if path in by_path and item_category(by_path[path])[0] != OTHER]
        if not paths or len(paths) != len(chosen):
            messagebox.showwarning(APP_TITLE, "Zaznacz wyłącznie nagrania z oznaczeniem koncertowym lub „Do weryfikacji”.")
            return
        destination = self.concert_destination.get().strip()
        if not destination:
            messagebox.showwarning(APP_TITLE, "Wybierz folder koncertów.")
            return
        review = sum(item_category(by_path[path])[0] == REVIEW for path in paths)
        if not messagebox.askyesno(APP_TITLE,
            f"Przenieść {len(paths)} zaznaczonych MP3 do:\n{destination}\n\n"
            f"W tym {review} nagrań do weryfikacji. Sprawdź je przed potwierdzeniem. "
            "Pliki o tej samej nazwie nie zostaną nadpisane."):
            return
        self.move_paths(paths, lambda _: Path(destination))

    def move_paths(self, paths, destination_for):
        by_path = {Path(item["path"]): item for item in self.scanned_items}
        tasks = [(path, destination_for(path), by_path.get(path)) for path in paths]
        self.stop_playback()
        self.tag_job_running, self.tag_mode = True, "move"
        self.progress.configure(maximum=len(tasks), value=0)
        self.scan_btn.configure(state="disabled")
        threading.Thread(target=self._move_worker, args=(tasks,), daemon=True).start()

    def _move_worker(self, tasks):
        moved, errors = [], []
        for index, (path, dest, item) in enumerate(tasks, 1):
            try:
                stat = path.stat()
                if item and item.get("mtime_ns") and (stat.st_size, stat.st_mtime_ns) != (item.get("size"), item.get("mtime_ns")):
                    raise ValueError("Plik zmienił się od skanowania. Wymaga ponownej analizy.")
                new_path = safe_move(path, dest)
                moved.append((path, new_path))
            except Exception as exc:
                errors.append(f"{path.name}: {exc}")
            self.events.put(("move_progress", index, len(tasks), len(moved)))
        self.events.put(("move_done", moved, errors))

    def finish_move(self, moved, errors):
        moved_paths = {path for path, _ in moved}
        self.scanned_items = [item for item in self.scanned_items if Path(item["path"]) not in moved_paths]
        if any(Path(item["path"]) in moved_paths and not dup for item, _, _, dup in self.results):
            self.results = []
            self.duplicate_scan_valid = False
        else:
            self.results = [row for row in self.results if Path(row[0]["path"]) not in moved_paths]
        self.cache_items = {str(Path(item["path"]).resolve()): item for item in self.scanned_items if item.get("hash") and item.get("fp")}
        self.tag_job_running = False
        self.scan_btn.configure(state="normal")
        self.progress.configure(value=0)
        self.render_inventory()
        self.status.set(f"Przeniesiono: {len(moved)} · błędy: {len(errors)}.")
        if errors:
            messagebox.showwarning(APP_TITLE, self.status.get() + "\n" + "\n".join(errors[:8]))
        else:
            messagebox.showinfo(APP_TITLE, self.status.get())

    def start_clean(self):
        if self.tag_job_running:
            if self.tag_mode in ("clean_plan", "clean_move"):
                self.tag_cancel.set()
                self.clean_btn.configure(state="disabled")
                self.status.set(tr("Zatrzymywanie porządkowania…"))
            return
        if self.is_scanning:
            return
        folder = self.folder.get().strip()
        if not folder or not Path(folder).is_dir():
            messagebox.showwarning(APP_TITLE, tr("Najpierw wybierz prawidłowy folder."))
            return
        self.save_settings()
        self.tag_cancel.clear()
        self.tag_mode, self.tag_job_running = "clean_plan", True
        self.clean_btn.configure(text="■ " + tr("Stop"))
        self.scan_btn.configure(state="disabled")
        self.folder_entry.configure(state="readonly")
        self.status.set(tr("Grupuj — przygotowywanie listy plików…"))
        self.progress.configure(maximum=1, value=0)
        threading.Thread(target=self._clean_plan_worker,
                         args=(folder, self.concert_destination.get()), daemon=True).start()

    def _clean_plan_worker(self, folder, destination):
        try:
            plan = plan_clean(folder, read_id3_tags, destination, self.tag_cancel.is_set,
                              lambda n, total: self.events.put(("clean_progress", n, total, None)))
            self.events.put(("clean_plan", plan, None))
        except Exception as exc:
            self.events.put(("clean_plan", None, str(exc)))

    def finish_clean_controls(self):
        self.tag_job_running = False
        self.tag_mode = None
        self.clean_btn.configure(state="normal", text=tr("Grupuj"))
        self.scan_btn.configure(state="normal")
        self.folder_entry.configure(state="normal")
        self.progress.configure(value=0)

    def confirm_clean(self, plan, error):
        if error:
            self.finish_clean_controls()
            self.status.set(tr("Błąd porządkowania."))
            messagebox.showerror(APP_TITLE, error)
            return
        if plan.cancelled or self.tag_cancel.is_set():
            self.finish_clean_controls()
            self.status.set(tr("Anulowano porządkowanie. Nie przeniesiono plików."))
            return
        folders = {task.directory for task in plan.tasks}
        new_folders = sum(not directory.exists() for directory in folders)
        summary = tr("Pliki do przeniesienia: {moves}\nFoldery: {folders} (nowe: {new})\n"
                     "Już uporządkowane: {already}\nBrak wykonawcy: {missing}\n"
                     "Niejednoznaczny folder: {ambiguous}\nBłędy odczytu: {errors}").format(
                     moves=len(plan.tasks), folders=len(folders), new=new_folders,
                     already=plan.already, missing=plan.missing, ambiguous=plan.ambiguous, errors=len(plan.errors))
        if not plan.tasks:
            self.finish_clean_controls()
            self.status.set(tr("Brak plików do przeniesienia."))
            messagebox.showinfo(APP_TITLE, summary)
            return
        examples = "\n".join(f"{task.source.name} → {task.directory.relative_to(plan.root)}"
                             for task in plan.tasks[:5])
        text = f"{plan.root}\n\n{summary}\n\n{examples}\n\n" + tr(
            "Przenieść pliki według wykonawcy z tagu MP3? Istniejące pliki nie zostaną nadpisane.")
        if not messagebox.askyesno(APP_TITLE, text):
            self.finish_clean_controls()
            self.status.set(tr("Anulowano porządkowanie. Nie przeniesiono plików."))
            return
        self.stop_playback()
        self.tag_mode = "clean_move"
        self.progress.configure(maximum=max(len(plan.tasks), 1), value=0)
        threading.Thread(target=self._clean_move_worker, args=(plan,), daemon=True).start()

    def _clean_move_worker(self, plan):
        try:
            moved, errors, cancelled = execute_clean(plan, self.tag_cancel.is_set,
                lambda n, total, count: self.events.put(("clean_progress", n, total, count)))
            self.events.put(("clean_done", moved, errors, cancelled, len(plan.tasks)))
        except Exception as exc:
            self.events.put(("clean_done", [], [str(exc)], False, len(plan.tasks)))

    def finish_clean(self, moved, errors, cancelled, total):
        # Clean never removes managed tracks from the library. Repoint paths
        # and cache keys so the next scan can reuse their fingerprints.
        locations = {os.path.normcase(os.path.abspath(task.source)): (task, dest)
                     for task, dest in moved}
        changed = False
        seen = set()
        for item in [*self.scanned_items, *[row[0] for row in self.results], *self.cache_items.values()]:
            if id(item) in seen:
                continue
            seen.add(id(item))
            found = locations.get(os.path.normcase(os.path.abspath(item["path"])))
            if not found:
                continue
            task, dest = found
            if (item.get("size"), item.get("mtime_ns")) != task.stamp[:2] or item.get("tags") != task.tags:
                item.update(hash="", fp=(0, []), tags=task.tags, quality={})
                item.pop("verification", None)
                item.pop("duplicate_tag_status", None)
                changed = True
            item["path"] = dest
            try:
                stat = dest.stat()
                item.update(size=stat.st_size, mtime_ns=stat.st_mtime_ns)
            except OSError:
                item.update(hash="", fp=(0, []))
                changed = True
        if changed:
            self.results = []
            self.duplicate_scan_valid = False
            for item in self.scanned_items:
                item.pop("duplicate_tag_status", None)
        self.cache_items = {str(Path(item["path"]).resolve()): item for item in self.scanned_items
                            if item.get("hash") and item.get("fp")}
        self.finish_clean_controls()
        self.render_inventory()
        summary = tr("Przeniesiono: {moved}/{total} · błędy: {errors}.").format(
            moved=len(moved), total=total, errors=len(errors))
        if cancelled:
            summary += " " + tr("Porządkowanie zatrzymane.")
        self.status.set(summary)
        # Keep a local record of successful moves (no network or metadata changes).
        note = ""
        if moved:
            try:
                log_dir = settings_path().parent
                log_dir.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(mode="w", newline="", encoding="utf-8-sig",
                        dir=log_dir, prefix="clean_", suffix=".csv", delete=False) as report:
                    writer = csv.writer(report, delimiter=";")
                    writer.writerow(["Source", "Destination", "Artist"])
                    for task, dest in moved:
                        # Prevent spreadsheet formula interpretation of untrusted tags.
                        fields = [str(task.source), str(dest), task.artist]
                        writer.writerow(["'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value for value in fields])
                    note = "\n\n" + tr("Raport przeniesień:") + "\n" + report.name
            except OSError:
                note = "\n\n" + tr("Nie udało się zapisać raportu.")
        if errors:
            messagebox.showwarning(APP_TITLE, summary + "\n" + "\n".join(errors[:8]) + note)
        else:
            messagebox.showinfo(APP_TITLE, summary + note)

    def start_tag_completion(self, rename=False):
        mode = "rename" if rename else "tags"
        if self.tag_job_running:
            if self.tag_mode == mode:
                self.tag_cancel.set()
                self.status.set("Zatrzymywanie operacji…")
            return
        if self.is_scanning or self.tag_job_running:
            return
        candidates = [item for item in self.scanned_items if Path(item["path"]).is_file() and (rename or item.get("fp"))]
        if not candidates:
            messagebox.showinfo(APP_TITLE, "Najpierw przeskanuj katalog MP3.")
            return
        api_key = self.acoustid_api_key.strip()
        fpcalc = None
        if not rename:
            if not api_key or self._acoustid_key_rejected:
                if not self.configure_acoustid_key():
                    return
                api_key = self.acoustid_api_key
            fpcalc = bundled_tool("fpcalc.exe") or bundled_tool("fpcalc")
            if not fpcalc:
                messagebox.showerror(APP_TITLE, "Nie znaleziono fpcalc (Chromaprint).")
                return
        if not messagebox.askyesno(APP_TITLE, f"Sprawdzić {len(candidates)} plików?"):
            return
        self.tag_cancel.clear()
        self.tag_mode = mode
        self.tag_job_running = True
        self.scan_btn.configure(state="disabled")
        self.tag_btn.configure(text="■ Zatrzymaj uzupełnianie" if not rename else "◎ Uzupełnij tagi z internetu", state="disabled" if rename else "normal")
        self.rename_btn.configure(text="■ Zatrzymaj zmianę nazw" if rename else "✎ Zmień nazwę z tagu", state="normal" if rename else "disabled")
        self.progress.configure(maximum=len(candidates), value=0)
        threading.Thread(target=self._tag_completion_worker, args=(candidates, api_key, fpcalc, rename), daemon=True).start()

    def _tag_completion_worker(self, candidates, api_key, fpcalc, rename):
        updated = unmatched = completed = 0
        error_details = []
        fatal = None
        total = len(candidates)
        for item in candidates:
            if self.tag_cancel.is_set():
                break
            path = Path(item["path"])
            stage = "odczyt tagów"
            try:
                tags = read_id3_tags(path)
                changed = False
                if rename:
                    stage = "zmiana nazwy"
                    if tags.get("TIT2") and not self.tag_cancel.is_set():
                        new_path = rename_mp3_to_title(path, tags["TIT2"])
                        if new_path != path:
                            item["path"] = str(new_path)
                            self.events.put(("file_renamed", str(path), str(new_path)))
                            path = new_path
                            changed = True
                elif any(not tags.get(k) for k in ("TIT2", "TPE1", "TALB", "TRCK", "TDRC", "TCON")):
                    stage = "Chromaprint"
                    stdout, stderr = run_cancellable([fpcalc, "-length", "0", str(path)], self.tag_cancel, text=True)
                    fields = dict(line.split("=", 1) for line in stdout.splitlines() if "=" in line)
                    fingerprint = fields.get("FINGERPRINT", "").strip()
                    duration = float(fields.get("DURATION", 0))
                    if not fingerprint or duration <= 0:
                        raise RuntimeError("Brak fingerprintu lub czasu trwania")
                    if self.tag_cancel.is_set():
                        break
                    stage = "AcoustID"
                    score, match = acoustid_lookup(api_key, duration, fingerprint)
                    if self.tag_cancel.is_set():
                        break
                    if match and score >= 0.80 and match.get("id"):
                        stage = "MusicBrainz"
                        metadata = metadata_from_recording(musicbrainz_recording(match["id"]))
                        if self.tag_cancel.is_set():
                            break
                        if metadata.get("title") and metadata.get("artist"):
                            stage = "okładka"
                            cover, mime = fetch_cover_art(metadata.get("release_id"))
                            if self.tag_cancel.is_set():
                                break
                            stage = "zapis ID3"
                            changed = fill_missing_id3_tags(path, metadata, cover, mime)
                item["tags"] = read_id3_tags(path)
                item.pop("verification", None)
                stat = path.stat()
                item["size"], item["mtime_ns"] = stat.st_size, stat.st_mtime_ns
                self.events.put(("file_metadata_updated", str(path), tag_summary(item)))
                if changed:
                    updated += 1
                else:
                    unmatched += 1
            except InterruptedError:
                break
            except (AcoustIDInvalidKey, AcoustIDRateLimit) as exc:
                # The same client key applies to every file; never retry the
                # remainder of a library with a rejected key.
                error_details.append(f"{path.name} — etap: {stage} — {type(exc).__name__}: {exc}")
                fatal = (isinstance(exc, AcoustIDInvalidKey), str(exc))
                completed += 1
                break
            except Exception as exc:
                error_details.append(f"{path.name} — etap: {stage} — {type(exc).__name__}: {exc}")
            completed += 1
            self.events.put(("tags_progress", completed, total, updated))
        self.events.put(("tags_done", updated, unmatched, len(error_details), completed, error_details, fatal))

    def _remember_scan_inventory(self, folder):
        # A stopped repeat scan may not have reached all records of the same
        # library yet; retain previous records as long as their file stat matches.
        self._scan_previous_items = (list(self.scanned_items)
                                     if self.inventory_folder == Path(folder).resolve() else [])
        self.scan_incomplete = False

    def stop_scan(self):
        if self.is_scanning:
            self.cancel_event.set()
            self.stop_btn.configure(state="disabled")
            active_btn = self.concert_btn if self.scan_mode == "concerts" else self.scan_btn
            active_btn.configure(state="disabled", text="Zatrzymywanie…")
            self.status.set("Zatrzymywanie skanowania…")

    def start_scan(self):
        if self.is_scanning:
            if self.scan_mode == "duplicates":
                self.stop_scan()
            return
        if self.tag_job_running:
            return
        folder = self.folder.get().strip()
        if not folder or not Path(folder).is_dir():
            messagebox.showwarning(APP_TITLE, tr("Najpierw wybierz prawidłowy folder."))
            return
        ffmpeg = bundled_tool("ffmpeg.exe") or bundled_tool("ffmpeg")
        fpcalc = bundled_tool("fpcalc.exe") or bundled_tool("fpcalc")
        missing = []
        if not ffmpeg:
            missing.append("FFmpeg (ffmpeg)")
        if not fpcalc:
            missing.append("Chromaprint (fpcalc)")
        if missing:
            messagebox.showerror(APP_TITLE, "Nie znaleziono: " + ", ".join(missing) +
                                 ". Umieść pliki obok programu lub sprawdź paczkę instalacyjną.")
            return
        self.save_settings()
        self.cancel_event.clear()
        self.is_scanning = True
        self.scan_mode = "duplicates"
        self._remember_scan_inventory(folder)
        self.duplicate_scan_valid = False
        self.inventory_folder = Path(folder).resolve()
        self.reset_concert_destination(only_empty=True)
        self.filter_name = "all"
        self.scan_btn.configure(state="normal", text="■ Zatrzymaj")
        self.stop_btn.configure(state="normal")
        self.progress.configure(mode="determinate", maximum=1, value=0)
        self.scan_counts.set("Znalezione pliki: 0  |  Przeskanowane: 0/0")
        self.status.set(tr("Wyszukiwanie plików MP3…"))
        self._hide_cell_tooltip()
        self.tree.delete(*self.tree.get_children())
        self.results = []
        self.scanned_items = []
        self.update_filter_labels()
        self.count_label.configure(text="Analiza w toku…")
        if self.design == "dashboard":
            self.dashboard_status.set("SKANOWANIE")
            self.dashboard_results.set("…")
        threshold = float(self.threshold.get())
        cached_items = dict(self.cache_items)
        threading.Thread(target=self._scan_worker,
                         args=(Path(folder), ffmpeg, fpcalc, threshold, cached_items, self.concert_destination.get()), daemon=True).start()

    def _scan_worker(self, folder, ffmpeg, fpcalc, threshold, cached_items=None, destination=None):
        cached_items = cached_items or {}
        files, items = [], []
        try:
            # Do not descend into folders reserved for duplicate files.
            # Match folder names case-insensitively on every operating system.

            for current_root, dirnames, filenames in os.walk(folder):
                if self.cancel_event.is_set():
                    break
                dirnames[:] = [name for name in dirnames
                               if not excluded_directory(Path(current_root) / name, destination)]
                for filename in filenames:
                    candidate = Path(current_root) / filename
                    if candidate.suffix.lower() == ".mp3":
                        files.append(candidate)
            files.sort(key=lambda p: str(p).casefold())
            self.events.put(("progress_init", len(files)))
            self.events.put(("status", f"Znaleziono {len(files)} plików MP3. Obliczanie odcisków audio…"))
            for i, path in enumerate(files, 1):
                if self.cancel_event.is_set():
                    break
                self.events.put(("file_progress", str(path)))
                try:
                    stat = path.stat()
                    cached = cached_items.get(str(path.resolve()))
                    if cached and cached.get("size") == stat.st_size and cached.get("mtime_ns") == stat.st_mtime_ns and cached.get("hash") and cached.get("fp"):
                        item = dict(cached)
                        item["path"] = path
                        item["size"] = stat.st_size
                        fresh_tags = read_id3_tags(path)
                        if fresh_tags != item.get("tags"):
                            item.pop("verification", None)
                        item["tags"] = fresh_tags
                    else:
                        decoded = decode_audio(path, ffmpeg, self.cancel_event)
                        audio_hash = hashlib.sha256(decoded).hexdigest()
                        fingerprint = chromaprint_signature(path, fpcalc, self.cancel_event)
                        item = {"path": path, "hash": audio_hash, "fp": fingerprint,
                                "size": stat.st_size, "mtime_ns": stat.st_mtime_ns,
                                "tags": read_id3_tags(path), "quality": read_mp3_quality(path)}
                    item.pop("duplicate_tag_status", None)
                    items.append(item)
                    self.events.put(("file_scanned", item.copy()))
                except InterruptedError:
                    break
                except Exception as exc:
                    self.events.put(("status", f"Pominięto {path.name}: {exc}"))
                self.events.put(("progress", "Skanowanie plików", i, len(files)))
            if self.cancel_event.is_set():
                self.events.put(("done", [], items, len(files), len(items), None, True))
                return
            # Build connected duplicate groups. Exact hashes and sufficiently similar
            # fingerprints belong to the same group; each group gets one canonical original.
            parent = list(range(len(items)))

            def find(index):
                while parent[index] != index:
                    parent[index] = parent[parent[index]]
                    index = parent[index]
                return index

            def union(left, right):
                root_left, root_right = find(left), find(right)
                if root_left != root_right:
                    parent[root_right] = root_left

            by_hash = {}
            for index, item in enumerate(items):
                by_hash.setdefault(item["hash"], []).append(index)
            for indexes in by_hash.values():
                for index in indexes[1:]:
                    union(indexes[0], index)

            # Phase 1: retain only audio-based candidates. No tag comparison
            # or LIVE filtering influences the fingerprint similarity itself.
            total_pairs = len(items) * (len(items) - 1) // 2
            checked = 0
            pair_scores = {}
            self.events.put(("compare_init", total_pairs, len(files)))
            last_progress_at = time.monotonic()
            for i in range(len(items)):
                if self.cancel_event.is_set():
                    break
                for j in range(i + 1, len(items)):
                    if self.cancel_event.is_set():
                        break
                    a, b = items[i], items[j]
                    checked += 1
                    if a["hash"] != b["hash"]:
                        score = fingerprint_similarity(a["fp"], b["fp"])
                        if score >= threshold:
                            pair_scores[(i, j)] = score
                    if checked == total_pairs or (checked % 100 == 0 and time.monotonic() - last_progress_at >= 0.1):
                        self.events.put(("compare_progress", checked, total_pairs, len(files)))
                        last_progress_at = time.monotonic()
            if self.cancel_event.is_set():
                self.events.put(("done", [], items, len(files), len(items), None, True))
                return

            # Phase 2 (last): compare ID3 only for audio candidates. A tag
            # match by itself never creates a duplicate. LIVE and incomplete
            # or contradictory tags remain visible for manual verification.
            guarded_hashes = {item["hash"] for item in items if item_category(item)[0] != OTHER}
            hash_identities = {h: {tag_identity(items[index]) for index in indexes}
                               for h, indexes in by_hash.items()}
            review_evidence = {}
            total_tags = len(pair_scores) + sum(len(indexes)-1 for indexes in by_hash.values())
            self.events.put(("tag_compare_progress", 0, total_tags))
            tag_checked = 0
            for (i, j), score in pair_scores.items():
                if self.cancel_event.is_set():
                    self.events.put(("done", [], items, len(files), len(items), None, True))
                    return
                a, b = items[i], items[j]
                status = compare_tags(a, b)
                if a["hash"] in guarded_hashes or b["hash"] in guarded_hashes:
                    status = "live"
                elif len(hash_identities[a["hash"]]) != 1 or len(hash_identities[b["hash"]]) != 1:
                    status = "conflict"
                if status == "match":
                    union(i, j)
                else:
                    for index in (i, j):
                        if index not in review_evidence or score > review_evidence[index][0]:
                            review_evidence[index] = (score, status)
                tag_checked += 1
                if tag_checked % 100 == 0:
                    self.events.put(("tag_compare_progress", tag_checked, total_tags))

            groups = {}
            for index in range(len(items)):
                groups.setdefault(find(index), []).append(index)

            output = []
            for indexes in groups.values():
                if self.cancel_event.is_set():
                    self.events.put(("done", [], items, len(files), len(items), None, True))
                    return
                if len(indexes) < 2:
                    index = indexes[0]
                    if index in review_evidence:
                        score, status = review_evidence[index]
                        items[index]["duplicate_tag_status"] = status
                        output.append((items[index], "DO WERYFIKACJI — podobny odcisk audio", f"{score*100:.1f}%", False))
                    continue
                best_index = min(indexes, key=lambda index: (
                    -quality_key(items[index])[0], -quality_key(items[index])[1],
                    -quality_key(items[index])[2], str(items[index]["path"]).casefold()))
                best = items[best_index]
                for index in indexes:
                    item = items[index]
                    if index == best_index:
                        kind, score_text = "ORYGINAŁ — grupa duplikatów", "—"
                    elif item["hash"] == best["hash"]:
                        kind, score_text = "DUPLIKAT — identyczna zawartość audio", "100.0%"
                        item["duplicate_tag_status"] = compare_tags(item, best)
                        tag_checked += 1
                        if tag_checked % 100 == 0:
                            self.events.put(("tag_compare_progress", min(tag_checked, total_tags), total_tags))
                    else:
                        score = pair_scores.get((min(index, best_index), max(index, best_index)))
                        if score is None:
                            # A chain of similar tracks is not direct evidence
                            # of similarity to the selected original.
                            kind, score_text = "DO WERYFIKACJI — podobny odcisk audio", "—"
                            item["duplicate_tag_status"] = "indirect"
                        else:
                            kind, score_text = "DUPLIKAT — podobny utwór", f"{score*100:.1f}%"
                            item["duplicate_tag_status"] = compare_tags(item, best)
                    output.append((item, kind, score_text, index != best_index))
            self.events.put(("tag_compare_progress", total_tags, total_tags))

            self.events.put(("done", output, items, len(files), len(items), None, self.cancel_event.is_set()))
        except Exception as exc:
            self.events.put(("done", [], items, len(files), len(items), str(exc), self.cancel_event.is_set()))

    def _poll(self):
        try:
            for _ in range(100):
                msg = self.events.get_nowait()
                if msg[0] == "status":
                    self.status.set(msg[1])
                elif msg[0] == "progress_init":
                    total = msg[1]
                    self.progress.configure(maximum=max(total, 1), value=0)
                    self.scan_counts.set(f"Znalezione pliki: 0  |  Przeskanowane: 0/{total}")
                elif msg[0] == "file_progress":
                    raw_path = msg[1]
                    short_path = raw_path if len(raw_path) <= 15 else "…" + raw_path[-14:]
                    self.count_label.configure(text=f"{tr('Analiza w toku…')}  |  {short_path}")
                elif msg[0] == "file_scanned":
                    item = msg[1]
                    self.scanned_items.append(item)
                    if self.matches_filter(item, None):
                        self.insert_result(item, None, pending=True)
                    self.tree.yview_moveto(1.0)
                elif msg[0] == "progress":
                    _, stage, current, total = msg
                    self.progress.configure(mode="determinate", maximum=max(total, 1), value=current)
                    self.scan_counts.set(f"Znalezione pliki: {len(self.scanned_items)}  |  Przeskanowane: {current}/{total}")
                    self.status.set(f"{stage}…")
                    if current % 100 == 0 or current == total:
                        self.update_filter_labels()
                elif msg[0] == "compare_init":
                    _, total_pairs, scanned = msg
                    self.progress.configure(mode="determinate", maximum=max(total_pairs, 1), value=0)
                    self.scan_counts.set(f"Znalezione pliki: {len(self.scanned_items)}  |  Przeskanowane: {len(self.scanned_items)}/{scanned}")
                    self.status.set(tr("Porównywanie odcisków audio…"))
                elif msg[0] == "compare_progress":
                    _, current, total_pairs, scanned = msg
                    self.progress.configure(maximum=max(total_pairs, 1), value=current)
                    self.scan_counts.set(f"Znalezione pliki: {len(self.scanned_items)}  |  Przeskanowane: {len(self.scanned_items)}/{scanned}")
                    self.status.set(f"Porównywanie odcisków: {current}/{total_pairs} par")
                elif msg[0] == "tag_compare_progress":
                    _, current, total = msg
                    self.progress.configure(maximum=max(total, 1), value=current)
                    self.status.set(tr("Porównywanie tagów MP3: {current}/{total}").format(current=current, total=total))
                    self.count_label.configure(text=tr("Porównywanie tagów MP3…"))
                elif msg[0] == "playback_done":
                    if len(msg) > 2 and msg[2] is not self.playback_stop_event:
                        continue
                    self.play_btn.configure(state="normal", text="▶ " + tr("Odsłuch 15 s"))
                    self.stop_play_btn.configure(state="disabled")
                    self.status.set(msg[1])
                elif msg[0] == "file_metadata_updated":
                    pass  # Inventory is refreshed in one pass after the job.
                elif msg[0] == "file_renamed":
                    self.status.set(f"Zmieniono nazwę pliku: {Path(msg[2]).name}")
                elif msg[0] == "verify_progress":
                    _, current, total, found = msg
                    self.progress.configure(maximum=max(total, 1), value=current)
                    self.status.set(f"Weryfikacja LIVE: {current}/{total} · rozpoznano {found}")
                elif msg[0] == "concert_valid":
                    self.duplicate_scan_valid = msg[1]
                elif msg[0] == "clean_progress":
                    _, current, total, moved_count = msg
                    self.progress.configure(maximum=max(1, total), value=current)
                    self.status.set((tr("Grupuj — odczyt tagów: {n}/{total}") if moved_count is None else
                        tr("Grupuj — przenoszenie: {n}/{total} · przeniesiono {count}")).format(
                        n=current, total=total, count=moved_count))
                elif msg[0] == "clean_plan":
                    self.confirm_clean(msg[1], msg[2])
                elif msg[0] == "clean_done":
                    self.finish_clean(*msg[1:])
                elif msg[0] == "move_progress":
                    _, current, total, moved_count = msg
                    self.progress.configure(maximum=total, value=current)
                    self.status.set(f"Przenoszenie: {current}/{total} · przeniesiono {moved_count}")
                elif msg[0] == "move_done":
                    self.finish_move(msg[1], msg[2])
                elif msg[0] == "verify_done":
                    _, checked, found, errors, changed, fatal = msg
                    if changed:
                        self.results = []
                        self.duplicate_scan_valid = False
                        for item in self.scanned_items:
                            item.pop("duplicate_tag_status", None)
                    self.cache_items = {str(Path(item["path"]).resolve()): item for item in self.scanned_items if item.get("hash") and item.get("fp")}
                    self.tag_job_running = False
                    self.verify_btn.configure(state="normal", text="✓ " + tr("Sprawdź LIVE z audio"))
                    self.scan_btn.configure(state="normal")
                    self.progress.configure(value=0)
                    if fatal:
                        self._acoustid_key_rejected = fatal[0]
                        self.filter_name = "all"
                    self.render_inventory()
                    self.status.set(f"Weryfikacja LIVE: sprawdzono {checked}, dopasowania {found}, błędy {errors}.")
                    if fatal:
                        self.status.set(fatal[1])
                        messagebox.showwarning(APP_TITLE, fatal[1])
                elif msg[0] == "tags_progress":
                    _, current, total, updated = msg
                    self.progress.configure(maximum=max(total, 1), value=current)
                    self.status.set(f"{'Zmiana nazw' if self.tag_mode == 'rename' else 'Rozpoznawanie tagów'}: {current}/{total} · zmieniono {updated}")
                elif msg[0] == "tags_done":
                    _, updated, unmatched, errors, total, error_details, fatal = msg
                    self.tag_job_running = False
                    if updated or (not fatal and any(item_category(item)[0] != OTHER for item, _, _, _ in self.results)):
                        self.results = []
                        self.duplicate_scan_valid = False
                        for item in self.scanned_items:
                            item.pop("duplicate_tag_status", None)
                    self.cache_items = {str(Path(item["path"]).resolve()): item for item in self.scanned_items if item.get("hash") and item.get("fp")}
                    if fatal:
                        self._acoustid_key_rejected = fatal[0]
                        self.filter_name = "all"
                    self.render_inventory()
                    cancelled = self.tag_cancel.is_set() or bool(fatal)
                    self.tag_btn.configure(state="normal", text="◎ " + tr("Uzupełnij tagi z internetu"))
                    self.rename_btn.configure(state="normal", text="✎ " + tr("Zmień nazwę z tagu"))
                    self.scan_btn.configure(state="normal")
                    self.progress.configure(value=0)
                    self.status.set(f"{'Zatrzymano' if cancelled else 'Zakończono'}: {updated} zmienionych plików.")
                    summary = (
                        f"Sprawdzono: {total}\n"
                        f"Zmieniono: {updated}\n"
                        f"Brak pewnego dopasowania / bez zmian: {unmatched}\n"
                        f"Błędy: {errors}"
                    )
                    if fatal:
                        self.status.set(fatal[1])
                        summary = fatal[1] + "\n\n" + summary
                    if error_details:
                        log_path = logs_dir() / "tag_errors.log"
                        try:
                            log_path.parent.mkdir(parents=True, exist_ok=True)
                            log_path.write_text("\n".join(error_details), encoding="utf-8")
                            log_note = f"\n\nSzczegóły zapisano także w pliku:\n{log_path}"
                        except OSError:
                            log_note = ""
                        details = "\n".join(f"• {line}" for line in error_details[:8])
                        if len(error_details) > 8:
                            details += f"\n… oraz {len(error_details) - 8} kolejnych błędów."
                        messagebox.showwarning(APP_TITLE, summary + "\n\nSzczegóły błędów:\n" + details + log_note)
                    else:
                        messagebox.showinfo(APP_TITLE, summary)
                elif msg[0] == "done":
                    self.finish_scan(*msg[1:])
        except queue.Empty:
            pass
        except Exception as exc:
            # A UI callback error must not permanently stop the event queue.
            try:
                self.status.set(f"Błąd interfejsu: {exc}")
            except Exception:
                pass
        self.root.after(100, self._poll)

    def finish_scan(self, rows, inventory, total, ok, error, cancelled):
        self.progress.configure(value=0)
        self.scan_btn.configure(state="normal", text="▶ " + tr("Skanuj"))
        self.stop_btn.configure(state="disabled")
        self.concert_btn.configure(state="normal", text="♫ " + tr("Znajdź koncertowe"))
        self.is_scanning = False
        concert_only = self.scan_mode == "concerts"
        self.scan_mode = None
        interrupted = bool(cancelled or error)
        self.scan_incomplete = interrupted
        if interrupted:
            inventory = interrupted_inventory(self._scan_previous_items, self.scanned_items,
                                              inventory, self.inventory_folder, self.concert_destination.get())
            rows = []
            self.filter_name = "all"
            self.duplicate_scan_valid = False
        elif not concert_only:
            self.duplicate_scan_valid = True
        self._scan_previous_items = []
        self.results = rows
        self.scanned_items = inventory
        self.cache_items = {str(Path(item["path"]).resolve()): item for item in inventory
                            if item.get("hash") and item.get("fp") and item["fp"][1]}
        self.render_inventory(auto_select=not concert_only and not interrupted)
        if self.design == "dashboard":
            self.dashboard_status.set("ZATRZYMANO" if interrupted else "ZAKOŃCZONO")
            self.dashboard_results.set(str(len(inventory)))
        self.scan_counts.set(f"Znalezione pliki: {max(total, len(inventory))}  |  Przeskanowane: {ok}/{max(total, ok)}")
        if interrupted:
            self.status.set((tr("Wystąpił błąd podczas analizy.") if error else
                             tr("Skanowanie zatrzymane. Wyświetlono dotychczasowe wyniki."))
                            + f" ({len(inventory)})")
            if error:
                messagebox.showerror(APP_TITLE, error)
            return
        self.status.set(tr("Zakończono. Sprawdź wyniki przed przenoszeniem."))
        if concert_only:
            self.status.set(f"Koncertowe: {self.category_counts()[LIVE]} · Do weryfikacji: {self.category_counts()[REVIEW]}. Sprawdź wyniki przed przeniesieniem.")
        elif not rows:
            self.status.set(tr("Zakończono. Nie znaleziono dopasowań."))
        if total > 0 and not concert_only:
            if messagebox.askyesno(APP_TITLE,
                f"Skanowanie zakończone. Przeskanowano {ok} plików MP3.\n\nCzy wygenerować plik CSV z nazwą, lokalizacją, tagami MP3 i bitrate?"):
                self.export_csv()

    def _tree_font(self, style_name):
        import tkinter.font as tkfont
        return tkfont.Font(root=self.root, font=self.style.lookup(style_name, "font") or "TkDefaultFont")

    def _fit_tree_columns(self, force_column=None):
        """Keep readable fixed minima. Overflow uses the horizontal scrollbar."""
        body = self._tree_font("Treeview")
        heading = self._tree_font("Treeview.Heading")
        self._tree_body_font = body
        children = self.tree.get_children("")
        # Sample across the whole library, rather than only the first artist.
        step = max(1, (len(children) + 239) // 240)
        sample = list(children[::step])
        if children and children[-1] not in sample:
            sample.append(children[-1])
        values = [self.tree.item(iid, "values") for iid in sample]
        dpi = max(1.0, float(self.root.tk.call("tk", "scaling")) / (96 / 72))
        for index, (column, _, default, minimum, maximum) in enumerate(self.COLUMN_SPECS):
            if force_column and column != force_column:
                continue
            minimum_px = max(round(minimum * dpi), heading.measure(self.tree.heading(column, "text")) + 28)
            maximum_px = max(minimum_px, round(maximum * dpi))
            measured = max(minimum_px, heading.measure(self.tree.heading(column, "text")) + 28)
            if not values:
                measured = max(measured, round(default * dpi))
            for row in values:
                if index < len(row):
                    measured = max(measured, body.measure(str(row[index])) + 24)
            if force_column:
                self._manual_tree_widths.pop(column, None)
            width = self._manual_tree_widths.get(column, min(maximum_px, measured))
            # stretch=False is essential: Tk otherwise collapses the longest
            # text columns to their former 75px minimum on <Configure>.
            self.tree.column(column, width=max(minimum_px, width), minwidth=minimum_px, stretch=False)

    def _tree_press(self, event):
        self._hide_cell_tooltip()
        self._tree_resize_column = None
        if self.tree.identify_region(event.x, event.y) == "separator":
            number = self.tree.identify_column(event.x)
            if number.startswith("#") and number[1:].isdigit():
                index = int(number[1:]) - 1
                columns = self.tree["columns"]
                if 0 <= index < len(columns):
                    column = columns[index]
                    self._tree_resize_column = (column, self.tree.column(column, "width"))

    def _tree_release(self, _event):
        resize = self._tree_resize_column
        self._tree_resize_column = None
        if resize:
            column, old_width = resize
            def remember():
                new_width = self.tree.column(column, "width")
                if new_width != old_width:
                    self._manual_tree_widths[column] = new_width
            self.root.after_idle(remember)

    def _tree_double_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region == "separator":
            number = self.tree.identify_column(event.x)
            if number.startswith("#") and number[1:].isdigit():
                index = int(number[1:]) - 1
                if 0 <= index < len(self.tree["columns"]):
                    self._tree_resize_column = None
                    self._fit_tree_columns(self.tree["columns"][index])
            return "break"
        if region == "cell":
            self.open_location()

    def _hide_cell_tooltip(self, _event=None):
        if self._cell_tip_after is not None:
            self.root.after_cancel(self._cell_tip_after)
            self._cell_tip_after = None
        if self._cell_tip is not None:
            self._cell_tip.destroy()
            self._cell_tip = None
        self._cell_tip_target = None

    def _tree_motion(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            self._hide_cell_tooltip()
            return
        iid = self.tree.identify_row(event.y)
        number = self.tree.identify_column(event.x)
        if not iid or not number.startswith("#") or not number[1:].isdigit():
            self._hide_cell_tooltip()
            return
        index = int(number[1:]) - 1
        columns = self.tree["columns"]
        if not 0 <= index < len(columns) or columns[index] not in ("path", "tags"):
            self._hide_cell_tooltip()
            return
        column = columns[index]
        target = (iid, column)
        if self._cell_tip_target == target:
            return
        self._hide_cell_tooltip()
        value = self.tree.set(iid, column)
        bbox = self.tree.bbox(iid, column)
        if not value or not bbox:
            return
        x, _, width, _ = bbox
        visible_width = max(0, min(x + width, self.tree.winfo_width()) - max(x, 0))
        font = getattr(self, "_tree_body_font", None) or self._tree_font("Treeview")
        if font.measure(value) + 15 <= visible_width:
            return
        self._cell_tip_target = target
        self._cell_tip_after = self.root.after(500, lambda: self._show_cell_tooltip(iid, column))

    def _show_cell_tooltip(self, iid, column):
        self._cell_tip_after = None
        if self._cell_tip_target != (iid, column) or not self.tree.exists(iid):
            return
        value = self.tree.set(iid, column)
        if not value:
            return
        pointer_x, pointer_y = self.root.winfo_pointerxy()
        tip = tk.Toplevel(self.root)
        tip.withdraw()
        tip.overrideredirect(True)
        tip.attributes("-topmost", True)
        palette = self.PALETTES[self.theme_name]
        text = self.tree.heading(column, "text") + "\n" + value
        tk.Label(tip, text=text, justify="left", anchor="w", wraplength=min(720, max(240, self.root.winfo_screenwidth()-70)),
                 background=palette["surface"], foreground=palette["text"], relief="solid", borderwidth=1,
                 padx=10, pady=7, font=(UI_FONT, 10)).pack(fill="both", expand=True)
        tip.update_idletasks()
        x = max(0, min(pointer_x + 14, self.root.winfo_screenwidth() - tip.winfo_reqwidth() - 8))
        y = max(0, min(pointer_y + 20, self.root.winfo_screenheight() - tip.winfo_reqheight() - 8))
        tip.geometry(f"+{x}+{y}")
        self._cell_tip = tip
        tip.deiconify()

    def select_suggested_duplicates(self):
        """Select only duplicate copies; canonical originals are never selected."""
        if self.is_scanning or self.tag_job_running:
            return
        self.set_filter("duplicates")
        items = [iid for iid in self.tree.get_children("")
                 if "lower_quality" in self.tree.item(iid, "tags")]
        self.tree.selection_remove(self.tree.selection())
        if not items:
            self.status.set("Brak sugerowanych duplikatów do zaznaczenia.")
            return
        self.tree.selection_set(items)
        self.tree.focus(items[0])
        self.tree.see(items[0])
        selected_files = len({self.tree.item(i, "values")[4] for i in items})
        self.count_label.configure(
            text=f"Zaznaczono {len(items)} wyników · {selected_files} plików z duplikatami")
        self.status.set(f"Zaznaczono wyłącznie kopie: {selected_files} plików. Oryginały pozostają niezaznaczone.")

    def selected_paths(self):
        return list(dict.fromkeys(Path(self.tree.item(i, "values")[4]) for i in self.tree.selection()))

    def play_selected(self):
        if not self.stop_play_btn.instate(("disabled",)):
            self.stop_playback()
            return
        if winsound is None and not bundled_tool("ffplay"):
            messagebox.showerror(APP_TITLE, "Nie znaleziono ffplay (FFmpeg)." if LANGUAGE == "pl" else "ffplay (FFmpeg) was not found.")
            return
        paths = self.selected_paths()
        if not paths:
            messagebox.showinfo(APP_TITLE, tr("Zaznacz plik MP3 na liście wyników."))
            return
        path = paths[0]
        if not path.is_file():
            messagebox.showwarning(APP_TITLE, "Wybrany plik już nie istnieje.")
            return
        ffmpeg = bundled_tool("ffmpeg.exe") or bundled_tool("ffmpeg")
        if not ffmpeg:
            messagebox.showerror(APP_TITLE, "Nie znaleziono FFmpeg.")
            return
        self.stop_playback()
        self.playback_stop_event = threading.Event()
        stop_event = self.playback_stop_event
        self.play_btn.configure(state="normal", text="■ Zatrzymaj audio")
        self.stop_play_btn.configure(state="normal")
        self.status.set(f"Odtwarzanie próbki (maks. 15 s): {path.name}")
        threading.Thread(target=self._play_worker, args=(path, ffmpeg, stop_event),
                         daemon=True).start()

    def _play_worker(self, path, ffmpeg, stop_event):
        wav_path = None
        message = "Odsłuch zakończony."
        process = None
        try:
            if winsound is None:
                # Native Linux audio without a temporary WAV, respecting stop.
                with self.playback_lock:
                    if stop_event.is_set():
                        return
                    process = subprocess.Popen(
                        [bundled_tool("ffplay"), "-nodisp", "-autoexit", "-loglevel", "error",
                         "-t", "15", str(path)], stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=external_env())
                    self.playback_process = process
                while process.poll() is None:
                    if stop_event.wait(0.1):
                        process.terminate()
                        try:
                            process.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
                        break
                if stop_event.is_set():
                    message = "Odsłuch zatrzymany."
                elif process.returncode:
                    raise RuntimeError("ffplay: nie udało się odtworzyć próbki.")
                return
            fd, wav_path = tempfile.mkstemp(prefix="mp3df_preview_", suffix=".wav")
            os.close(fd)
            cmd = [ffmpeg, "-nostdin", "-y", "-v", "error", "-threads", "1",
                   "-i", str(path), "-t", "15", "-vn", "-ac", "2",
                   "-ar", "44100", "-sample_fmt", "s16", wav_path]
            process = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       env=external_env(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            with self.playback_lock:
                self.playback_process = process
            while process.poll() is None:
                if stop_event.wait(0.1):
                    process.terminate()
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                    message = "Odsłuch zatrzymany."
                    return
            if process.returncode != 0:
                raise RuntimeError("Nie udało się przygotować próbki audio.")
            if not stop_event.is_set():
                winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
                if stop_event.wait(15):
                    winsound.PlaySound(None, winsound.SND_PURGE)
                    message = "Odsłuch zatrzymany."
                else:
                    winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception as exc:
            message = f"Błąd odsłuchu: {exc}"
        finally:
            with self.playback_lock:
                if self.playback_process is process:
                    self.playback_process = None
            if wav_path and os.path.exists(wav_path):
                try:
                    os.remove(wav_path)
                except OSError:
                    pass
            self.events.put(("playback_done", message, stop_event))

    def stop_playback(self):
        self.playback_stop_event.set()
        with self.playback_lock:
            process = self.playback_process
        if process and process.poll() is None:
            try:
                process.terminate()
            except Exception:
                pass
        if winsound is not None:
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
        if hasattr(self, "stop_play_btn"):
            self.stop_play_btn.configure(state="disabled")
            self.play_btn.configure(state="normal", text="▶ " + tr("Odsłuch 15 s"))

    def open_location(self):
        paths = self.selected_paths()
        if not paths:
            messagebox.showinfo(APP_TITLE, tr("Zaznacz plik na liście wyników."))
            return
        path = paths[0]
        try:
            if sys.platform == "win32":
                os.startfile(path.parent)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path.parent)], env=external_env())
            else:
                subprocess.Popen(["xdg-open", str(path.parent)], env=external_env())
        except Exception as exc:
            messagebox.showerror(APP_TITLE, str(exc))

    def move_selected(self):
        if self.is_scanning or self.tag_job_running:
            return
        paths = self.selected_paths()
        if not paths:
            messagebox.showinfo(APP_TITLE, tr("Zaznacz pliki na liście."))
            return
        selected = set(paths)
        live_count = sum(Path(item["path"]) in selected and item_category(item)[0] != OTHER for item in self.scanned_items)
        extra = f"\nUwaga: {live_count} plików ma oznaczenie LIVE lub wymaga weryfikacji." if live_count else ""
        if not messagebox.askyesno(APP_TITLE, f"Przenieść {len(paths)} zaznaczonych plików do podfolderu „Duplikaty”?" + extra):
            return
        self.move_paths(paths, lambda path: path.parent / "Duplikaty")

    def import_csv(self):
        if self.is_scanning or self.tag_job_running:
            messagebox.showinfo(APP_TITLE, "Zatrzymaj bieżącą operację przed wczytaniem bazy CSV.")
            return
        source = filedialog.askopenfilename(
            title="Wczytaj bazę skanowania CSV",
            filetypes=[("Pliki CSV", "*.csv"), ("Wszystkie pliki", "*.*")],
            initialdir=str(Path(self.folder.get()).expanduser()) if Path(self.folder.get()).expanduser().is_dir() else str(Path.home()))
        if not source:
            return
        imported = []
        reusable = {}
        imported_results = []
        try:
            # Fingerprint values contain many commas, so Sniffer(sample) can
            # mistake those commas for the CSV column delimiter. Detect the
            # delimiter from the header only (the exported header has no commas).
            # Raise the standard 128 KiB field cap for long ID3/fingerprint fields.
            csv.field_size_limit(100 * 1024 * 1024)
            with open(source, "r", newline="", encoding="utf-8-sig") as f:
                header = f.readline()
                if not header:
                    raise ValueError("Plik CSV jest pusty.")
                delimiter_counts = {d: header.count(d) for d in (";", ",", "\t")}
                delimiter = max(delimiter_counts, key=delimiter_counts.get)
                if delimiter_counts[delimiter] == 0:
                    delimiter = ";"
                f.seek(0)
                reader = csv.DictReader(f, delimiter=delimiter)
                for row in reader:
                    raw_path = (row.get("_path") or "").strip()
                    if not raw_path:
                        directory = (row.get("Lokalizacja") or row.get("Location") or "").strip()
                        filename = (row.get("Nazwa") or row.get("File name") or "").strip()
                        raw_path = str(Path(directory) / filename) if directory and filename else ""
                    if not raw_path:
                        continue
                    path = Path(raw_path).expanduser()
                    tags = {}
                    try:
                        tags = json.loads(row.get("_tags_json") or "{}")
                    except (ValueError, TypeError):
                        pass
                    try:
                        size = int(row.get("_size_bytes") or 0)
                        mtime_ns = int(row.get("_mtime_ns") or 0)
                        bitrate = int(float(row.get("_bitrate") or 0))
                        sample_rate = int(float(row.get("_sample_rate") or 0))
                        duration = float(row.get("_duration") or 0)
                        audio_hash = (row.get("_audio_hash") or "").strip()
                        fp_text = (row.get("_fingerprint") or "").strip()
                        fingerprint = [int(v) for v in fp_text.split(",") if v.strip()]
                    except (ValueError, TypeError):
                        size, mtime_ns, bitrate, sample_rate, duration = 0, 0, 0, 0, 0.0
                        audio_hash, fingerprint = "", []
                    if not isinstance(tags, dict):
                        tags = {}
                    # Older CSVs lack concert comments; refresh from disk when possible.
                    if not row.get("_tags_json") and path.is_file():
                        fresh_tags = read_id3_tags(path)
                        if fresh_tags:
                            tags = fresh_tags
                    item = {"path": path, "size": size, "mtime_ns": mtime_ns,
                            "hash": audio_hash, "fp": (duration, fingerprint),
                            "tags": tags, "quality": {"bitrate": bitrate,
                            "sample_rate": sample_rate, "length": duration}}
                    try:
                        verification = json.loads(row.get("_verification_json") or "{}")
                        actual = path.stat()
                        if isinstance(verification, dict) and (actual.st_size, actual.st_mtime_ns) == (size, mtime_ns):
                            item["verification"] = verification
                    except (ValueError, TypeError, OSError):
                        pass
                    imported.append(item)
                    if audio_hash and fingerprint and size and mtime_ns:
                        reusable[str(path.resolve())] = item
                    duplicate_label = (row.get("Duplikat") or row.get("Duplicate") or "").strip()
                    explicit_kind = (row.get("_duplicate_kind") or "").strip()
                    status = (row.get("_duplicate_tag_status") or "").strip()
                    if explicit_kind:
                        if status or row.get("_duplicate_flag") == "1":
                            item["duplicate_tag_status"] = status if status in {"match","missing","conflict","live","indirect"} else "unverified"
                        # Stale files must not preserve a verified tag suggestion.
                        try:
                            actual = path.stat()
                            if (actual.st_size, actual.st_mtime_ns) != (size, mtime_ns):
                                item["duplicate_tag_status"] = "unverified"
                        except OSError:
                            item["duplicate_tag_status"] = "unverified"
                        imported_results.append((item, explicit_kind, row.get("_duplicate_score") or "—", row.get("_duplicate_flag") == "1"))
                        continue
                    if duplicate_label.startswith("TAK") or duplicate_label.upper().startswith("YES"):
                        item["duplicate_tag_status"] = "unverified"
                        kind = "Identyczna zawartość audio" if "identyczny" in duplicate_label.lower() or "identical" in duplicate_label.lower() else "Podobny utwór (z importowanego raportu)"
                        imported_results.append((item, kind, "100.0%" if kind == "Identyczna zawartość audio" else "", True))
        except Exception as exc:
            messagebox.showerror(APP_TITLE, f"Nie udało się wczytać CSV:\\n{exc}")
            return
        if not imported:
            messagebox.showwarning(APP_TITLE, "Plik CSV nie zawiera rozpoznawalnych wpisów biblioteki.")
            return
        self.cache_items = reusable
        self.scan_incomplete = False
        self.scanned_items = imported
        self.results = imported_results
        if any(item_category(item)[0] != OTHER for item in imported):
            # Legacy reports have no per-group provenance. Keep exact matches,
            # but re-evaluate approximate groups before suggesting deletions/moves.
            self.results = [row for row in imported_results if row[0].get("duplicate_tag_status") != "unverified" or "identyczna zawartość audio" in row[1].casefold()]
        self.duplicate_scan_valid = bool(reusable) and len(self.results) == len(imported_results)
        self.filter_name = "all"
        self.render_inventory(auto_select=True)
        if imported:
            try:
                common_folder = Path(os.path.commonpath([str(Path(item["path"]).resolve().parent) for item in imported]))
                if common_folder.is_dir():
                    self.folder.set(str(common_folder))
                    self.inventory_folder = common_folder
                    self.reset_concert_destination()
                    self.save_settings()
            except (ValueError, OSError):
                pass
        self._fit_tree_columns()
        self.update_filter_labels()
        valid_paths = sum(1 for item in imported if item["path"].is_file())
        self.scan_counts.set(f"Baza CSV: {len(imported)}  |  Pliki dostępne: {valid_paths}")
        old_format = len(reusable) == 0
        self.status.set(
            f"Wczytano {len(imported)} rekordów. Ponownie użyję danych {len(reusable)} niezmienionych plików."
            if not old_format else
            f"Wczytano {len(imported)} rekordów ze starszego CSV. Brak odcisków audio — pliki trzeba przeskanować.")
        if old_format:
            messagebox.showinfo(APP_TITLE,
                "To starszy format CSV bez odcisków audio. Dane opisowe zostały wczytane, ale przy następnym skanowaniu pliki będą analizowane ponownie.")
        else:
            messagebox.showinfo(APP_TITLE,
                f"Wczytano {len(imported)} plików.\\nDane audio można ponownie wykorzystać dla {len(reusable)} plików, jeśli ich rozmiar i data modyfikacji się nie zmieniły.")

    def export_csv(self):
        if self.is_scanning or self.tag_job_running:
            return
        if not self.scanned_items:
            messagebox.showinfo(APP_TITLE, tr("Brak zeskanowanych plików MP3 do eksportu."))
            return
        scan_folder = Path(self.folder.get()).expanduser()
        initial_dir = scan_folder if scan_folder.is_dir() else Path.home()
        dest = filedialog.asksaveasfilename(defaultextension=".csv",
            filetypes=[("CSV", "*.csv")], initialdir=str(initial_dir),
            initialfile="biblioteka_mp3.csv", title="Zapisz raport CSV")
        if not dest:
            return
        tag_names = {
            "TIT2": tr("Tytuł"), "TPE1": tr("Wykonawca"), "TALB": tr("Album"),
            "TRCK": tr("Numer utworu"), "TDRC": tr("Rok"), "TCON": tr("Gatunek")
        }
        duplicate_types = {}
        duplicate_rows = {str(item["path"]): (kind, score, is_duplicate) for item, kind, score, is_duplicate in self.results}
        for item, kind, score, is_duplicate in self.results:
            if not self.is_suggested(item, kind, is_duplicate):
                continue
            key = str(item["path"])
            value = "TAK — identyczny" if "identyczna zawartość audio" in kind.lower() else "TAK — podobny"
            if duplicate_types.get(key) != "TAK — identyczny":
                duplicate_types[key] = value
        with open(dest, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow([tr("Nazwa"), tr("Lokalizacja"), tr("Tagi MP3"), tr("Bitrate (kb/s)"),
                             tr("Duplikat"), "_path", "_size_bytes", "_mtime_ns", "_audio_hash",
                             "_duration", "_fingerprint", "_bitrate", "_sample_rate", "_tags_json",
                             tr("Koncertowe"), tr("TAG ↔ AUDIO"), "_verification_json", tr("PORÓWNANIE TAGÓW"),
                             "_duplicate_tag_status", "_duplicate_kind", "_duplicate_score", "_duplicate_flag"])
            for item in sorted(self.scanned_items, key=lambda x: str(x["path"]).casefold()):
                path = Path(item["path"])
                size = item.get("size", 0)
                mtime_ns = item.get("mtime_ns", 0)
                tags = item.get("tags", {})
                tag_text = " | ".join(
                    f"{tag_names[key]}: {tags[key]}" for key in tag_names if tags.get(key)
                )
                quality = item.get("quality", {})
                bitrate = quality.get("bitrate", 0)
                fp = item.get("fp", (0, []))
                kind, score, duplicate = duplicate_rows.get(str(path), ("", "", False))
                writer.writerow([path.name, str(path.parent), tag_text,
                    f"{bitrate / 1000:.0f}" if bitrate else "",
                    duplicate_types.get(str(path), "Nie"), str(path), size, mtime_ns,
                    item.get("hash", ""), fp[0] if fp else 0,
                    ",".join(str(v) for v in (fp[1] if fp and len(fp) > 1 else [])),
                    bitrate, quality.get("sample_rate", 0), json.dumps(tags, ensure_ascii=False),
                    self.version_text(item), self.verification_text(item), json.dumps(item.get("verification", {}), ensure_ascii=False),
                    self.duplicate_tag_text(item), item.get("duplicate_tag_status", ""), kind, score, int(duplicate)])
        messagebox.showinfo(APP_TITLE,
            f"Zapisano bazę CSV. Liczba plików: {len(self.scanned_items)}. Plik zawiera też dane do pominięcia ponownej analizy niezmienionych nagrań.")


def create_root():
    # The X11 WM_CLASS must match StartupWMClass in our desktop entry;
    # otherwise GNOME/Zorin groups the window under generic Tk.
    root = tk.Tk(baseName="mp3-duplicate-finder", className=APP_WM_CLASS)
    root.title(APP_TITLE)
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    source_icons = Path(__file__).resolve().parent.parent / "packaging" / "linux" / "icons"
    icons = []
    for size in (256, 48):
        for path in (base / f"{size}.png", source_icons / f"{size}.png"):
            if path.is_file():
                try:
                    icons.append(tk.PhotoImage(master=root, file=str(path)))
                    break
                except tk.TclError:
                    pass
    if icons:
        root.iconphoto(True, *icons)
        root._app_icons = icons
    return root


def main():
    root = create_root()
    app = App(root)
    def close():
        app.cancel_event.set()
        app.tag_cancel.set()
        app.stop_playback()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", close)
    root.mainloop()


if __name__ == "__main__":
    if "--check-acoustid-key" in sys.argv:
        try:
            key = configured_acoustid_key()
            check_acoustid_key(key)
            print(tr("Klucz AcoustID zaakceptowany."))
        except (OSError, RuntimeError, ValueError, urllib.error.URLError) as exc:
            print(str(exc), file=sys.stderr)
            sys.exit(1)
        sys.exit(0)
    if "--set-acoustid-key" in sys.argv:
        import getpass
        try:
            save_acoustid_key(getpass.getpass("AcoustID API key: "))
        except (OSError, ValueError, EOFError, KeyboardInterrupt) as exc:
            print("AcoustID: " + str(exc), file=sys.stderr)
            sys.exit(1)
        print(tr("Klucz AcoustID zapisano lokalnie."))
        sys.exit(0)
    try:
        if "--self-test" in sys.argv:
            assert _native_similarity is not None, "C++ core not loaded"
            assert fingerprint_similarity((100, [0]*32), (100, [0]*32)) == 1.0
            assert bundled_tool("ffmpeg") and bundled_tool("fpcalc")
            if sys.platform.startswith("linux"):
                assert bundled_tool("ffplay")
            if len(sys.argv) > sys.argv.index("--self-test") + 1:
                file = Path(sys.argv[sys.argv.index("--self-test") + 1])
                assert decode_audio(file, bundled_tool("ffmpeg"), threading.Event())
                signature = chromaprint_signature(file, bundled_tool("fpcalc"), threading.Event())
                assert signature[1] and read_id3_tags(file).get("TPE1") == "Kondar Test"
            root = create_root()
            assert root.winfo_class().casefold() == APP_WM_CLASS.casefold(), root.winfo_class()
            if sys.platform.startswith("linux"):
                assert len(root._app_icons) == 2, "Application icons missing"
            app = App(root)
            root.update()
            root.destroy()
            print("MP3 Duplicate Finder", APP_VERSION, "C++/audio/UI self-test OK")
        else:
            main()
    except Exception as exc:
        if "--self-test" in sys.argv:
            raise
        import traceback
        error_text = traceback.format_exc()
        try:
            log_dir = logs_dir()
            log_dir.mkdir(parents=True, exist_ok=True)
            (log_dir / "startup_error.log").write_text(error_text, encoding="utf-8")
        except Exception:
            pass
        try:
            fallback = create_root()
            fallback.withdraw()
            messagebox.showerror(
                APP_TITLE,
                "Nie udało się uruchomić aplikacji. Szczegóły zapisano w pliku:\n"
                + str(logs_dir() / "startup_error.log")
                + "\n\n" + str(exc)
            )
            fallback.destroy()
        except Exception:
            pass
        raise
