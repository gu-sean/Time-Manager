import json
import logging
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from time_manager.rules import load_rules

# 오류의 자세한 내용(대개 영어)은 로그에만: 화면에는 한국어 안내
_log = logging.getLogger(__name__)


class DiagnosticStatus(str, Enum):
    OK = "ok"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class DiagnosticResult:
    name: str
    status: DiagnosticStatus
    message: str
    path: Path


def run_diagnostics(
    *,
    data_dir: Path,
    db_path: Path,
    rules_path: Path,
    settings_path: Path,
    log_path: Path,
) -> tuple[DiagnosticResult, ...]:
    return (
        _check_data_dir(data_dir),
        _check_database(db_path),
        _check_rules(rules_path),
        _check_settings(settings_path),
        _check_log(log_path),
    )


def _check_data_dir(path: Path) -> DiagnosticResult:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
    except OSError as exc:
        _log.warning("data folder check: %s", exc)
        return DiagnosticResult("data_dir", DiagnosticStatus.ERROR, "폴더에 쓸 수 없어요. 폴더 권한과 디스크 공간을 확인하세요.", path)
    return DiagnosticResult("data_dir", DiagnosticStatus.OK, "쓸 수 있어요.", path)


def _check_database(path: Path) -> DiagnosticResult:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # sqlite3 의 with 는 연결을 닫지 않음 → closing 필요
        with closing(sqlite3.connect(path)) as conn:
            conn.execute("PRAGMA user_version")
    except sqlite3.Error as exc:
        _log.warning("database check: %s", exc)
        return DiagnosticResult("database", DiagnosticStatus.ERROR, "열 수 없어요. 앱을 다시 실행해 보세요.", path)
    except OSError as exc:
        _log.warning("database check: %s", exc)
        return DiagnosticResult("database", DiagnosticStatus.ERROR, "파일에 쓸 수 없어요. 폴더 권한과 디스크 공간을 확인하세요.", path)
    return DiagnosticResult("database", DiagnosticStatus.OK, "열 수 있어요.", path)


def _check_rules(path: Path) -> DiagnosticResult:
    if not path.exists():
        return DiagnosticResult("rules", DiagnosticStatus.WARNING, "파일이 없어요. 규칙을 추가하면 새로 만들어져요.", path)
    rules = load_rules(path)
    if not rules:
        return DiagnosticResult("rules", DiagnosticStatus.WARNING, "등록된 규칙이 없어요.", path)
    return DiagnosticResult("rules", DiagnosticStatus.OK, f"규칙 {sum(len(values) for values in rules.values())}개를 읽었어요.", path)


def _check_settings(path: Path) -> DiagnosticResult:
    if not path.exists():
        return DiagnosticResult("settings", DiagnosticStatus.WARNING, "파일이 없어 기본 설정을 써요.", path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        _log.warning("settings check: %s", exc)
        return DiagnosticResult("settings", DiagnosticStatus.WARNING, "읽을 수 없어 기본 설정을 써요.", path)
    if not isinstance(data, dict):
        return DiagnosticResult("settings", DiagnosticStatus.WARNING, "내용이 올바르지 않아 기본 설정을 써요.", path)
    return DiagnosticResult("settings", DiagnosticStatus.OK, "읽을 수 있어요.", path)


def _check_log(path: Path) -> DiagnosticResult:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8"):
            pass
    except OSError as exc:
        _log.warning("log check: %s", exc)
        return DiagnosticResult("log", DiagnosticStatus.ERROR, "쓸 수 없어요. 폴더 권한과 디스크 공간을 확인하세요.", path)
    return DiagnosticResult("log", DiagnosticStatus.OK, "쓸 수 있어요.", path)
