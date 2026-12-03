"""앱 창이 앱 화면 밖으로 이동하지 않게 막음.

- pywebview 는 창에 불러온 모든 페이지에 앱 기능(js_api)을 넣음
  → 창이 다른 페이지로 이동하면 그 페이지가 기록을 읽고 지우고 설정을 바꿀 수 있음
- WebView2 는 창에 링크·파일을 끌어다 놓으면 그 주소로 이동함 → 끌어다 놓기를 끄고, 이동은 앱 화면 안에서만 허용
- 웹 주소는 창 안에서 열지 않고 기본 브라우저로 넘김
"""
from __future__ import annotations

import logging
import webbrowser
from typing import Any
from urllib.parse import unquote

_log = logging.getLogger(__name__)
_WEB_SCHEMES = ("http://", "https://")


def _comparable(uri: str) -> str:
    # 같은 주소라도 %20·%ED… 처럼 인코딩되거나 대소문자가 다를 수 있음 (예: Program Files, 한글 폴더)
    return unquote(uri).replace("\\", "/").casefold()


def is_allowed(uri: str, app_prefix: str) -> bool:
    """앱 화면(빌드 폴더의 파일)과 빈 페이지만 창 안에서 열 수 있음."""
    if uri == "about:blank":
        return True
    target = _comparable(uri)
    # "dist/../../다른파일" 처럼 앱 폴더로 시작해 밖을 가리키는 주소도 막음
    return "/.." not in target and target.startswith(_comparable(app_prefix))


def guard(window: Any, app_prefix: str) -> None:
    """네이티브 창이 만들어진 뒤 (before_show) 호출. 실패해도 앱은 계속 실행."""
    try:
        control = window.native.webview
    except Exception:
        _log.exception("could not reach the web view to guard navigation")
        return
    try:
        control.AllowExternalDrop = False
    except Exception:
        _log.warning("could not turn off drag-and-drop navigation (older WebView2)")

    def on_navigation_starting(_sender: Any, args: Any) -> None:
        try:
            uri = str(args.Uri)
            if is_allowed(uri, app_prefix):
                return
            args.Cancel = True
            _log.warning("blocked navigation away from the app")
            if uri.lower().startswith(_WEB_SCHEMES):
                webbrowser.open(uri)
        except Exception:
            _log.exception("navigation guard failed; blocking the navigation")
            try:
                args.Cancel = True  # 확인하지 못한 이동은 막음
            except Exception:
                pass

    control.NavigationStarting += on_navigation_starting
