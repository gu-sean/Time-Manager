from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from time_manager.paths import DISPLAY_NAME

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class NotificationEntry:
    created_at: str
    title: str
    message: str


# Windows 가 알림 제목 옆 이름·아이콘을 찾는 곳: 알림을 보내는 앱 ID 의 등록 정보
_AUMID_KEY = "Software\\Classes\\AppUserModelId\\{}"
# 알림을 보내는 앱 ID. v1.3.0 까지 쓰던 "시간 관리 매니저" 는 Windows 가 아이콘 없이 기억해 두어
# 등록해도 아이콘이 나오지 않음 → 새 ID 를 쓰고, 화면에 보이는 이름은 등록 정보로 지정
APP_ID = "TimeManager.App"
APP_NAME = DISPLAY_NAME


def register_app_identity(icon: Path, data_dir: Path, app_id: str = APP_ID, display_name: str = APP_NAME) -> bool:
    """알림에 앱 이름과 아이콘이 나오도록 사용자 영역에 등록. 실패해도 알림은 그대로 동작.

    - 아이콘은 데이터 폴더에 복사: 설치본의 압축 해제 폴더는 앱을 끌 때 지워짐
    - 등록은 설치 프로그램이 제거할 때 지움
    """
    if not sys.platform.startswith("win"):
        return False
    try:
        import winreg

        target = data_dir / "notification-icon.png"
        payload = icon.read_bytes()
        if not target.exists() or target.read_bytes() != payload:
            target.write_bytes(payload)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _AUMID_KEY.format(app_id)) as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, display_name)
            winreg.SetValueEx(key, "IconUri", 0, winreg.REG_SZ, str(target))
        return True
    except OSError as exc:
        _log.warning("could not register the notification icon: %s", type(exc).__name__)
        return False


class Notifier:
    def send(self, title: str, message: str) -> None:
        raise NotImplementedError


class NullNotifier(Notifier):
    def send(self, title: str, message: str) -> None:
        return


class WindowsNotifier(Notifier):
    def __init__(self, app_id: str = APP_ID) -> None:
        self.app_id = app_id
        self.last_error: str | None = None

    def status(self) -> dict[str, object]:
        try:
            import winotify  # noqa: F401
        except ImportError:
            return {
                "available": False,
                "message": "Windows 알림 모듈을 찾을 수 없어 알림을 표시할 수 없어요.",
            }
        if self.last_error:
            return {"available": False, "message": f"최근 알림 표시 실패: {self.last_error}"}
        return {
            "available": True,
            "message": "Windows 알림을 사용할 수 있어요. 표시되지 않으면 Windows 알림 설정을 확인하세요.",
        }

    def send(self, title: str, message: str) -> None:
        try:
            from winotify import Notification
        except ImportError:
            self.last_error = "winotify가 설치되어 있지 않아요."
            return

        try:
            toast = Notification(app_id=self.app_id, title=title, msg=message)
            toast.show()
            self.last_error = None
        except Exception:
            self.last_error = "Windows가 알림 요청을 거부했어요."
            return


class RecordingNotifier(Notifier):
    def __init__(self, delegate: Notifier | None = None, limit: int = 100, enabled: bool = True) -> None:
        self.delegate = delegate or NullNotifier()
        self.limit = limit
        self.enabled = enabled
        self._history: list[NotificationEntry] = []

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled

    def status(self) -> dict[str, object]:
        if not self.enabled:
            return {"available": True, "message": "앱 알림이 꺼져 있어요."}
        if hasattr(self.delegate, "status"):
            return self.delegate.status()
        return {"available": True, "message": "앱 알림이 켜져 있어요."}

    def send(self, title: str, message: str) -> None:
        if not self.enabled:
            return
        entry = NotificationEntry(
            created_at=datetime.now().astimezone().strftime("%Y-%m-%d %H:%M"),
            title=title,
            message=message,
        )
        self._history.insert(0, entry)
        del self._history[self.limit :]
        self.delegate.send(title, message)

    def alert(self, title: str, message: str) -> None:
        # 알림 설정과 무관하게 전송: 집중 타이머처럼 사용자가 직접 시작한 경우
        entry = NotificationEntry(
            created_at=datetime.now().astimezone().strftime("%Y-%m-%d %H:%M"),
            title=title,
            message=message,
        )
        self._history.insert(0, entry)
        del self._history[self.limit :]
        self.delegate.send(title, message)

    def recent(self) -> list[NotificationEntry]:
        return list(self._history)


def default_notifier() -> Notifier:
    return RecordingNotifier(WindowsNotifier())
