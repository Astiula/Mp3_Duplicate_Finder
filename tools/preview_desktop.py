"""Render the existing Tk desktop application on Windows with demo data."""
import base64
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
from unittest.mock import patch

from PIL import Image, ImageGrab, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source"))
import mp3_duplikaty as app


def set_preview_display():
    """Request a supported temporary display mode, never change the registry."""
    class ModeUnion(ctypes.Union):
        _fields_ = [("display", ctypes.c_byte * 16)]
    class DevMode(ctypes.Structure):
        _anonymous_ = ("union",)
        _fields_ = [
            ("dmDeviceName", wintypes.WCHAR * 32),
            ("dmSpecVersion", wintypes.WORD), ("dmDriverVersion", wintypes.WORD),
            ("dmSize", wintypes.WORD), ("dmDriverExtra", wintypes.WORD),
            ("dmFields", wintypes.DWORD), ("union", ModeUnion),
            ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short),
            ("dmYResolution", ctypes.c_short), ("dmTTOption", ctypes.c_short),
            ("dmCollate", ctypes.c_short), ("dmFormName", wintypes.WCHAR * 32),
            ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
            ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD),
            ("dmDisplayFlags", wintypes.DWORD), ("dmDisplayFrequency", wintypes.DWORD),
            ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
            ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD),
            ("dmReserved1", wintypes.DWORD), ("dmReserved2", wintypes.DWORD),
            ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD)]
    user32 = ctypes.windll.user32
    user32.EnumDisplaySettingsW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DevMode)]
    user32.EnumDisplaySettingsW.restype = wintypes.BOOL
    user32.ChangeDisplaySettingsW.argtypes = [ctypes.POINTER(DevMode), wintypes.DWORD]
    user32.ChangeDisplaySettingsW.restype = wintypes.LONG
    available = []
    for index in range(512):
        mode = DevMode()
        mode.dmSize = ctypes.sizeof(mode)
        if not user32.EnumDisplaySettingsW(None, index, ctypes.byref(mode)):
            break
        if mode.dmPelsWidth >= 1480 and mode.dmPelsHeight >= 940 and mode.dmBitsPerPel >= 24:
            available.append(mode)
    print("Suitable display modes:", [(m.dmPelsWidth, m.dmPelsHeight) for m in available[:12]], flush=True)
    for mode in sorted(available, key=lambda x: x.dmPelsWidth * x.dmPelsHeight):
        mode.dmFields = 0x00080000 | 0x00100000 | 0x00040000
        if user32.ChangeDisplaySettingsW(ctypes.byref(mode), 2) == 0:
            result = user32.ChangeDisplaySettingsW(ctypes.byref(mode), 0)
            print("Temporary display mode result:", result, flush=True)
            if result == 0:
                time.sleep(.5)
                return


def capture(root):
    root.deiconify()
    root.lift()
    root.update_idletasks()
    root.update()
    time.sleep(.35)
    root.update()
    user32 = ctypes.windll.user32
    user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetAncestor.restype = wintypes.HWND
    hwnd = user32.GetAncestor(root.winfo_id(), 2) or root.winfo_id()
    # Pillow's window capture uses Windows native PrintWindow rather than
    # taking a picture of a mockup. A screen crop is only a fallback.
    rect = wintypes.RECT()
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    try:
        image = ImageGrab.grab(window=hwnd).convert("RGB")
        if min(image.size) < 500 or max(ImageStat.Stat(image).stddev) < 15:
            raise RuntimeError("Blank window capture")
        return image
    except Exception as exc:
        print("Pillow window grab fallback:", exc, flush=True)
    # Native PrintWindow with PW_RENDERFULLCONTENT handles off-screen windows.
    gdi32 = ctypes.windll.gdi32
    width, height = rect.right - rect.left, rect.bottom - rect.top
    user32.GetWindowDC.argtypes = [wintypes.HWND]
    user32.GetWindowDC.restype = wintypes.HDC
    dc = user32.GetWindowDC(hwnd)
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    mem = gdi32.CreateCompatibleDC(dc)
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    bitmap = gdi32.CreateCompatibleBitmap(dc, width, height)
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HANDLE]
    gdi32.SelectObject.restype = wintypes.HANDLE
    old = gdi32.SelectObject(mem, bitmap)
    class BitmapInfoHeader(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                    ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]
    info = BitmapInfoHeader()
    info.biSize = ctypes.sizeof(info)
    info.biWidth, info.biHeight = width, -height
    info.biPlanes, info.biBitCount = 1, 32
    try:
        user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
        user32.PrintWindow.restype = wintypes.BOOL
        if not user32.PrintWindow(hwnd, mem, 2):
            raise RuntimeError("PrintWindow failed")
        gdi32.SelectObject(mem, old)
        buf = ctypes.create_string_buffer(width * height * 4)
        gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                                  ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
        gdi32.GetDIBits.restype = ctypes.c_int
        if not gdi32.GetDIBits(mem, bitmap, 0, height, buf, ctypes.byref(info), 0):
            raise RuntimeError("GetDIBits failed")
        image = Image.frombytes("RGB", (width, height), buf.raw, "raw", "BGRX")
        if max(ImageStat.Stat(image).stddev) < 15:
            raise RuntimeError("Blank PrintWindow image")
        return image
    except Exception:
        image = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom), all_screens=True).convert("RGB")
        if max(ImageStat.Stat(image).stddev) < 15:
            raise RuntimeError("All native screen capture methods returned blank output")
        return image
    finally:
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject.argtypes = [wintypes.HANDLE]
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC.argtypes = [wintypes.HDC]
        gdi32.DeleteDC(mem)
        user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        user32.ReleaseDC(hwnd, dc)


def fixture(ui):
    # These are display fixtures, not a scan of anyone's music library.
    ui.folder.set(r"D:\Muzyka")
    ui.concert_destination.set(r"D:\Muzyka\Koncertowe")
    items, rows = [], []
    def add(artist, title, filename, bitrate=320, kind=None, score="—", duplicate=False,
            tag_status=None, album="", verification=None):
        data = {"path": Path(r"D:\Muzyka") / artist / filename, "hash": f"demo-{len(items)}",
                "fp": (240, [1]), "size": 240*bitrate*125, "mtime_ns": 0,
                "quality": {"bitrate": bitrate*1000, "sample_rate":44100},
                "tags": {"TIT2":title, "TPE1":artist, "TALB":album}}
        if tag_status:
            data["duplicate_tag_status"] = tag_status
        if verification:
            data["verification"] = verification
        items.append(data)
        if kind:
            rows.append((data, kind, score, duplicate))
    add("ABBA", "Mamma Mia", "Mamma Mia.mp3", kind="ORYGINAŁ — grupa duplikatów", album="ABBA")
    add("ABBA", "Mamma Mia", "Mamma Mia (kopia).mp3", 128, "DUPLIKAT — identyczna zawartość audio", "100.0%", True, "match", "ABBA")
    add("ABBA", "Dancing Queen", "Dancing Queen.mp3", album="Arrival")
    add("Depeche Mode", "Enjoy the Silence", "Enjoy the Silence.mp3", album="Violator")
    add("Depeche Mode", "Enjoy the Silence", "Enjoy the Silence (2).mp3", 192, "DUPLIKAT — podobny utwór", "96.8%", True, "match", "Violator")
    add("Depeche Mode", "Enjoy the Silence (Live)", "Enjoy the Silence (Live).mp3", 256, "DO WERYFIKACJI — podobny odcisk audio", "85.4%", False, "live", "Live in Berlin",
        {"status":"match","title":"Enjoy the Silence (Live)","artist":"Depeche Mode","live":"live"})
    add("Kult", "Arahja", "Arahja.mp3", album="Spokojnie")
    add("Kult", "Arahja (Live)", "Arahja (Live).mp3", 256, album="Na żywo")
    add("Kult", "Polska", "Polska.mp3", album="Posłuchaj to do ciebie")
    add("Pink Floyd", "Time", "Time.mp3", album="The Dark Side of the Moon")
    add("Pink Floyd", "Money", "Money.mp3", album="The Dark Side of the Moon")
    add("Queen", "Radio Ga Ga", "Radio Ga Ga.mp3", kind="DO WERYFIKACJI — podobny odcisk audio", score="88.2%", tag_status="conflict", album="The Works")
    add("Queen", "Bohemian Rhapsody", "Bohemian Rhapsody.mp3", album="A Night at the Opera")
    add("Queen", "We Will Rock You (Live)", "We Will Rock You (Live).mp3", album="Live at Wembley")
    ui.scanned_items = items
    ui.results = rows
    ui.duplicate_scan_valid = True
    ui.render_inventory(auto_select=True)
    ui.scan_counts.set(f"Znalezione pliki: {len(items)}  |  Przeskanowane: {len(items)}/{len(items)}")
    ui.status.set("Zakończono. Sprawdź wyniki przed przenoszeniem.")


def main():
    out = Path("desktop-preview")
    out.mkdir(exist_ok=True)
    app.LANGUAGE = "pl"
    try:
        set_preview_display()
    except Exception as exc:
        print("Temporary display mode unavailable:", exc, flush=True)
    with tempfile.TemporaryDirectory() as temp, patch.object(app, "settings_path", return_value=Path(temp) / "settings.json"):
        root = tk.Tk()
        ui = app.App(root)
        # Always fit within the actually available Windows display;
        # avoid capturing unpainted portions of an offscreen Tk window.
        width = min(1440, root.winfo_screenwidth() - 24)
        height = min(900, root.winfo_screenheight() - 100)
        width = max(980, width)
        height = max(620, height)
        root.geometry(f"{width}x{height}+0+0")
        root.update_idletasks()
        root.update()
        print(f"Native window: {root.winfo_width()}x{root.winfo_height()}, display: {root.winfo_screenwidth()}x{root.winfo_screenheight()}", flush=True)
        fixture(ui)
        for theme, filename in [
            ("light", "MP3_Duplicate_Finder_1.5.12_jasny.png"),
            ("dark", "MP3_Duplicate_Finder_1.5.12_ciemny.png")
        ]:
            ui.theme_name = theme
            ui.apply_theme()
            root.update_idletasks()
            ui.render_inventory(auto_select=True)
            ui.tree.xview_moveto(0)
            image = capture(root)
            path = out / filename
            image.save(path, optimize=True)
            print(f"Captured {filename}: {image.size}; {path.stat().st_size} bytes", flush=True)
            # Transferable log lines permit verification even if binary
            # artifact retrieval is unavailable. No personal data in fixtures.
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            for idx in range(0, len(encoded), 12000):
                print(f"PREVIEW_{theme.upper()}_{idx//12000:04d}={encoded[idx:idx+12000]}", flush=True)
        root.destroy()


if __name__ == "__main__":
    main()
