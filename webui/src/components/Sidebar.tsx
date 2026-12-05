import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import Toggle from './Toggle';
import Icon from './Icon';
import type { IconName } from './Icon';
import { focusTimer, phaseSeconds } from '../focusTimerStore';
import { formatClock } from '../time';
import { getCurrentActivity } from '../api';
import { useWindowShown } from '../hooks/useWindowShown';
// exe·트레이와 같은 그림 (작은 크기용)
import brandIcon from '../../../assets/icon-small.svg';
import type { CurrentActivity, DashboardData } from '../types';

const ACTIVITY_POLL_MS = 2500;

const NAV_ITEMS: { key: string; icon: IconName; label: string }[] = [
  { key: 'dashboard', icon: 'dashboard', label: '대시보드' },
  { key: 'inbox', icon: 'inbox', label: '정리함' },
  { key: 'review', icon: 'review', label: '회고' },
  { key: 'rules', icon: 'rules', label: '규칙' },
  { key: 'report', icon: 'report', label: '리포트' },
  { key: 'settings', icon: 'settings', label: '설정' },
];

interface SidebarProps {
  activePage: string;
  onSelectPage: (page: string) => void;
  tracking: boolean;
  onToggleTracking: () => void;
  onPause: (minutes: number | null) => void;
  dashboard: DashboardData | null;
  appVersion?: string;
}

function formatElapsed(seconds: number): string {
  const h = String(Math.floor(seconds / 3600)).padStart(2, '0');
  const m = String(Math.floor((seconds % 3600) / 60)).padStart(2, '0');
  const s = String(seconds % 60).padStart(2, '0');
  return `${h}:${m}:${s}`;
}

/** 실행·일시정지 중인 타이머는 모든 화면에서 보임. */
function TimerChip({ onOpen }: { onOpen: () => void }) {
  const timer = useSyncExternalStore(focusTimer.subscribe, focusTimer.getState);
  const running = timer.endsAt !== null;
  const untouched = !running && timer.phase === 'focus' && timer.remaining === phaseSeconds(timer);
  if (untouched) return null;
  const phase = timer.phase === 'focus' ? '집중' : '휴식';
  const state = running ? '' : timer.remaining === phaseSeconds(timer) ? ' 대기' : ' 일시정지';
  return (
    <button type="button" className={`tm-timer-chip ${timer.phase}`} onClick={onOpen} title="대시보드의 타이머로 이동">
      <span>
        {phase}
        {state}
      </span>
      <strong>{formatClock(timer.remaining)}</strong>
    </button>
  );
}

const PAUSE_CHOICES: { label: string; minutes: number | null }[] = [
  { label: '15분', minutes: 15 },
  { label: '1시간', minutes: 60 },
  { label: '다시 켤 때까지', minutes: null },
];

export default function Sidebar({ activePage, onSelectPage, tracking, onToggleTracking, onPause, dashboard, appVersion }: SidebarProps) {
  // 끄기를 누르면 얼마나 멈출지 고름: 다시 켜는 것을 잊어 하루가 빠지지 않게 함
  const [choosingPause, setChoosingPause] = useState(false);
  const pausedUntil = dashboard?.pausedUntil ?? '';
  // 추적 시간은 시작 시각에서 계산: 창이 숨어 1초 시계를 멈춘 동안에도 시간이 빠지지 않음
  const [startedAt, setStartedAt] = useState(() => Date.now());
  const [now, setNow] = useState(() => Date.now());
  const elapsed = Math.max(0, Math.floor((now - startedAt) / 1000));
  const [activity, setActivity] = useState<CurrentActivity | null>(dashboard?.currentActivity ?? null);
  const wasTracking = useRef(tracking);
  const current = tracking ? activity : null;
  const shown = useWindowShown();

  useEffect(() => {
    if (tracking && !wasTracking.current) {
      const at = Date.now();
      setStartedAt(at);
      setNow(at);
    }
    wasTracking.current = tracking;
  }, [tracking]);

  useEffect(() => {
    if (!tracking || !shown) return;
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [tracking, shown]);

  useEffect(() => {
    if (!tracking || !shown) return; // 멈춘 동안에는 `current` 가 null, 숨어 있으면 볼 사람이 없음
    let cancelled = false;
    const tick = async () => {
      // 한 번 실패는 무시: 연결 문제는 상단 안내가 알림
      const next = await getCurrentActivity().catch(() => null);
      if (!cancelled) setActivity(next);
    };
    tick();
    const id = window.setInterval(tick, ACTIVITY_POLL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, [tracking, shown]);

  return (
    <aside className="tm-sidebar">
      <div className="tm-brand">
        <img className="tm-brand-icon" src={brandIcon} alt="" width={30} height={30} />
        <div>
          <div className="tm-brand-name">Time Manager</div>
          <div className="tm-brand-version">v{appVersion ?? '…'}</div>
        </div>
      </div>

      <nav className="tm-nav-list" aria-label="메인 메뉴">
        {NAV_ITEMS.map((item) => (
          <div
            key={item.key}
            className={`tm-nav-item${activePage === item.key ? ' active' : ''}`}
            role="button"
            tabIndex={0}
            aria-current={activePage === item.key ? 'page' : undefined}
            onClick={() => onSelectPage(item.key)}
            onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelectPage(item.key); } }}
          >
            <Icon name={item.icon} className="tm-nav-icon" />
            <span>{item.label}</span>
          </div>
        ))}
      </nav>

      <div className="tm-now-card">
        <div className="tm-now-label">현재 활동</div>
        {current ? (
          <div className="tm-now-activity">
            <span className="tm-now-dot" style={{ background: current.color }} />
            <span className="tm-now-text" title={current.label}>{current.label}</span>
          </div>
        ) : (
          <div className="tm-now-activity tm-now-idle">
            <span className="tm-now-dot" />
            <span className="tm-now-text">{tracking ? '활동을 기다리는 중' : '일시정지됨'}</span>
          </div>
        )}
      </div>

      <div className="tm-sidebar-spacer" />

      <TimerChip onOpen={() => onSelectPage('dashboard')} />

      {choosingPause && tracking && (
        <div className="tm-pause-choices" role="group" aria-label="일시정지할 시간">
          <span className="tm-pause-title">얼마나 멈출까요?</span>
          <div className="tm-pause-buttons">
            {PAUSE_CHOICES.map((choice) => (
              <button
                key={choice.label}
                className="tm-btn-small tm-btn-ghost"
                type="button"
                onClick={() => {
                  setChoosingPause(false);
                  onPause(choice.minutes);
                }}
              >
                {choice.label}
              </button>
            ))}
            <button className="tm-btn-small tm-btn-ghost" type="button" onClick={() => setChoosingPause(false)}>
              취소
            </button>
          </div>
        </div>
      )}

      <div className="tm-tracker">
        <div className="tm-tracker-left">
          <Toggle
            checked={tracking}
            onChange={(on) => (on ? onToggleTracking() : setChoosingPause((open) => !open))}
            label="활동 추적"
          />
          <span className="tm-tracker-label">
            {tracking ? '추적 중' : pausedUntil ? `${pausedUntil}까지 멈춤` : '일시정지'}
          </span>
        </div>
        <span className="tm-tracker-elapsed">{formatElapsed(elapsed)}</span>
      </div>
    </aside>
  );
}
