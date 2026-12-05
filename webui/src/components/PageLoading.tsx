import { useEffect, useState } from 'react';

/** 화면을 불러오는 동안의 자리 표시.
 *
 * - 보통은 바로 열리므로 잠깐(0.25초) 기다렸다가 보여줌: 화면을 바꿀 때마다 글자가 번쩍이지 않게
 * - 글자 한 줄 대신 카드 모양: 내용이 들어올 자리를 미리 보여 화면이 덜 흔들림
 */
export default function PageLoading({ delayMs = 250 }: { delayMs?: number }) {
  const [visible, setVisible] = useState(delayMs <= 0);
  useEffect(() => {
    if (delayMs <= 0) return;
    const timer = window.setTimeout(() => setVisible(true), delayMs);
    return () => window.clearTimeout(timer);
  }, [delayMs]);

  return (
    <div className="tm-skeleton" role="status" aria-live="polite">
      <span className="tm-visually-hidden">불러오는 중…</span>
      {visible && (
        <div aria-hidden="true">
          <div className="tm-skeleton-row">
            <div className="tm-skeleton-block" />
            <div className="tm-skeleton-block" />
            <div className="tm-skeleton-block" />
          </div>
          <div className="tm-skeleton-block tm-skeleton-wide" />
          <div className="tm-skeleton-row">
            <div className="tm-skeleton-block tm-skeleton-tall" />
            <div className="tm-skeleton-block tm-skeleton-tall" />
          </div>
        </div>
      )}
    </div>
  );
}
