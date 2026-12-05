"""업데이트 직후 새 버전이 실행돼야 함.

파일 하나로 묶은 exe 는 자기 임시 폴더 위치를 환경 변수로 남김. 설치 프로그램을 거쳐
새 exe 까지 전달되면, 이미 지워진 이전 폴더를 찾다가 "Failed to load Python DLL" 로 실패함.
"""

from __future__ import annotations

import hashlib
import json
import io
import re
from pathlib import Path

import pytest

from time_manager import __version__, updater

ROOT = Path(__file__).resolve().parents[1]
PYINSTALLER_VARIABLES = {
    "_PYI_APPLICATION_HOME_DIR": r"C:\Temp\_MEI123",
    "_PYI_ARCHIVE_FILE": r"C:\Program Files\TimeManager\TimeManager.exe",
    "_PYI_PARENT_PROCESS_LEVEL": "1",
    "_MEIPASS2": r"C:\Temp\_MEI123",  # PyInstaller 5 이하의 이름
}


@pytest.fixture()
def launched(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict:
    for name, value in PYINSTALLER_VARIABLES.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("KEEP_ME", "yes")
    monkeypatch.setattr(updater.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(updater.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"installer"))
    # 업데이트 확인에서 받은 SHA-256 과 같은 파일만 실행
    monkeypatch.setitem(updater._expected_sha256, "https://example.invalid/setup.exe", hashlib.sha256(b"installer").hexdigest())
    seen: dict = {}
    monkeypatch.setattr(updater.subprocess, "Popen", lambda command, **kwargs: seen.update(command=command, **kwargs))
    assert updater.download_and_launch_installer("https://example.invalid/setup.exe")["started"]
    return seen


def test_the_installer_does_not_inherit_this_exe_s_unpack_folder(launched: dict) -> None:
    env = launched["env"]

    assert not set(PYINSTALLER_VARIABLES) & set(env)
    # 새 exe 의 부트로더가 남은 상태를 버리고 새로 시작하도록 요청
    assert env["PYINSTALLER_RESET_ENVIRONMENT"] == "1"


def test_everything_else_is_passed_on(launched: dict) -> None:
    assert launched["env"]["KEEP_ME"] == "yes"
    assert "PATH" in launched["env"] or "Path" in launched["env"]


def test_this_process_keeps_its_own_environment(launched: dict) -> None:
    import os

    assert os.environ["_PYI_APPLICATION_HOME_DIR"] == PYINSTALLER_VARIABLES["_PYI_APPLICATION_HOME_DIR"]
    assert "PYINSTALLER_RESET_ENVIRONMENT" not in os.environ


# -- 설치 프로그램 -------------------------------------------------------------------

def run_section() -> list[str]:
    text = (ROOT / "installer" / "TimeManager.iss").read_text(encoding="utf-8-sig")
    section = text.split("[Run]", 1)[1].split("\n[", 1)[0]
    return [line for line in section.splitlines() if line.strip() and not line.startswith(";")]


def test_the_app_is_started_by_explorer_not_by_the_installer() -> None:
    """v1.1.0 의 업데이트 코드는 고칠 수 없음 → 설치 프로그램이 환경을 넘기지 않아야 함.

    탐색기를 통해 실행하면 새 앱은 바탕 화면의 환경을 받음.
    """
    [line] = [entry for entry in run_section() if "postinstall" in entry]

    assert line.startswith('Filename: "{win}\\explorer.exe"; Parameters: """{app}\\{#AppExe}"""')
    assert "postinstall" in line and "nowait" in line and "skipifsilent" in line
    assert "unchecked" not in line  # "Time Manager 실행" 은 기본 체크 유지


def test_a_silent_install_turns_the_running_app_back_on_in_the_tray() -> None:
    """winget upgrade (무인 설치) 는 켜진 앱을 닫고 끝나 기록이 멈췄음 → 켜져 있던 앱만 트레이로 다시 켬."""
    from time_manager import single_instance, startup

    text = (ROOT / "installer" / "TimeManager.iss").read_text(encoding="utf-8-sig")
    code = text.split("[Code]", 1)[1]
    [line] = [entry for entry in run_section() if "postinstall" not in entry]

    assert line.startswith('Filename: "{app}\\{#AppExe}"')
    assert f'Parameters: "{startup.TRAY_ARGUMENT}"' in line
    assert "runasoriginaluser" in line  # 관리자 권한으로 켜지 않음
    assert "nowait" in line and "Check: RelaunchAfterSilentInstall" in line
    # 켜져 있었는지는 Restart Manager 가 닫기 전, 설치를 시작할 때 확인
    setup = code.split("function InitializeSetup(): Boolean;", 1)[1].split("end;", 1)[0]
    assert f"AppWasRunning := CheckForMutexes('{single_instance.INSTALLER_MUTEX}');" in setup
    assert "Result := WizardSilent and AppWasRunning;" in code


def test_the_setup_window_is_not_left_behind_other_windows() -> None:
    """업데이트 버튼은 설치 프로그램을 실행하고 앱을 바로 종료 → UAC 뒤 다시 열린 설치 창이 다른 창 뒤에 열렸음.

    - 한국어·영어 Windows 에서는 언어 선택 창을 띄우지 않음 (이 창은 [Code] 로 앞으로 가져올 수 없음)
    - 설치 마법사 창은 처음 보일 때 맨 앞으로 올림
    """
    text = (ROOT / "installer" / "TimeManager.iss").read_text(encoding="utf-8-sig")
    setup = text.split("[Setup]", 1)[1].split("\n[", 1)[0]
    code = text.split("[Code]", 1)[1]

    assert re.search(r"^ShowLanguageDialog=auto$", setup, re.M)
    assert not re.search(r"^LanguageDetectionMethod=(?!uilanguage)", setup, re.M)
    assert "WizardForm.OnShow := @BringWizardToFront;" in code
    assert "HWND_TOPMOST" in code and "HWND_NOTOPMOST" in code


def test_the_version_is_the_same_everywhere() -> None:
    installer = (ROOT / "installer" / "TimeManager.iss").read_text(encoding="utf-8-sig")
    info = (ROOT / "version_info.txt").read_text(encoding="utf-8-sig")
    numbers = ", ".join(__version__.split(".")) + ", 0"

    assert re.search(r'#define AppVersion "(.+)"', installer)[1] == __version__
    assert info.count(f"({numbers})") == 2  # filevers, prodvers
    assert info.count(f'"{__version__}.0"') == 2  # FileVersion, ProductVersion
    assert f"({__version__})" in info  # 상단 안내 주석

    # 화면 코드(webui)의 버전도 앱과 같게: 다르면 어느 버전의 화면인지 헷갈림
    package = json.loads((ROOT / "webui" / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((ROOT / "webui" / "package-lock.json").read_text(encoding="utf-8"))
    assert package["version"] == lock["version"] == lock["packages"][""]["version"] == __version__


def test_the_app_name_is_the_same_everywhere() -> None:
    """창 제목·트레이·알림·바로 가기·설치된 앱 목록이 모두 "Time Manager" (v1.3.4 는 바로 가기만 한국어였음)."""
    from time_manager.paths import DISPLAY_NAME

    installer = (ROOT / "installer" / "TimeManager.iss").read_text(encoding="utf-8-sig")
    page = (ROOT / "webui" / "index.html").read_text(encoding="utf-8")
    sidebar = (ROOT / "webui" / "src" / "components" / "Sidebar.tsx").read_text(encoding="utf-8")

    assert DISPLAY_NAME == "Time Manager"
    assert re.search(r'#define AppName "(.+)"', installer)[1] == DISPLAY_NAME
    assert "UninstallDisplayName={#AppName}" in installer  # "Time Manager 버전 1.3.4" 가 아니라 이름만
    assert f"<title>{DISPLAY_NAME}</title>" in page and f">{DISPLAY_NAME}</div>" in sidebar
    # 예전 한국어 이름은 업데이트할 때 지우는 바로 가기에만 남음
    old_name_lines = [line for line in installer.splitlines() if "시간 관리 매니저" in line]
    assert old_name_lines and all(line.startswith("Type: files;") or line.startswith(";") for line in old_name_lines)
    for source in (ROOT / "time_manager").rglob("*.py"):
        code = [line for line in source.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("#")]
        assert not any("시간 관리 매니저" in line for line in code), source.name


def test_the_app_is_a_folder_build_with_no_launcher_process() -> None:
    """파일 하나짜리 exe 의 실행기(부모)는 설치 프로그램이 앱을 닫을 때 앱을 강제 종료 → 암호화 못 함 (v1.3.2 까지).

    폴더 빌드는 exe 가 곧 앱: 닫으라는 요청을 앱이 직접 받아 암호화하고 끝냄.
    """
    spec = (ROOT / "time_manager_webview.spec").read_text(encoding="utf-8")
    installer = (ROOT / "installer" / "TimeManager.iss").read_text(encoding="utf-8-sig")

    assert "exclude_binaries=True" in spec and "COLLECT(" in spec
    assert r'Source: "..\dist\TimeManager\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs' in installer
    assert r'Type: filesandordirs; Name: "{app}\_internal"' in installer  # 이전 버전 라이브러리가 섞이지 않게
