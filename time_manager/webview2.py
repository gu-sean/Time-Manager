"""화면을 그리는 Microsoft Edge WebView2 런타임이 있는지 확인.

- 없으면 pywebview 가 오래된 IE 엔진(MSHTML)으로 몰래 바꿈 → 이 앱의 화면은 그 엔진에서 동작하지 않아 빈 창이 됨
- Windows 11 과 대부분의 Windows 10 에는 기본으로 있음. 없으면 쉬운 말로 알리고 설치 페이지를 엶
"""
from __future__ import annotations

import logging
import sys
import webbrowser
from typing import Callable

from time_manager.paths import DISPLAY_NAME

_log = logging.getLogger(__name__)
DOWNLOAD_PAGE = "https://developer.microsoft.com/microsoft-edge/webview2/"
# 정식판·베타·개발·카나리 (pywebview 가 확인하는 것과 같은 목록)
_CLIENT_KEYS = (
    "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
    "{2CD8A007-E189-409D-A2C8-9AF4EF3C72AA}",
    "{0D50BFEC-CD6A-4F9A-964C-C7416E3ACB10}",
    "{65C35B14-6C1D-4122-AC46-7148CC9D6497}",
)
_LOCATIONS = (
    ("HKEY_LOCAL_MACHINE", r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients"),
    ("HKEY_LOCAL_MACHINE", r"SOFTWARE\Microsoft\EdgeUpdate\Clients"),
    ("HKEY_CURRENT_USER", r"SOFTWARE\Microsoft\EdgeUpdate\Clients"),
)
MESSAGE = (
    "앱 화면을 표시하는 'Microsoft Edge WebView2 런타임'이 이 PC에 없어요.\n\n"
    f"'확인'을 누르면 설치 페이지를 열어요. 설치한 뒤 {DISPLAY_NAME}를 다시 실행하세요."
)


def _read_registry(hive: str, path: str) -> str:
    import winreg

    with winreg.OpenKey(getattr(winreg, hive), path) as key:
        value, _ = winreg.QueryValueEx(key, "pv")
    return str(value)


def runtime_version(read: Callable[[str, str], str] = _read_registry) -> str | None:
    """설치된 WebView2 런타임 버전. 없으면 None."""
    for hive, base in _LOCATIONS:
        for client in _CLIENT_KEYS:
            try:
                version = read(hive, rf"{base}\{client}").strip()
            except OSError:
                continue
            if version and version != "0.0.0.0":
                return version
    return None


def ensure_available() -> bool:
    """있으면 True. 없으면 알리고(원하면 설치 페이지를 열고) False → 앱은 창을 열지 않고 끝냄."""
    if not sys.platform.startswith("win"):
        return True
    try:
        version = runtime_version()
    except Exception:  # 확인 자체가 실패하면 막지 않음: 대부분의 PC 에는 있음
        _log.exception("could not check the WebView2 runtime")
        return True
    if version:
        _log.info("WebView2 runtime %s", version)
        return True
    _log.error("WebView2 runtime is missing")
    try:
        import ctypes

        answer = ctypes.windll.user32.MessageBoxW(None, MESSAGE, DISPLAY_NAME, 0x01 | 0x30)  # 확인/취소, 경고
        if answer == 1:
            webbrowser.open(DOWNLOAD_PAGE)
    except Exception:
        _log.exception("could not tell about the missing WebView2 runtime")
    return False
