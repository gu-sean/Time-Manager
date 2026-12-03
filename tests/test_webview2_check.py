"""WebView2 런타임이 없으면 빈 창 대신 안내 (time_manager/webview2.py)."""
from time_manager import webview2


def reader(values):
    def read(hive, path):
        for (want_hive, fragment), value in values.items():
            if hive == want_hive and fragment in path:
                return value
        raise OSError("not found")
    return read


def test_found_in_any_of_the_usual_places():
    machine = reader({("HKEY_LOCAL_MACHINE", r"WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226"): "131.0.2903.70"})
    user = reader({("HKEY_CURRENT_USER", r"EdgeUpdate\Clients\{F3017226"): "130.0.1.0"})
    assert webview2.runtime_version(machine) == "131.0.2903.70"
    assert webview2.runtime_version(user) == "130.0.1.0"


def test_missing_or_an_empty_placeholder_counts_as_missing():
    assert webview2.runtime_version(reader({})) is None
    assert webview2.runtime_version(reader({("HKEY_LOCAL_MACHINE", "{F3017226"): "0.0.0.0"})) is None


def test_missing_runtime_stops_before_opening_a_blank_window(monkeypatch):
    monkeypatch.setattr(webview2.sys, "platform", "win32")
    monkeypatch.setattr(webview2, "runtime_version", lambda: None)
    shown = []
    import ctypes

    class FakeUser32:
        def MessageBoxW(self, owner, text, title, flags):
            shown.append(text)
            return 2  # 취소

    monkeypatch.setattr(ctypes, "windll", type("W", (), {"user32": FakeUser32()})(), raising=False)
    assert webview2.ensure_available() is False
    assert "WebView2" in shown[0] and "다시 실행" in shown[0]
