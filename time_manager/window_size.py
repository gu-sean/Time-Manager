"""처음 여는 창의 크기를 화면에 맞춤.

- 기본 1040x700 은 1920x1080 150%(작업 영역 약 1280x672) 같은 흔한 노트북 설정에서 작업 표시줄 아래로 넘침
- 넘치면 사이드바 아래의 기록 스위치가 가려짐 → 작업 영역 안에 들어가게 줄임
- 크기는 배율을 적용한 논리 픽셀 (pywebview 와 같은 단위)
"""
from __future__ import annotations

import ctypes
import logging
import sys
from ctypes import wintypes

_log = logging.getLogger(__name__)

DEFAULT_SIZE = (1040, 700)
MIN_SIZE = (760, 560)
# 작업 영역 가장자리와의 여백
_MARGIN = 16
# 아무리 작은 화면이어도 이보다 줄이지 않음 (사이드바는 스크롤됨)
_FLOOR = (640, 420)


def fit(work_area: tuple[int, int] | None) -> tuple[tuple[int, int], tuple[int, int]]:
    """(창 크기, 최소 크기). 작업 영역을 모르면 기본값."""
    if not work_area:
        return DEFAULT_SIZE, MIN_SIZE
    room_w, room_h = (max(floor, side - _MARGIN) for side, floor in zip(work_area, _FLOOR))
    size = (min(DEFAULT_SIZE[0], room_w), min(DEFAULT_SIZE[1], room_h))
    return size, (min(MIN_SIZE[0], size[0]), min(MIN_SIZE[1], size[1]))


# DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
_PER_MONITOR_V2 = -4


def use_per_monitor_dpi() -> bool:
    """화면 배율이 바뀌거나 배율이 다른 모니터로 옮겨도 선명하게 다시 그림 (모니터별 DPI v2). 창을 만들기 전에 호출.

    - pywebview 는 시작할 때 SetProcessDPIAware(시스템 DPI)를 부름 → 켜진 채로 배율이 바뀌면 Windows 가 창 그림을
      늘려 글자가 흐려졌음. 그보다 먼저 정하면 pywebview 의 호출은 무시되고, 창과 페이지가 새 배율로 다시 그려짐
    - 소스로 실행할 때는 python.exe 가 이미 같은 설정이라 이 호출은 실패해도 됨 (설치본만 해당)
    - Windows 10 1703 보다 오래된 Windows 에는 이 함수가 없음 → 예전처럼 시스템 DPI
    """
    if not sys.platform.startswith("win"):
        return False
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        set_context = user32.SetProcessDpiAwarenessContext
    except (AttributeError, OSError):
        return False
    set_context.argtypes = [ctypes.c_void_p]
    set_context.restype = wintypes.BOOL
    if set_context(ctypes.c_void_p(_PER_MONITOR_V2)):
        _log.info("DPI: per-monitor v2")
        return True
    _log.info("DPI: already set for this process (error %d)", ctypes.get_last_error())
    return False


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def work_area() -> tuple[int, int] | None:
    """마우스가 있는 화면(창이 열리는 화면)의 작업 영역, 논리 픽셀. 알 수 없으면 None.

    - 작업 영역과 DPI 를 같은 방식으로 읽어 나눔: 이 프로세스의 DPI 인식 상태와 상관없이 논리 크기가 나옴
    """
    if not sys.platform.startswith("win"):
        return None
    try:
        user32, shcore = ctypes.WinDLL("user32"), ctypes.WinDLL("shcore")
        user32.MonitorFromPoint.restype = wintypes.HMONITOR
        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        cursor = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(cursor))
        monitor = user32.MonitorFromPoint(cursor, 2)  # MONITOR_DEFAULTTONEAREST
        info = _MonitorInfo()
        info.cbSize = ctypes.sizeof(info)
        if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return None
        dpi_x, dpi_y = wintypes.UINT(), wintypes.UINT()
        if shcore.GetDpiForMonitor(monitor, 0, ctypes.byref(dpi_x), ctypes.byref(dpi_y)) != 0:
            return None
        scale = dpi_x.value / 96
        work = info.rcWork
        return round((work.right - work.left) / scale), round((work.bottom - work.top) / scale)
    except Exception:
        _log.warning("could not read the screen size; using the default window size")
        return None
