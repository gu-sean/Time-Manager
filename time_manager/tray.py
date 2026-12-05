"""트레이 상주: 창을 닫아도 앱과 기록을 유지.

- 창을 숨기는 것은 사용자가 닫은 경우뿐. Windows 종료·로그오프·작업 관리자 종료는 막지 않음
- 트레이 아이콘을 만들지 못하면 숨기지 않음 (다시 열 방법이 없는 앱이 되지 않게 함)
"""
from __future__ import annotations

import ctypes
import logging
import threading
from pathlib import Path
from typing import Any, Callable

from time_manager.paths import DISPLAY_NAME

_log = logging.getLogger(__name__)
_SW_RESTORE = 9
_WM_QUERYENDSESSION = 0x0011
_WM_ENDSESSION = 0x0016
_WM_NOTIFY = 0x0400 + 11  # pystray 가 아이콘 알림에 쓰는 메시지 (WM_USER + 11)
_WM_RBUTTONUP = 0x0205
_READY_TIMEOUT_SECONDS = 5.0
HINT_MESSAGE = "창을 닫아도 계속 기록해요. 끝내려면 트레이 아이콘을 오른쪽 클릭해 '종료'를 누르세요."


class TrayController:
    def __init__(
        self,
        window: Any,
        tracker: Any,
        icon_path: Path,
        *,
        close_to_tray: Callable[[], bool],
        take_first_hint: Callable[[], bool],
        on_session_end: Callable[[], None],
        start_hidden: bool = False,
    ) -> None:
        self.window = window
        self.tracker = tracker
        self.icon_path = icon_path
        self._close_to_tray = close_to_tray
        self._take_first_hint = take_first_hint
        self._on_session_end = on_session_end
        self._start_hidden = start_hidden
        self._icon: Any = None
        self._ready = threading.Event()
        self._quitting = False
        # 창이 보이는지. 화면(웹 페이지)에 알려서 숨어 있는 동안 주기적 갱신을 멈추게 함
        # - 트레이로 시작하면 pywebview 가 WebView2 가 준비되기 전에 창을 숨겨 페이지는 계속 "보임" 으로 알았음
        #   → 아무도 보지 않는데 5초마다 대시보드, 2.5초마다 현재 활동을 불러왔음
        self._shown = not start_hidden
        # 알림은 하나씩, 보내는 때의 최신 상태로: 숨김·보임이 빠르게 바뀌면 늦게 도착한 옛 상태가 마지막이 될 수 있음
        self._telling = threading.Lock()

    # -- 창 -----------------------------------------------------------------

    def attach(self) -> None:
        """네이티브 창이 만들어진 뒤 호출: 닫기 이유를 알 수 있는 것은 네이티브 이벤트뿐."""
        try:
            self.window.native.FormClosing += self._on_form_closing
        except Exception:
            _log.exception("could not watch the window; closing it will quit the app")
        try:
            self.window.native.VisibleChanged += self._on_visible_changed
            # 최소화·복원: 페이지는 최소화돼도 "보임" 으로 알고 계속 새로 고쳤음
            self.window.native.Resize += self._on_visible_changed
            self.window.events.loaded += self._on_page_loaded  # 페이지를 (다시) 불러올 때마다 현재 상태
        except Exception:
            _log.exception("could not watch the window's visibility; the page keeps refreshing while hidden")

    def _on_visible_changed(self, form: Any, _args: Any) -> None:
        # UI 스레드. 페이지에 알리는 것은 다른 스레드에서 (evaluate_js 는 UI 스레드를 기다림)
        try:
            shown = _on_screen(form)
        except Exception:
            return
        if shown != self._shown:
            self._shown = shown
            self._apply_memory_level()
            threading.Thread(target=self.tell_page_visibility, daemon=True).start()

    def _on_page_loaded(self, *_: Any) -> None:
        # pywebview 의 작업 스레드. 트레이로 시작하면 창을 숨길 때는 WebView2 가 아직 없어 여기서 처음 적용됨
        self.tell_page_visibility()
        try:
            from System import Action

            self.window.native.Invoke(Action(self._apply_memory_level))
        except Exception:
            _log.debug("could not reach the window thread", exc_info=True)

    def _apply_memory_level(self) -> None:
        """숨어 있는 동안 WebView2 가 메모리를 덜 쓰게 함. UI 스레드에서 호출.

        - 스크립트는 그대로 돎: 창을 닫아 둔 채 도는 집중 타이머의 알림이 늦지 않음 (TrySuspend 는 멈춰서 쓰지 않음)
        - 다시 보일 때 Normal 로 되돌려야 함 (저절로 돌아오지 않음)
        - 이 기능이 없는 오래된 WebView2 런타임에서는 아무것도 하지 않음
        """
        try:
            core = self.window.native.webview.CoreWebView2
            if core is None:
                return  # 아직 준비 전: 페이지를 불러온 뒤(loaded) 다시 적용
            from Microsoft.Web.WebView2.Core import CoreWebView2MemoryUsageTargetLevel as Level

            core.MemoryUsageTargetLevel = Level.Normal if self._shown else Level.Low
        except Exception:
            _log.debug("could not change the WebView2 memory level", exc_info=True)

    def tell_page_visibility(self, *_: Any) -> None:
        """화면에 창이 보이는지 알림. 페이지가 아직 준비되지 않았으면 다음 기회(loaded)에 다시 알림."""
        try:
            with self._telling:
                self.window.evaluate_js(
                    f"window.tmWindowShown && window.tmWindowShown({'true' if self._shown else 'false'})"
                )
        except Exception:
            _log.debug("could not tell the page whether the window is shown", exc_info=True)

    def _on_form_closing(self, form: Any, args: Any) -> None:
        # UI 스레드에서 실행. 예외가 나가면 안 됨
        try:
            from System.Windows.Forms import CloseReason

            if not self.should_hide(args.CloseReason == CloseReason.UserClosing):
                _log.info("window closing: %s", args.CloseReason)
                return
            args.Cancel = True
            form.Hide()
            threading.Thread(target=self._show_first_hint, daemon=True).start()
        except Exception:
            _log.exception("could not hide the window")

    def should_hide(self, closed_by_user: bool) -> bool:
        return closed_by_user and not self._quitting and self._ready.is_set() and self._close_to_tray()

    def show_window(self) -> None:
        try:
            self.window.show()
            handle = self.window.native.Handle.ToInt64()
            user32 = ctypes.WinDLL("user32")
            if user32.IsIconic(ctypes.c_void_p(handle)):
                user32.ShowWindow(ctypes.c_void_p(handle), _SW_RESTORE)
            user32.SetForegroundWindow(ctypes.c_void_p(handle))
        except Exception:
            _log.exception("could not show the window")

    def quit(self) -> None:
        """앱을 실제로 끝냄 (트레이의 종료, 업데이트 설치)."""
        self._quitting = True
        self.window.destroy()

    # -- 아이콘 ---------------------------------------------------------------

    def start(self) -> None:
        """창이 뜬 뒤 별도 스레드에서 호출."""
        try:
            self._icon = self._create_icon()
            self._icon.run_detached(setup=self._on_icon_ready)
            if not self._ready.wait(_READY_TIMEOUT_SECONDS):
                _log.warning("the tray icon did not appear")
        except Exception:
            _log.exception("could not create the tray icon")
        if self._start_hidden and not self._ready.is_set():
            self.show_window()

    def stop(self) -> None:
        icon, self._icon = self._icon, None
        self._ready.clear()
        if icon is None:
            return
        try:
            icon.stop()
        except Exception:
            _log.exception("could not remove the tray icon")

    def _on_icon_ready(self, icon: Any) -> None:
        icon.visible = True
        self._ready.set()

    def _create_icon(self) -> Any:
        import pystray
        from PIL import Image

        paused = lambda _: self.tracker.is_running and self.tracker.is_paused  # noqa: E731
        menu = pystray.Menu(
            pystray.MenuItem(f"{DISPLAY_NAME} 열기", lambda: self.show_window(), default=True),
            pystray.MenuItem("기록 다시 시작", lambda: self.resume(), visible=paused),
            pystray.MenuItem(
                "기록 일시정지",
                pystray.Menu(
                    pystray.MenuItem("15분 동안", lambda: self.pause(15)),
                    pystray.MenuItem("1시간 동안", lambda: self.pause(60)),
                    pystray.MenuItem("다시 켤 때까지", lambda: self.pause(None)),
                ),
                visible=lambda item: not paused(item),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("종료", lambda: self.quit()),
        )
        icon = pystray.Icon("TimeManager", Image.open(self.icon_path), DISPLAY_NAME, menu)
        self._watch_session_end(icon)
        return icon

    # -- Windows 종료, 로그오프, 설치 프로그램의 앱 닫기 ------------------------------

    def _watch_session_end(self, icon: Any) -> None:
        """pystray 의 창은 모르는 메시지에 0 을 돌려줌 = "종료하지 마라".

        - 반드시 바꿔야 함: 그대로 두면 Windows 종료를 막음
        - pystray 내부 구조가 다르면 여기서 예외 → 아이콘을 만들지 않음
        """
        handlers = icon._message_handlers
        handlers[_WM_QUERYENDSESSION] = lambda wparam, lparam: 1
        handlers[_WM_ENDSESSION] = self._end_session
        # pystray 는 메뉴를 한 번만 만듦 → 오른쪽 클릭 때마다 지금 상태(일시정지 여부)로 다시 만듦
        notify = handlers[_WM_NOTIFY]

        def on_notify(wparam: int, lparam: int) -> int:
            if lparam == _WM_RBUTTONUP:
                icon.update_menu()
            return notify(wparam, lparam)

        handlers[_WM_NOTIFY] = on_notify

    def _end_session(self, ending: int, flags: int) -> int:
        if not ending:  # 종료가 취소됨
            return 0
        _log.info("the session is ending")
        # 반환하면 Windows 가 프로세스를 끝낼 수 있음 → 기록 저장·암호화는 여기서 끝냄
        # 창은 닫지 않음: 메인 창이 같은 메시지를 받아 스스로 닫힘 (여기서 닫으면 서로 기다림)
        try:
            self._on_session_end()
        except Exception:
            _log.exception("could not secure the data before the session ended")
        return 0

    def pause(self, minutes: int | None) -> None:
        if not self.tracker.is_running:
            self.tracker.start()
        self.tracker.pause(minutes)

    def resume(self) -> None:
        if self.tracker.is_running:
            self.tracker.resume()
        else:
            self.tracker.start()

    def toggle_pause(self) -> None:
        if self.tracker.is_running:
            self.tracker.toggle_pause()
        else:
            self.tracker.start()

    def _show_first_hint(self) -> None:
        try:
            if self._icon is not None and self._take_first_hint():
                self._icon.notify(HINT_MESSAGE, DISPLAY_NAME)
        except Exception:
            _log.exception("could not show the tray hint")


def _on_screen(form: Any) -> bool:
    """창이 화면에 보이는지: 트레이로 숨겼거나 최소화했으면 보이지 않음."""
    if not form.Visible:
        return False
    try:
        from System.Windows.Forms import FormWindowState
    except ImportError:  # WinForms 밖 (테스트)
        return True
    return form.WindowState != FormWindowState.Minimized
