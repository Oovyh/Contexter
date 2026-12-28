"""Reveal a verified archive using the Windows Shell's selection API."""

import ctypes
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices


def reveal(path):
    if not path.is_file():
        return False
    if sys.platform == "win32":
        shell = ctypes.windll.shell32
        pidl = ctypes.c_void_p()
        if shell.SHParseDisplayName(str(path), None, ctypes.byref(pidl), 0, None) == 0:
            try:
                # A zero child count selects the item in its parent folder.
                if shell.SHOpenFolderAndSelectItems(pidl, 0, None, 0) == 0:
                    return True
            finally:
                ctypes.windll.ole32.CoTaskMemFree(pidl)
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))


def clipboard_text(text):
    """Recover CRLF stripped by Qt only for a matching Windows text paste."""
    if sys.platform != "win32" or "\n" not in text or "\r" in text:
        return text
    user = ctypes.WinDLL("user32")
    kernel = ctypes.WinDLL("kernel32")
    user.GetClipboardData.restype = ctypes.c_void_p
    kernel.GlobalLock.restype = ctypes.c_void_p
    kernel.GlobalSize.restype = ctypes.c_size_t
    if not user.OpenClipboard(None):
        return text
    try:
        handle = ctypes.c_void_p(user.GetClipboardData(13))  # CF_UNICODETEXT
        if not handle:
            return text
        pointer = kernel.GlobalLock(handle)
        if not pointer:
            return text
        try:
            # Bound reads by both the allocation and the largest matching UTF-16 representation.
            length = min(kernel.GlobalSize(handle), 4 * len(text) + 2)
            raw = (
                ctypes.string_at(pointer, length)
                .decode("utf-16-le", "replace")
                .split("\0", 1)[0]
            )
            return raw if raw.replace("\r\n", "\n") == text else text
        finally:
            kernel.GlobalUnlock(handle)
    finally:
        user.CloseClipboard()
