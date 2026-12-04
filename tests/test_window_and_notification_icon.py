"""창 크기를 화면에 맞추기, 알림 아이콘 등록."""

import sys
import uuid
from pathlib import Path

import pytest

from time_manager import window_size
from time_manager.notifications import APP_ID, register_app_identity

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("work_area,size,minimum", [
    (None, (1040, 700), (760, 560)),                 # 알 수 없음: 기본값
    ((1920, 1032), (1040, 700), (760, 560)),         # 1920x1080 100%
    ((1280, 672), (1040, 656), (760, 560)),          # 1920x1080 150%: 작업 표시줄 위까지
    ((1093, 566), (1040, 550), (760, 550)),          # 1366x768 125%: 최소 크기도 줄임
    ((700, 450), (684, 434), (684, 434)),
    ((500, 300), (640, 420), (640, 420)),            # 더 줄이지 않음
])
def test_the_window_fits_the_work_area(work_area, size, minimum):
    assert window_size.fit(work_area) == (size, minimum)


@pytest.mark.skipif(not sys.platform.startswith("win"), reason="Windows only")
def test_the_work_area_of_this_screen_is_read():
    width, height = window_size.work_area()
    assert width > 300 and height > 200


@pytest.mark.skipif(not sys.platform.startswith("win"), reason="Windows only")
def test_notifications_get_the_app_icon(tmp_path):
    import winreg

    app_id = f"TimeManager-test-{uuid.uuid4().hex[:8]}"
    key_path = f"Software\\Classes\\AppUserModelId\\{app_id}"
    icon = ROOT / "assets" / "tray.png"
    try:
        assert register_app_identity(icon, tmp_path, app_id, "시간 관리 매니저")
        assert register_app_identity(icon, tmp_path, app_id, "시간 관리 매니저")  # 다시 해도 같음
        copied = tmp_path / "notification-icon.png"
        assert copied.read_bytes() == icon.read_bytes()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            assert winreg.QueryValueEx(key, "DisplayName")[0] == "시간 관리 매니저"
            assert winreg.QueryValueEx(key, "IconUri")[0] == str(copied)
    finally:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key_path)
        except OSError:
            pass


def test_notifications_are_sent_with_the_registered_id():
    from time_manager.notifications import APP_NAME, WindowsNotifier

    assert WindowsNotifier().app_id == APP_ID == "TimeManager.App" and APP_NAME == "Time Manager"


def test_a_missing_icon_does_not_stop_the_app(tmp_path):
    assert register_app_identity(tmp_path / "missing.png", tmp_path, "TimeManager-test-missing") is False


def test_the_uninstaller_removes_the_same_registration():
    script = (ROOT / "installer" / "TimeManager.iss").read_text(encoding="utf-8-sig")
    assert f'Subkey: "Software\\Classes\\AppUserModelId\\{APP_ID}"; Flags: uninsdeletekey dontcreatekey' in script
    spec = (ROOT / "time_manager_webview.spec").read_text(encoding="utf-8")
    assert '("assets/tray.png", "assets")' in spec  # 설치본에도 아이콘이 들어감
