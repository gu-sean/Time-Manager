from __future__ import annotations

from typing import Any

from time_manager.formatting import _display_label, _format_seconds, _truncate
from time_manager.models import Category

from ._shared import CATEGORY_COLORS, WebApiBase, _CATEGORY_LABELS, _day_totals, _parse_day


class ReviewMixin(WebApiBase):
    def get_review(self, date_iso: str | None = None) -> dict[str, Any]:
        selected_day = _parse_day(date_iso)
        totals = _day_totals(self.store, selected_day)
        total_seconds = sum(totals.values())
        segments = []
        if total_seconds > 0:
            for category in (Category.PRODUCTIVE, Category.UNPRODUCTIVE, Category.NEUTRAL):
                seconds = totals[category]
                if seconds <= 0:
                    continue
                segments.append(
                    {
                        "category": category.value,
                        "label": _CATEGORY_LABELS[category],
                        "color": CATEGORY_COLORS[category],
                        "pct": round((seconds / total_seconds) * 100),
                        "time": _format_seconds(seconds),
                    }
                )

        review = self.store.daily_review(selected_day)
        flow = self.store.day_flow(selected_day)

        highlights = [
            self._review_highlight("생산", "var(--tm-pill-productive-bg)", "var(--tm-pill-productive-fg)", "가장 많이 쓴 생산 활동", review.strongest_productive, "#128C6E"),
            self._review_highlight("주의", "var(--tm-pill-unproductive-bg)", "var(--tm-pill-unproductive-fg)", "가장 큰 방해 요소", review.largest_distraction, "#D58528"),
            self._review_highlight("정리", "var(--tm-pill-neutral-bg)", "var(--tm-pill-neutral-fg)", "정리가 필요한 중립 활동", review.unresolved_candidate, "#7A82D6",
                                   empty_value="정리할 항목 없음"),
        ]

        if review.largest_distraction:
            suggestion = f"'{_truncate(_display_label(review.largest_distraction.label), 34)}' 사용 시간을 줄일 규칙이나 업무 시간 패턴을 먼저 점검하세요."
        elif review.unresolved_candidate:
            suggestion = "중립 활동을 분류하면 다음 회고가 더 또렷해져요."
        elif review.strongest_productive:
            suggestion = "생산적인 흐름이 안정적이에요. 같은 시간대의 활동 패턴을 유지해보세요."
        else:
            suggestion = "아직 기록이 없어요."

        if flow.sessions:
            flow_stats = [
                {"label": "이어서 한 활동", "value": str(len(flow.sessions)), "unit": "개"},
                {"label": "앱·사이트 바꿈", "value": str(flow.target_switches), "unit": "회"},
                {"label": "분류 바뀜", "value": str(flow.category_switches), "unit": "회"},
            ]
            if flow.longest_productive:
                flow_stats.append({"label": "가장 길게 이어진 생산", "value": _format_seconds(flow.longest_productive.seconds), "unit": ""})
            if flow.longest_unproductive:
                flow_stats.append({"label": "가장 길게 이어진 비생산", "value": _format_seconds(flow.longest_unproductive.seconds), "unit": ""})
            flow_payload = {"empty": False, "note": "", "stats": flow_stats}
        else:
            flow_payload = {"empty": True, "note": "아직 기록이 없어요.", "stats": []}

        focus_sessions = flow.focus_sessions(min_seconds=25 * 60)
        if focus_sessions:
            total_focus = sum(session.seconds for session in focus_sessions)
            deepest = max(focus_sessions, key=lambda session: session.seconds)
            label = _truncate(_display_label(deepest.primary_label), 24) if deepest.primary_label else "생산 활동"
            focus_payload = {
                "empty": False,
                "note": f"가장 깊은 몰입 · {label}",
                "stats": [
                    {"label": "25분 넘게 집중", "value": str(len(focus_sessions)), "unit": "회"},
                    {"label": "집중한 시간", "value": _format_seconds(total_focus), "unit": ""},
                    {"label": "가장 긴 집중", "value": _format_seconds(deepest.seconds), "unit": ""},
                ],
            }
        elif flow.deepest_focus:
            focus_payload = {
                "empty": False,
                "note": "25분 이상 이어진 집중 구간은 아직 없어요.",
                "stats": [{"label": "가장 길게 이어진 생산", "value": _format_seconds(flow.deepest_focus.seconds), "unit": ""}],
            }
        else:
            focus_payload = {"empty": True, "note": "아직 기록이 없어요.", "stats": []}

        return {
            "composition": {"total": _format_seconds(total_seconds), "segments": segments},
            "highlights": highlights,
            "suggestion": suggestion,
            "flow": flow_payload,
            "focus": focus_payload,
        }

    @staticmethod
    def _review_highlight(
        tag: str, t_bg: str, t_fg: str, title: str, row, accent: str, empty_value: str = "기록 없음"
    ) -> dict[str, Any]:
        if row is None:
            return {"tag": tag, "tBg": t_bg, "tFg": t_fg, "title": title, "value": empty_value, "time": "", "color": accent, "empty": True}
        return {"tag": tag, "tBg": t_bg, "tFg": t_fg, "title": title, "value": _truncate(_display_label(row.label), 30), "time": _format_seconds(row.seconds), "color": accent, "empty": False}
