import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('./api', () => ({
  sendFocusNotification: vi.fn(() => Promise.resolve()),
  setFocusSession: vi.fn(() => Promise.resolve()),
}));

// 타이머 상태는 모듈 하나에 있음 → 테스트마다 새로 불러와 처음 상태에서 시작
async function load() {
  vi.resetModules();
  const api = await import('./api');
  const { focusTimer } = await import('./focusTimerStore');
  return { focusTimer, api: vi.mocked(api) };
}

const MINUTE = 60 * 1000;

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(2026, 11, 3, 9, 0, 0));
});

afterEach(() => {
  vi.useRealTimers();
});

describe('집중 타이머', () => {
  it('25분 집중이 끝나면 알리고 5분 휴식으로 넘어감', async () => {
    const { focusTimer, api } = await load();
    focusTimer.start();
    vi.advanceTimersByTime(25 * MINUTE);

    const state = focusTimer.getState();
    expect(state).toMatchObject({ phase: 'break', remaining: 5 * 60, endsAt: null, completed: 1 });
    expect(api.sendFocusNotification).toHaveBeenCalledWith('집중 완료', '25분 집중을 마쳤어요. 잠깐 쉬어요.');
  });

  it('휴식이 끝나면 같은 길이의 집중으로 돌아감', async () => {
    const { focusTimer, api } = await load();
    focusTimer.start();
    vi.advanceTimersByTime(25 * MINUTE);
    focusTimer.start();
    vi.advanceTimersByTime(5 * MINUTE);

    expect(focusTimer.getState()).toMatchObject({ phase: 'focus', remaining: 25 * 60, completed: 1 });
    expect(api.sendFocusNotification).toHaveBeenLastCalledWith('휴식 종료', '다시 집중해볼까요?');
  });

  it('멈추면 남은 시간을 그대로 두고, 다시 시작하면 이어서 셈', async () => {
    const { focusTimer } = await load();
    focusTimer.start();
    vi.advanceTimersByTime(10 * MINUTE + 30 * 1000);
    focusTimer.pause();
    expect(focusTimer.getState()).toMatchObject({ remaining: 14 * 60 + 30, endsAt: null });

    vi.advanceTimersByTime(60 * MINUTE); // 멈춘 동안은 줄지 않음
    expect(focusTimer.getState().remaining).toBe(14 * 60 + 30);

    focusTimer.start();
    vi.advanceTimersByTime(14 * MINUTE + 30 * 1000);
    expect(focusTimer.getState()).toMatchObject({ phase: 'break', completed: 1 });
  });

  it('창이 최소화돼 타이머가 늦게 돌아도 종료 시각 기준으로 남은 시간을 맞춤', async () => {
    const { focusTimer } = await load();
    focusTimer.start();
    vi.setSystemTime(Date.now() + 10 * MINUTE); // 그동안 타이머가 한 번도 돌지 못함
    vi.advanceTimersByTime(250);
    expect(focusTimer.getState().remaining).toBe(15 * 60);
  });

  it('실행 중에는 길이를 바꾸지 않고, 멈춘 집중은 새 길이로, 휴식 중이면 다음 집중에 적용', async () => {
    const { focusTimer } = await load();
    focusTimer.start();
    focusTimer.selectMinutes(50);
    expect(focusTimer.getState().focusMinutes).toBe(25);

    focusTimer.pause();
    focusTimer.selectMinutes(50);
    expect(focusTimer.getState()).toMatchObject({ focusMinutes: 50, remaining: 50 * 60 });

    focusTimer.start();
    vi.advanceTimersByTime(50 * MINUTE);
    focusTimer.selectMinutes(15);
    expect(focusTimer.getState()).toMatchObject({ phase: 'break', focusMinutes: 15, remaining: 5 * 60 });
  });

  it('집중 중일 때만 앱에 집중 종료 시각을 알리고, 휴식·멈춤이면 해제', async () => {
    const { focusTimer, api } = await load();
    focusTimer.start();
    expect(api.setFocusSession).toHaveBeenLastCalledWith(Date.now() + 25 * MINUTE);

    focusTimer.pause();
    expect(api.setFocusSession).toHaveBeenLastCalledWith(null);

    focusTimer.start();
    vi.advanceTimersByTime(25 * MINUTE);
    focusTimer.start(); // 휴식 시작
    expect(api.setFocusSession).toHaveBeenLastCalledWith(null);
  });

  it('처음으로 되돌리면 집중 단계 처음 상태', async () => {
    const { focusTimer } = await load();
    focusTimer.start();
    vi.advanceTimersByTime(25 * MINUTE);
    focusTimer.reset();
    expect(focusTimer.getState()).toMatchObject({ phase: 'focus', remaining: 25 * 60, endsAt: null, completed: 1 });
  });
});
