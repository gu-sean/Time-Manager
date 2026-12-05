# -*- mode: python ; coding: utf-8 -*-
# main.py 를 진입점으로 dist/TimeManager/ 폴더 빌드 (TimeManager.exe + _internal/)
# - 이름을 바꾸면 installer/TimeManager.iss, version_info.txt 도 함께 수정
# - 파일 하나로 묶지 않음: 그 방식은 실행기(부모)와 앱(자식) 두 프로세스가 되고, 설치 프로그램이 앱을 닫을 때
#   실행기가 앱을 바로 강제 종료 → 기록을 암호화하지 못하고 평문이 남았음 (v1.3.2 까지)

from PyInstaller.utils.hooks import collect_dynamic_libs

from PyInstaller.depend import bindepend


def _safe_get_paths_for_parent_directory_preservation():
    import pathlib
    import site
    import sys

    excluded_paths = {
        pathlib.Path(sys.base_prefix),
        pathlib.Path(sys.base_prefix).resolve(),
        pathlib.Path(sys.prefix),
        pathlib.Path(sys.prefix).resolve(),
    }
    discovered_paths = set()

    for raw_path in site.getsitepackages():
        if not raw_path:
            continue

        path = pathlib.Path(raw_path)
        try:
            candidates = (path, path.resolve())
        except OSError:
            candidates = (path,)

        for candidate in candidates:
            try:
                if candidate.is_dir() and candidate not in excluded_paths:
                    discovered_paths.add(candidate)
            except OSError:
                continue

    return sorted(discovered_paths, key=lambda item: len(item.parents), reverse=True)


bindepend._get_paths_for_parent_directory_preservation = _safe_get_paths_for_parent_directory_preservation


a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=collect_dynamic_libs("uiautomation"),
    datas=[("rules.json", "."), ("webui/dist", "webui/dist"), ("assets/tray.png", "assets")],
    hiddenimports=["pystray._win32", "PIL._tkinter_finder", "winotify"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # 테스트 도구는 앱에 넣지 않음: 테스트와 빌드를 같은 환경에서 하면(GitHub Actions) pytest 와
    # 그 의존성 pygments 가 함께 묶여 실행 파일이 약 2MB 커지고 쓰지 않는 글꼴 모듈까지 들어갔음
    # PIL 은 트레이 그림(PNG 읽기·ICO 만들기)에만 씀 → 쓰지 않는 AVIF(7.7MB)·WebP·색 관리 모듈은 뺌 (폴더 약 8MB 감소)
    # - PIL 은 이미지 형식 플러그인을 없으면 건너뛰며 불러옴 (Image.init 의 ImportError 무시)
    excludes=["pytest", "_pytest", "pygments",
              "PIL._avif", "PIL.AvifImagePlugin", "PIL._webp", "PIL.WebPImagePlugin", "PIL._imagingcms", "PIL.ImageCms"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TimeManager",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/icon.ico",
    version="version_info.txt",
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="TimeManager",
)
