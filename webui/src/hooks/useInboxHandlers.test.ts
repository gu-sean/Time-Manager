import { act, renderHook } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import * as api from '../api';
import type { InboxData } from '../types';
import { useInboxHandlers } from './useInboxHandlers';

vi.mock('../api', () => ({
  addManualEntry: vi.fn(),
  addRuleForEvent: vi.fn(),
  deleteEvent: vi.fn(() => Promise.resolve()),
  deleteTargetRecords: vi.fn(),
  getInbox: vi.fn(),
  reclassifyEvent: vi.fn(),
  restoreDeletedEvent: vi.fn(() => Promise.resolve()),
}));

const mocked = vi.mocked(api);

function inbox(query: string): InboxData {
  return { query, category: null } as InboxData;
}

function setup(current: InboxData | null = inbox('')) {
  const setInbox = vi.fn();
  const onRecordsChanged = vi.fn();
  const setToast = vi.fn();
  const showToast = vi.fn();
  const day = { current: '2026-12-03' };
  const { result } = renderHook(() =>
    useInboxHandlers(day, current, setInbox, onRecordsChanged, setToast, showToast),
  );
  return { result, setInbox, onRecordsChanged, setToast, showToast };
}

describe('정리함 기록 삭제와 되돌리기', () => {
  it('삭제하면 목록을 다시 불러오고 "되돌리기" 알림을 띄움', async () => {
    mocked.getInbox.mockResolvedValue(inbox('youtube'));
    const { result, setInbox, onRecordsChanged, showToast } = setup(inbox('youtube'));

    await act(async () => { await result.current.handleDelete(7); });

    expect(mocked.deleteEvent).toHaveBeenCalledWith(7);
    expect(mocked.getInbox).toHaveBeenCalledWith('youtube', null, '2026-12-03'); // 보고 있던 검색 그대로
    expect(setInbox).toHaveBeenCalledWith(inbox('youtube'));
    expect(onRecordsChanged).toHaveBeenCalled();
    expect(showToast).toHaveBeenCalledWith('기록을 삭제했어요.', { label: '되돌리기', run: expect.any(Function) });
  });

  it('알림의 "되돌리기"를 누르면 지운 기록을 복원하고 목록을 다시 불러옴', async () => {
    mocked.getInbox.mockResolvedValue(inbox(''));
    const { result, showToast, setInbox } = setup();
    await act(async () => { await result.current.handleDelete(7); });
    setInbox.mockClear();

    const action = showToast.mock.calls[0][1] as { run: () => void };
    await act(async () => { action.run(); });

    expect(mocked.restoreDeletedEvent).toHaveBeenCalledTimes(1);
    expect(setInbox).toHaveBeenCalledTimes(1);
  });
});

describe('정리함 검색', () => {
  it('늦게 끝난 예전 검색 결과가 새 검색 결과를 덮지 않음', async () => {
    let finishOld!: (data: InboxData) => void;
    mocked.getInbox
      .mockImplementationOnce(() => new Promise<InboxData>((done) => { finishOld = done; }))
      .mockResolvedValueOnce(inbox('카톡'));
    const { result, setInbox } = setup();

    let oldSearch!: Promise<void>;
    act(() => { oldSearch = result.current.handleSearch('유튜브', null); });
    await act(async () => { await result.current.handleSearch('카톡', null); });
    await act(async () => { finishOld(inbox('유튜브')); await oldSearch; });

    expect(setInbox).toHaveBeenCalledTimes(1);
    expect(setInbox).toHaveBeenCalledWith(inbox('카톡'));
  });
});
