import { describe, expect, it, vi } from 'vitest';

// 상태는 모듈 하나에 있음 → 테스트마다 새로 불러옴
async function load() {
  vi.resetModules();
  return import('./useWindowShown');
}

describe('창이 보이는지 (트레이에 숨으면 주기적 갱신을 멈춤)', () => {
  it('처음에는 보임으로 봄: 앱이 알려 주기 전에도 화면이 비지 않게', async () => {
    const { isWindowShown } = await load();
    expect(isWindowShown()).toBe(true);
  });

  it('앱이 숨김·보임을 알려 주면 따라감', async () => {
    const { isWindowShown } = await load();
    window.tmWindowShown?.(false);
    expect(isWindowShown()).toBe(false);
    window.tmWindowShown?.(true);
    expect(isWindowShown()).toBe(true);
  });

  it('브라우저가 숨겼다고 해도(최소화) 숨김', async () => {
    const { isWindowShown } = await load();
    const spy = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    expect(isWindowShown()).toBe(false);
    spy.mockRestore();
  });
});
