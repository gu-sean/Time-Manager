import { describe, expect, it } from 'vitest';
import { describeError } from './errors';

describe('describeError', () => {
  it('알려진 오류는 무엇을 하면 되는지 쉬운 말로', () => {
    expect(describeError({ name: 'OperationalError', message: 'database is locked' })).toContain('잠겨 있어요');
    expect(describeError({ name: 'PermissionError', message: '[Errno 13] Permission denied' })).toContain('권한');
    expect(describeError({ name: 'OSError', message: '[Errno 28] No space left on device' })).toContain('디스크 공간');
    expect(describeError({ name: 'DatabaseError', message: 'file is not a database' })).toContain('데이터를 읽거나 쓰지 못했어요');
  });

  it('오류 원문·경로·코드는 화면에 내보내지 않음', () => {
    const raw = { name: 'KeyError', message: "'C:\\Users\\me\\AppData\\Roaming\\TimeManager' 0x80070005" };
    const shown = describeError(raw);
    expect(shown).toBe('작업을 완료하지 못했어요. 다시 시도해주세요.');
    expect(shown).not.toMatch(/KeyError|AppData|0x8007/);
  });

  it('값이 없거나 이상해도 문장을 돌려줌', () => {
    expect(describeError(undefined)).toBe('작업을 완료하지 못했어요. 다시 시도해주세요.');
    expect(describeError('문자열 오류')).toBe('작업을 완료하지 못했어요. 다시 시도해주세요.');
  });
});
