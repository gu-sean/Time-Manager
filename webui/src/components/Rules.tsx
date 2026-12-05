import { useEffect, useState } from 'react';
import {
  dismissRuleSuggestion,
  getDismissedSuggestions,
  previewAiRequest,
  previewRuleReapply,
  reapplyRules,
  restoreRuleSuggestion,
} from '../api';
import { useAiRequest } from '../hooks/useAiRequest';
import { AiFailure, AiPreview, AiProgress } from './AiRequestControls';
import type { AIRuleSuggestion, AIRuleSuggestionsResult, RuleItem, RuleReapplyPreview, RuleSuggestion, RulesData } from '../types';
import Icon from './Icon';

const PAGE_SIZE = 20;
const TYPE_OPTIONS = ['도메인', '앱 이름', '창 제목 키워드'];
const CATEGORY_OPTIONS = ['생산적', '비생산적', '중립', '기록 제외'];

const CATEGORY_COLORS: Record<string, [string, string]> = {
  생산적: ['var(--tm-pill-productive-bg)', 'var(--tm-pill-productive-fg)'],
  비생산적: ['var(--tm-pill-unproductive-bg)', 'var(--tm-pill-unproductive-fg)'],
  중립: ['var(--tm-pill-neutral-bg)', 'var(--tm-pill-neutral-fg)'],
  '기록 제외': ['var(--tm-pill-excluded-bg)', 'var(--tm-pill-excluded-fg)'],
};

interface RulesProps {
  data: RulesData;
  onAdd: (ruleType: string, category: string, value: string) => void;
  onUpdate: (oldKey: string, oldValue: string, ruleType: string, category: string, value: string) => void;
  onDelete: (key: string, value: string) => void;
  onGetSuggestions: () => Promise<RuleSuggestion[]>;
  onApplySuggestion: (target: string, category: string) => Promise<RulesData>;
  external: boolean;
  onGetAiSuggestions: (requestId: string, builtin: boolean) => Promise<AIRuleSuggestionsResult>;
  onReapplied: (message: string) => void;
}

interface EditTarget {
  key: string;
  value: string;
}

function RuleSuggestions({
  external,
  onGetSuggestions,
  onGetAiSuggestions,
  onApplySuggestion,
}: Pick<RulesProps, 'external' | 'onGetSuggestions' | 'onGetAiSuggestions' | 'onApplySuggestion'>) {
  const [suggestions, setSuggestions] = useState<RuleSuggestion[] | null>(null);
  const [recommendations, setRecommendations] = useState<Record<string, AIRuleSuggestion>>({});
  const [analysis, setAnalysis] = useState<{ source: string; skipped: number; excluded: number } | null>(null);
  const [hidden, setHidden] = useState<string[]>([]);
  const [showHidden, setShowHidden] = useState(false);
  const request = useAiRequest();
  const [error, setError] = useState('');
  const [offerBuiltin, setOfferBuiltin] = useState(false);
  const [pending, setPending] = useState<string | null>(null);
  const [confirmAll, setConfirmAll] = useState(false);
  const [applyingAll, setApplyingAll] = useState(false);
  const [applied, setApplied] = useState('');

  useEffect(() => {
    let cancelled = false;
    onGetSuggestions().then((result) => {
      if (!cancelled) setSuggestions(result);
    });
    getDismissedSuggestions().then((result) => {
      if (!cancelled) setHidden(result);
    });
    return () => {
      cancelled = true;
    };
  }, [onGetSuggestions]);

  const recommend = async (builtin = false) => {
    setError('');
    setOfferBuiltin(false);
    // 이전 응답은 제거: 새 응답으로 착각하지 않게 함
    setRecommendations({});
    setAnalysis(null);
    setConfirmAll(false);
    setApplied('');
    try {
      const result = await request.run((requestId) => onGetAiSuggestions(requestId, builtin));
      if (!result) return;
      setRecommendations(Object.fromEntries(result.items.map((item) => [item.target, item])));
      setAnalysis(result.error ? null : { source: result.source, skipped: result.skipped, excluded: result.excluded });
      setError(result.error);
      setOfferBuiltin(result.canFallback);
    } catch {
      setError('분석 중 오류가 발생했어요.');
      setOfferBuiltin(external);
    }
  };

  const cancel = () => {
    if (!request.cancel()) return;
    setError('분석을 취소했어요.');
    setOfferBuiltin(external);
  };

  const removeRow = (target: string) => {
    setSuggestions((prev) => (prev ? prev.filter((s) => s.target !== target) : prev));
  };

  /** 계속 숨김. "중립으로 두기" 선택도 이 방식으로 기억. */
  const dismiss = async (target: string) => {
    setPending(target);
    try {
      setHidden(await dismissRuleSuggestion(target));
      removeRow(target);
    } finally {
      setPending(null);
    }
  };

  const unhide = async (target: string) => {
    setHidden(await restoreRuleSuggestion(target));
    setSuggestions(await onGetSuggestions());
  };

  const apply = async (target: string, category: string) => {
    setPending(target);
    try {
      const result = await onApplySuggestion(target, category);
      if (result.error) {
        setError(result.error);
        setOfferBuiltin(false);
      } else removeRow(target);
    } finally {
      setPending(null);
    }
  };

  // "중립"은 일괄 등록 제외: 중립 유지 = 추천 숨김이므로 하나씩 선택
  const recommendedRules = (suggestions ?? []).flatMap((s) => {
    const category = recommendations[s.target]?.category;
    return category === 'productive' || category === 'unproductive' ? [{ target: s.target, name: s.displayTarget, category }] : [];
  });

  const applyAll = async () => {
    setConfirmAll(false);
    setApplyingAll(true);
    setError('');
    const failed: string[] = [];
    let done = 0;
    try {
      // 하나씩 실행: 호출마다 규칙 파일을 다시 씀
      for (const rule of recommendedRules) {
        const result = await onApplySuggestion(rule.target, rule.category);
        if (result.error) failed.push(result.error);
        else {
          done += 1;
          removeRow(rule.target);
        }
      }
    } finally {
      setApplyingAll(false);
      setApplied(done ? `추천 ${done}개를 규칙으로 등록했어요.` : '');
      if (failed.length) setError(failed.join(' '));
    }
  };

  if (!suggestions) return null;

  return (
    <div className="tm-card">
      <div className="tm-rule-list-head" style={{ marginBottom: 6 }}>
        <div className="tm-card-title">분류 제안</div>
        <button
          className="tm-btn-small tm-btn-primary"
          type="button"
          onClick={() => recommend()}
          disabled={request.loading || suggestions.length === 0}
        >
          {request.loading ? (
            '분석 중…'
          ) : analysis ? (
            '다시 분석'
          ) : (
            <span className="tm-btn-with-icon">
              <Icon name="sparkle" size={14} />
              맞춤 추천 받기
            </span>
          )}
        </button>
      </div>
      <div className="tm-note" style={{ marginBottom: 10 }}>
        자주 쓴 앱·사이트 중 규칙이 없는 것이에요. 분류를 누르면 규칙이 돼요.{' '}
        {external && '맞춤 추천을 받으면 앱·사이트 이름이 AI 서버로 보내져요.'}
        {analysis && ` (${analysis.source})`}
      </div>
      {external && suggestions.length > 0 && <AiPreview load={() => previewAiRequest('suggestions')} />}
      {request.loading && <AiProgress elapsed={request.elapsed} external={external} onCancel={cancel} />}
      {error && <AiFailure message={error} onUseBuiltin={offerBuiltin ? () => recommend(true) : undefined} />}
      {suggestions.length === 0 && <div className="tm-empty-row">제안할 항목이 없어요.</div>}
      {analysis && analysis.skipped > 0 && (
        <div className="tm-note" style={{ marginBottom: 4 }}>
          {analysis.skipped}개 항목은 판단할 근거가 부족해 추천하지 않았어요.
        </div>
      )}
      {analysis && analysis.excluded > 0 && (
        <div className="tm-note" style={{ marginBottom: 4 }}>
          {analysis.excluded}개 항목은 전송 제외 목록에 있어 보내지 않았어요.
        </div>
      )}
      {applied && (
        <div role="status" style={{ fontSize: 12, fontWeight: 700, color: 'var(--tm-ok)', marginBottom: 6 }}>
          {applied}
        </div>
      )}
      {recommendedRules.length > 1 && !confirmAll && (
        <button
          className="tm-btn-small tm-btn-ghost"
          type="button"
          style={{ marginBottom: 8 }}
          disabled={applyingAll || pending !== null}
          onClick={() => setConfirmAll(true)}
        >
          {applyingAll ? '등록 중…' : `추천대로 모두 등록 (${recommendedRules.length}개)`}
        </button>
      )}
      {confirmAll && (
        <div className="tm-rule-offer" style={{ marginTop: 0, marginBottom: 8 }}>
          <span>
            {recommendedRules.map((rule) => `${rule.name} → ${rule.category === 'productive' ? '생산적' : '비생산적'}`).join(', ')}
          </span>
          <span style={{ display: 'flex', gap: 6 }}>
            <button className="tm-btn-small tm-btn-primary" type="button" onClick={applyAll}>
              이대로 등록
            </button>
            <button className="tm-btn-small tm-btn-ghost" type="button" onClick={() => setConfirmAll(false)}>
              취소
            </button>
          </span>
        </div>
      )}
      {suggestions.map((s) => {
        const recommended = recommendations[s.target];
        const buttonClass = (category: string) =>
          `tm-btn-small ${recommended?.category === category ? 'tm-btn-primary' : 'tm-btn-ghost'}`;
        return (
          <div
            key={s.target}
            style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 0', borderTop: '1px solid var(--tm-line)', flexWrap: 'wrap' }}
          >
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--tm-ink)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {s.displayTarget} <span style={{ fontWeight: 500, color: 'var(--tm-muted)' }}>· {s.timeLabel}</span>
              </div>
              {recommended && (
                <div style={{ fontSize: 11, color: 'var(--tm-ink-4)' }}>
                  <b>{recommended.categoryLabel} 추천</b>
                  {recommended.reason && ` · ${recommended.reason}`}
                </div>
              )}
            </div>
            {(['productive', 'unproductive'] as const).map((category) => (
              <button
                key={category}
                className={buttonClass(category)}
                type="button"
                aria-label={`${s.displayTarget} ${category === 'productive' ? '생산적' : '비생산적'}으로 등록`}
                disabled={applyingAll || pending === s.target}
                onClick={() => apply(s.target, category)}
              >
                {category === 'productive' ? '생산적' : '비생산적'}
              </button>
            ))}
            <button
              className={recommended?.category === 'neutral' ? buttonClass('neutral') : 'tm-btn-small tm-btn-quiet'}
              type="button"
              aria-label={`${s.displayTarget} 중립으로 두고 제안 숨기기`}
              disabled={applyingAll || pending === s.target}
              onClick={() => dismiss(s.target)}
            >
              {recommended?.category === 'neutral' ? '중립으로 두기' : '무시'}
            </button>
          </div>
        );
      })}
      {hidden.length > 0 && (
        <div style={{ marginTop: 8, borderTop: '1px solid var(--tm-line)', paddingTop: 8 }}>
          <button
            className="tm-btn-small tm-btn-ghost"
            type="button"
            aria-expanded={showHidden}
            onClick={() => setShowHidden((value) => !value)}
          >
            숨긴 항목 {hidden.length}개 {showHidden ? '닫기' : '보기'}
          </button>
          {showHidden &&
            hidden.map((name) => (
              <div key={name} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '6px 0' }}>
                <span style={{ flex: 1, fontSize: 12, color: 'var(--tm-ink-3)' }}>{name}</span>
                <button className="tm-btn-small tm-btn-ghost" type="button" aria-label={`${name} 다시 제안받기`} onClick={() => unhide(name)}>
                  되돌리기
                </button>
              </div>
            ))}
        </div>
      )}
    </div>
  );
}

function RuleReapply({ onApplied }: { onApplied: (message: string) => void }) {
  const [preview, setPreview] = useState<RuleReapplyPreview | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const run = async (work: () => Promise<void>) => {
    setBusy(true);
    setError('');
    try {
      await work();
    } catch {
      setError('지난 기록을 처리하지 못했어요. 다시 시도해주세요.');
    } finally {
      setBusy(false);
    }
  };

  const check = () =>
    run(async () => {
      setMessage('');
      setPreview(await previewRuleReapply());
    });

  const apply = () =>
    run(async () => {
      const result = await reapplyRules();
      setPreview(null);
      setError(result.error);
      setMessage(result.message);
      if (!result.error) onApplied(result.message);
    });

  return (
    <div className="tm-card">
      <div className="tm-rule-list-head" style={{ marginBottom: 6 }}>
        <div className="tm-card-title">지난 기록에도 적용</div>
        <button className="tm-btn-small tm-btn-ghost" type="button" disabled={busy} onClick={check}>
          {busy && !preview ? '확인 중…' : '바뀔 내용 보기'}
        </button>
      </div>
      <div className="tm-settings-help tm-wide">
        지금 규칙으로 지난 기록의 분류를 다시 맞춰요. 직접 바꾼 분류는 그대로 둬요.
      </div>
      {error && <div className="tm-rule-error" role="alert" style={{ marginTop: 8 }}>{error}</div>}
      {message && (
        <div role="status" style={{ fontSize: 12, fontWeight: 700, color: 'var(--tm-ok)', marginTop: 8, wordBreak: 'break-all' }}>
          {message}
        </div>
      )}
      {preview && preview.count === 0 && <div className="tm-empty-row">바뀌는 기록이 없어요.</div>}
      {preview && preview.count > 0 && (
        <div style={{ marginTop: 8 }}>
          <div role="status" style={{ fontSize: 12, fontWeight: 700, color: 'var(--tm-ink)' }}>
            전체 기간의 {preview.count}건({preview.timeLabel})이 바뀌어요.
          </div>
          {preview.items.map((item) => (
            <div key={`${item.target}:${item.from}:${item.to}`} className="tm-reapply-row">
              <span className="tm-ellipsis" title={item.target}>{item.target}</span>
              <span>
                {item.from} → <b>{item.to}</b>
              </span>
              <span>
                {item.count}건 · {item.timeLabel}
              </span>
            </div>
          ))}
          {preview.more > 0 && <div className="tm-settings-help">그 밖의 {preview.more}개 항목도 함께 바뀌어요.</div>}
          <div className="tm-settings-help tm-wide" style={{ marginTop: 8 }}>
            적용 직전 상태를 자동으로 백업해요. 되돌리려면 설정의 백업 복원에서 그 파일을 선택하세요(규칙과 설정도 그때로
            돌아가요).
          </div>
          <div style={{ display: 'flex', gap: 6, marginTop: 8 }}>
            <button className="tm-btn-small tm-btn-primary" type="button" disabled={busy} onClick={apply}>
              {busy ? '적용 중…' : `${preview.count}건 적용`}
            </button>
            <button className="tm-btn-small tm-btn-ghost" type="button" disabled={busy} onClick={() => setPreview(null)}>
              취소
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default function Rules({
  data,
  onAdd,
  onUpdate,
  onDelete,
  onGetSuggestions,
  onApplySuggestion,
  external,
  onGetAiSuggestions,
  onReapplied,
}: RulesProps) {
  const [ruleType, setRuleType] = useState(TYPE_OPTIONS[0]);
  const [category, setCategory] = useState(CATEGORY_OPTIONS[0]);
  const [value, setValue] = useState('');
  const [editing, setEditing] = useState<EditTarget | null>(null);
  const [page, setPage] = useState(0);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);

  const pageCount = Math.max(1, Math.ceil(data.items.length / PAGE_SIZE));

  const currentPage = Math.min(page, pageCount - 1);
  const pageItems = data.items.slice(currentPage * PAGE_SIZE, currentPage * PAGE_SIZE + PAGE_SIZE);

  const resetForm = () => {
    setEditing(null);
    setRuleType(TYPE_OPTIONS[0]);
    setCategory(CATEGORY_OPTIONS[0]);
    setValue('');
  };

  const startEdit = (rule: RuleItem) => {
    setEditing({ key: rule.key, value: rule.value });
    setRuleType(rule.ruleType);
    setCategory(rule.category);
    setValue(rule.value);
  };

  const submit = () => {
    const trimmed = value.trim();
    if (!trimmed) return;
    if (editing) {
      onUpdate(editing.key, editing.value, ruleType, category, trimmed);
    } else {
      onAdd(ruleType, category, trimmed);
    }
    resetForm();
  };

  return (
    <div className="tm-page">
      <RuleSuggestions
        external={external}
        onGetSuggestions={onGetSuggestions}
        onGetAiSuggestions={onGetAiSuggestions}
        onApplySuggestion={onApplySuggestion}
      />

      <div className="tm-card">
        <div className="tm-card-title" style={{ marginBottom: 13 }}>
          {editing ? '규칙 수정' : '규칙 편집기'}
        </div>
        <div className="tm-rule-form">
          <label className="tm-visually-hidden" htmlFor="rule-type">규칙 유형</label>
          <select id="rule-type" className="tm-select" value={ruleType} onChange={(e) => setRuleType(e.target.value)}>
            {TYPE_OPTIONS.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
          <label className="tm-visually-hidden" htmlFor="rule-category">분류</label>
          <select id="rule-category" className="tm-select" value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORY_OPTIONS.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
          <input
            id="rule-value"
            className="tm-rule-input"
            placeholder="값 입력 (예: github.com)"
            aria-label="규칙 값"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') submit();
              if (e.key === 'Escape' && editing) resetForm();
            }}
          />
          <button className="tm-btn-small tm-btn-primary" type="button" onClick={submit}>
            {editing ? '저장' : '+ 추가'}
          </button>
          {editing && (
            <button className="tm-btn-small tm-btn-ghost" type="button" onClick={resetForm}>
              취소
            </button>
          )}
        </div>
        {editing && (
          <div className="tm-rule-edit-hint">
            '{editing.value}' 규칙을 수정하는 중이에요. 값을 바꾸고 저장하세요.
          </div>
        )}
        {data.error && <div className="tm-rule-error">{data.error}</div>}
      </div>

      {/* 규칙이 바뀌면 이전 미리보기는 버림 */}
      <RuleReapply key={data.items.map((rule) => `${rule.key}:${rule.value}`).join('|')} onApplied={onReapplied} />

      <div className="tm-card">
        <div className="tm-rule-list-head">
          <div className="tm-card-title">등록된 규칙 목록</div>
          <span className="tm-note">전체 {data.total}개</span>
        </div>
        {data.items.length === 0 && <div className="tm-empty-row">등록된 규칙이 없어요.</div>}
        {pageItems.map((rule) => {
          const [bg, fg] = CATEGORY_COLORS[rule.category] ?? CATEGORY_COLORS['중립'];
          const isEditing = editing?.key === rule.key && editing?.value === rule.value;
          return (
            <div
              className={`tm-rule-row tm-rule-row-clickable${isEditing ? ' editing' : ''}`}
              key={`${rule.key}:${rule.value}`}
              role="button"
              tabIndex={0}
              aria-label={`${rule.displayValue ?? rule.value} 규칙 수정`}
              aria-pressed={isEditing}
              onClick={() => startEdit(rule)}
              onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); startEdit(rule); } }}
            >
              <span style={{ fontSize: 12, fontWeight: 800, color: 'var(--tm-muted)' }} aria-hidden="true">{rule.priority}</span>
              <span className="tm-rule-row-type">{rule.ruleType}</span>
              <span className="tm-rule-row-value" title={rule.value}>{rule.displayValue ?? rule.value}</span>
              <span className="tm-cat-pill" style={{ background: bg, color: fg }}>
                {rule.category}
              </span>
              <button
                className={`tm-rule-row-delete${confirmDelete === `${rule.key}:${rule.value}` ? ' confirming' : ''}`}
                type="button"
                aria-label={
                  confirmDelete === `${rule.key}:${rule.value}` ? `${rule.displayValue ?? rule.value} 규칙 삭제 확인` : `${rule.displayValue ?? rule.value} 규칙 삭제`
                }
                title="삭제"
                onBlur={() => setConfirmDelete(null)}
                onKeyDown={(e) => {
                  e.stopPropagation(); // 행도 Enter·Space 에 반응함
                  if (e.key === 'Escape') setConfirmDelete(null);
                }}
                onClick={(e) => {
                  e.stopPropagation();
                  const id = `${rule.key}:${rule.value}`;
                  if (confirmDelete !== id) {
                    setConfirmDelete(id);
                    e.currentTarget.focus(); // 다른 곳을 누르면 취소되도록 포커스
                    return;
                  }
                  setConfirmDelete(null);
                  if (isEditing) resetForm();
                  onDelete(rule.key, rule.value);
                }}
              >
                {confirmDelete === `${rule.key}:${rule.value}` ? '삭제?' : <Icon name="trash" size={15} />}
              </button>
            </div>
          );
        })}
        {pageCount > 1 && (
          <div className="tm-pagination">
            <button
              className="tm-page-btn"
              type="button"
              onClick={() => setPage(Math.max(0, currentPage - 1))}
              disabled={currentPage === 0}
            >
              ‹ 이전
            </button>
            <span className="tm-page-status">
              {currentPage + 1} / {pageCount} 페이지
            </span>
            <button
              className="tm-page-btn"
              type="button"
              onClick={() => setPage(Math.min(pageCount - 1, currentPage + 1))}
              disabled={currentPage === pageCount - 1}
            >
              다음 ›
            </button>
          </div>
        )}
        <div className="tm-note" style={{ marginTop: 11 }}>
          규칙을 누르면 위에서 고칠 수 있어요. 위에 있는 규칙이 먼저 적용돼요.
        </div>
      </div>
    </div>
  );
}
