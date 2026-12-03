import { act, renderHook } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { cancelAiRequest } from '../api';
import { useAiRequest } from './useAiRequest';

vi.mock('../api', () => ({ cancelAiRequest: vi.fn(() => Promise.resolve()) }));

/** 바깥에서 끝낼 수 있는 응답 (AI 서버가 늦게 답하는 상황). */
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

describe('useAiRequest', () => {
  it('응답을 받으면 결과를 돌려주고 로딩을 끝냄', async () => {
    const { result } = renderHook(() => useAiRequest());
    let answer: string | null = null;
    await act(async () => {
      answer = await result.current.run(async () => '분석 결과');
    });
    expect(answer).toBe('분석 결과');
    expect(result.current.loading).toBe(false);
  });

  it('취소한 뒤 늦게 온 응답은 버리고, 앱에 그 요청의 중단을 알림', async () => {
    const { result } = renderHook(() => useAiRequest());
    const slow = deferred<string>();
    let requestId = '';
    let pending!: Promise<string | null>;
    act(() => {
      pending = result.current.run((id) => { requestId = id; return slow.promise; });
    });
    expect(result.current.loading).toBe(true);

    act(() => { expect(result.current.cancel()).toBe(true); });
    expect(cancelAiRequest).toHaveBeenCalledWith(requestId);
    expect(result.current.loading).toBe(false);

    await act(async () => { slow.resolve('늦은 응답'); });
    await expect(pending).resolves.toBeNull();
  });

  it('새 요청을 보내면 이전 요청은 취소되고 결과가 화면을 덮지 않음', async () => {
    const { result } = renderHook(() => useAiRequest());
    const first = deferred<string>();
    const second = deferred<string>();
    let firstRun!: Promise<string | null>;
    let secondRun!: Promise<string | null>;
    act(() => { firstRun = result.current.run(() => first.promise); });
    act(() => { secondRun = result.current.run(() => second.promise); });
    expect(cancelAiRequest).toHaveBeenCalledTimes(1);

    await act(async () => {
      second.resolve('새 결과');
      first.resolve('예전 결과');
    });
    await expect(secondRun).resolves.toBe('새 결과');
    await expect(firstRun).resolves.toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it('화면을 벗어나면 진행 중인 요청을 중단', () => {
    const { result, unmount } = renderHook(() => useAiRequest());
    act(() => { void result.current.run(() => new Promise<string>(() => undefined)); });
    unmount();
    expect(cancelAiRequest).toHaveBeenCalledTimes(1);
  });

  it('진행 중인 요청이 없으면 취소할 것이 없음', () => {
    const { result } = renderHook(() => useAiRequest());
    act(() => { expect(result.current.cancel()).toBe(false); });
    expect(cancelAiRequest).not.toHaveBeenCalled();
  });
});
