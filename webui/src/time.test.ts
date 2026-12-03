import { describe, expect, it } from 'vitest';
import { formatClock, formatDuration, formatHours, hourRange, parseIsoDate, shortDate } from './time';

describe('formatDuration', () => {
  it('0초 이하는 0분, 1분이 안 되면 1분 미만', () => {
    expect(formatDuration(0)).toBe('0분');
    expect(formatDuration(-5)).toBe('0분');
    expect(formatDuration(59)).toBe('1분 미만');
  });

  it('분과 시간으로 나누고 남는 초는 버림', () => {
    expect(formatDuration(60)).toBe('1분');
    expect(formatDuration(59 * 60 + 59)).toBe('59분');
    expect(formatDuration(3600)).toBe('1시간');
    expect(formatDuration(3600 + 30 * 60 + 40)).toBe('1시간 30분');
  });
});

describe('formatHours', () => {
  it('소수 첫째 자리 시간, 아주 짧아도 0.1', () => {
    expect(formatHours(0)).toBe('0');
    expect(formatHours(3 * 3600 + 33 * 60)).toBe('3.6');
    expect(formatHours(45 * 60)).toBe('0.8');
    expect(formatHours(10)).toBe('0.1');
  });
});

describe('formatClock', () => {
  it('남은 시간을 두 자리 분:초로', () => {
    expect(formatClock(249)).toBe('04:09');
    expect(formatClock(0)).toBe('00:00');
    expect(formatClock(25 * 60)).toBe('25:00');
  });
});

describe('날짜', () => {
  it('YYYY-MM-DD 를 UTC 가 아닌 이 PC 날짜로 읽음 (하루 밀리지 않음)', () => {
    const date = parseIsoDate('2026-12-03');
    expect([date.getFullYear(), date.getMonth(), date.getDate()]).toEqual([2026, 11, 3]);
  });

  it('짧은 날짜에 요일을 붙이고, 읽을 수 없으면 원래 문자열 그대로', () => {
    expect(shortDate('2026-11-26')).toBe('11/26 (목)');
    expect(shortDate('2026-12-03')).toBe('12/3 (목)');
    expect(shortDate('어제')).toBe('어제');
  });

  it('한 시간 구간', () => {
    expect(hourRange(14)).toBe('14시–15시');
  });
});
