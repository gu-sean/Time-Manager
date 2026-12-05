"""오류 보고 (가능한 범위에서만).

- 처리되지 않은 최상위 예외 발생 시 진단 정보를 수집해 클립보드에 복사
- 붙여 넣을 수 있도록 버그 신고 양식을 염
- 앱이 말없이 꺼지거나 PyInstaller 기본 오류창만 뜨는 것을 대신함
"""
from __future__ import annotations

import ctypes
import logging
import platform
import re
import subprocess
import traceback
import webbrowser
from pathlib import Path

from time_manager import __version__
from time_manager.paths import DISPLAY_NAME

_log = logging.getLogger(__name__)

REPORT_FORM_URL = (
    "https://docs.google.com/forms/d/e/1FAIpQLSc3P-8LfIng9NUMfu3rNOsP4t22LYyjAURxBZjGadKLY1QMgQ/viewform?usp=publish-editor"
)
_LOG_TAIL_LINES = 60


def _log_tail(log_path: Path, lines: int = _LOG_TAIL_LINES) -> str:
    try:
        content = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(content[-lines:])
    except OSError:
        return "(로그 파일을 읽을 수 없어요)"


def _user_folders() -> list[str]:
    """사용자 폴더의 여러 표기 (보통 경로와 8.3 짧은 이름). 긴 것부터."""
    home = str(Path.home())
    names = {home}
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(home, buffer, len(buffer)):
            names.add(buffer.value)
    except (AttributeError, OSError):  # Windows 가 아님
        pass
    return sorted((name for name in names if len(name) > 3), key=len, reverse=True)


def hide_user_folder(text: str) -> str:
    """사용자 폴더를 ``%USERPROFILE%`` 로 바꿈: 진단에 필요 없는 Windows 사용자 이름을 보내지 않음.

    - 데이터 폴더, 예외의 파일 경로, 로그 줄 모두. 역슬래시·슬래시, 대소문자 차이도 같은 폴더로 봄
    - 다른 사용자 폴더(C:\\Users\\이름2)는 이름이 이어지므로 바꾸지 않음
    """
    for folder in _user_folders():
        parts = [re.escape(part) for part in re.split(r"[\\/]", folder)]
        pattern = r"[\\/]".join(parts) + r"(?=$|[\\/\s'\".,:;)\]|])"
        text = re.sub(pattern, "%USERPROFILE%", text, flags=re.IGNORECASE)
    return text


def build_crash_report(exc: BaseException, data_dir: Path) -> str:
    log_path = data_dir / "time-manager.log"
    return hide_user_folder("\n".join(
        (
            f"Time Manager v{__version__} 크래시 리포트",
            f"환경: {platform.system()} {platform.release()} ({platform.machine()})",
            f"데이터 폴더: {data_dir}",
            "",
            "== 예외 ==",
            "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
            "== 최근 로그 ==",
            _log_tail(log_path),
        )
    ))


def _copy_to_clipboard(text: str) -> bool:
    try:
        subprocess.run(["clip"], input=text.encode("utf-16-le"), check=True)
        return True
    except Exception as exc:
        _log.warning("Failed to copy crash report to clipboard: %s", exc)
        return False


def _notify_user(copied: bool) -> None:
    message = (
        "예기치 못한 오류로 앱이 종료돼요.\n\n"
        + ("진단 정보를 클립보드에 복사했어요. " if copied else "")
        + "잠시 후 열리는 문제 신고 페이지에 붙여넣어 알려주시면 큰 도움이 돼요."
    )
    try:
        ctypes.windll.user32.MessageBoxW(None, message, f"{DISPLAY_NAME} 오류", 0x30)
    except Exception as exc:
        _log.warning("Failed to show crash message box: %s", exc)


def handle_crash(exc: BaseException, data_dir: Path) -> None:
    """예외를 밖으로 내보내지 않음 (앱이 이미 실패한 뒤에 실행됨)."""
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        report = build_crash_report(exc, data_dir)
        try:
            (data_dir / "last-crash.txt").write_text(report, encoding="utf-8")
        except OSError:
            pass
        copied = _copy_to_clipboard(report)
        _notify_user(copied)
        webbrowser.open(REPORT_FORM_URL)
    except Exception as exc2:
        _log.error("Crash handler itself failed: %s", exc2)
