"""앱 창이 앱 화면 밖으로 이동하지 않게: 다른 페이지가 앱 기능(js_api)을 쓰지 못하도록."""
from pathlib import Path

from time_manager.navigation_guard import is_allowed

APP = Path(r"C:\Program Files\TimeManager\_internal\webui\dist")
PREFIX = APP.as_uri() + "/"


def test_the_app_screen_is_allowed_however_its_address_is_written():
    assert is_allowed((APP / "index.html").as_uri(), PREFIX)
    assert is_allowed("file:///C:/Program Files/TimeManager/_internal/webui/dist/index.html#/", PREFIX)
    assert is_allowed("file:///c:/program%20files/timemanager/_internal/webui/dist/assets/a.js", PREFIX)
    korean = Path(r"C:\Users\홍길동\설치 폴더\webui\dist")
    assert is_allowed((korean / "index.html").as_uri(), korean.as_uri() + "/")
    assert is_allowed("about:blank", PREFIX)


def test_anything_else_is_blocked():
    for uri in (
        "https://example.com/",
        "http://127.0.0.1:8000/",
        "file:///C:/Users/me/Downloads/page.html",
        "file:///C:/Program%20Files/TimeManager/_internal/webui/dist-evil/index.html",
        "data:text/html,<script>1</script>",
        "javascript:alert(1)",
        "file:///C:/Program%20Files/TimeManager/_internal/webui/dist/../../../../Users/me/page.html",
        "file:///C:/Program%20Files/TimeManager/_internal/webui/dist/%2E%2E/%2E%2E/page.html",
    ):
        assert not is_allowed(uri, PREFIX), uri


def test_the_window_installs_the_guard_before_it_is_shown():
    source = (Path(__file__).resolve().parents[1] / "time_manager" / "webapp.py").read_text(encoding="utf-8")
    assert "window.events.before_show += lambda: guard_navigation(window, app_prefix)" in source
    guard = (Path(__file__).resolve().parents[1] / "time_manager" / "navigation_guard.py").read_text(encoding="utf-8")
    assert "control.AllowExternalDrop = False" in guard and "args.Cancel = True" in guard
