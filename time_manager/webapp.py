from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

import webview

from time_manager.navigation_guard import guard as guard_navigation
from time_manager.webview2 import ensure_available as webview2_available
from time_manager.paths import bundled_root
from time_manager.settings import SettingsStore
from time_manager.single_instance import WINDOW_TITLE, Instance
from time_manager.storage import ActivityStore
from time_manager.tracker import ActivityTracker
from time_manager.tray import TrayController
from time_manager.window_size import fit, work_area
from time_manager.webapi import WebApi

logger = logging.getLogger(__name__)


def run_webview(
    project_root: Path,
    *,
    store: ActivityStore,
    tracker: ActivityTracker,
    settings_store: SettingsStore,
    rules_path: Path,
    secure_data: Callable[[], None],
    instance: Instance | None = None,
    start_hidden: bool = False,
) -> None:
    # WebView2 가 없으면 빈 창 대신 안내 (webview2.py). 기록은 이미 시작됐으므로 끝내면 암호화됨
    if not webview2_available():
        return
    index_path = bundled_root(project_root) / "webui" / "dist" / "index.html"
    if not index_path.exists():
        raise FileNotFoundError(
            f"React build not found at {index_path}. Run `npm run build` in webui/ first."
        )

    api = WebApi(store=store, tracker=tracker, settings_store=settings_store, rules_path=rules_path)
    storage_path = settings_store.path.parent / "webview-profile"
    storage_path.mkdir(parents=True, exist_ok=True)
    screen = work_area()
    (width, height), min_size = fit(screen)
    logger.info("window %dx%d (min %dx%d) for a work area of %s", width, height, *min_size, screen)
    window = webview.create_window(
        WINDOW_TITLE,
        url=index_path.as_uri(),
        js_api=api,
        width=width,
        height=height,
        resizable=True,
        min_size=min_size,  # 화면이 작으면 함께 줄임 (window_size.py)
        background_color="#F6F5F0",
        hidden=start_hidden,
    )

    def take_first_hint() -> bool:
        if api.settings.tray_hint_shown:
            return False
        api.settings.tray_hint_shown = True
        settings_store.save(api.settings)
        return True

    tray = TrayController(
        window,
        tracker,
        # pystray 는 받은 그림을 트레이 크기로 줄임 → .ico(큰 그림 기준) 대신 작은 크기용 그림을 전달
        bundled_root(project_root) / "assets" / "tray.png",
        close_to_tray=lambda: api.settings.close_to_tray,
        take_first_hint=take_first_hint,
        on_session_end=secure_data,
        start_hidden=start_hidden,
    )
    api._quit_handler = tray.quit
    window.events.before_show += tray.attach
    # 앱 화면 밖으로 이동 금지: 다른 페이지가 앱 기능을 쓰지 못하게 (navigation_guard.py)
    app_prefix = index_path.parent.as_uri() + "/"
    window.events.before_show += lambda: guard_navigation(window, app_prefix)

    def on_started() -> None:
        tray.start()
        if instance is not None:
            instance.on_show_requested(tray.show_window)

    try:
        webview.start(on_started, debug=False, private_mode=False, storage_path=str(storage_path))
    finally:
        # 트레이 창은 마지막에 없앰: Windows 종료 때 이 창은 암호화가 끝난 뒤에 응답함
        try:
            secure_data()
        finally:
            tray.stop()
