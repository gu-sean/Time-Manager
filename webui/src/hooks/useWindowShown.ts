import { useSyncExternalStore } from 'react';

/** 앱 창이 화면에 보이는지.
 *
 * - 트레이에 숨어 있는 동안에는 주기적 갱신(대시보드 5초, 현재 활동 2.5초, 1초 시계)을 멈춤: 아무도 보지 않음
 * - 앱(tray.py)이 `window.tmWindowShown(bool)` 로 알려 줌: 트레이로 숨김·최소화.
 *   WebView2 는 둘 다 모름 (최소화해도 document.visibilityState 가 "visible" 로 남음, 2026-12-05 확인)
 * - 브라우저가 아는 숨김(document.hidden)도 함께 봄
 */
let shownByApp = true;
const listeners = new Set<() => void>();

declare global {
  interface Window {
    tmWindowShown?: (shown: boolean) => void;
  }
}

function notify() {
  listeners.forEach((listener) => listener());
}

if (typeof window !== 'undefined') {
  window.tmWindowShown = (shown: boolean) => {
    if (shownByApp === shown) return;
    shownByApp = shown;
    notify();
  };
  document.addEventListener('visibilitychange', notify);
}

export function isWindowShown(): boolean {
  return shownByApp && (typeof document === 'undefined' || document.visibilityState !== 'hidden');
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useWindowShown(): boolean {
  return useSyncExternalStore(subscribe, isWindowShown, () => true);
}
