from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from time_manager.formatting import _day_label, _display_label, _format_seconds, _report_period_for_label, _truncate
from time_manager.models import Category

from ._shared import WebApiBase, _clamp_day


def _week_change_text(seconds: int) -> str:
    if abs(seconds) < 60:
        return "지난주 같은 시점과 같음"
    return f"지난주 같은 시점보다 {_format_seconds(abs(seconds))} {'증가' if seconds > 0 else '감소'}"


class ReportMixin(WebApiBase):
    REPORT_RANGE_LABELS = ("최근 7일", "최근 30일", "이번 달")
    _WEEKDAY_LABELS = ("월", "화", "수", "목", "금", "토", "일")

    def _build_report(self, start_day: date, end_day: date, period: str) -> dict[str, Any]:
        rows = self.store.summaries_between(start_day, end_day)
        # 시각별 합계와 요일×시각 히트맵을 한 번에 (기록을 한 번만 읽음)
        hourly_rows, heat_grid = self.store.hour_breakdown_between(start_day, end_day)
        weekdays = self.store.weekday_summaries_between(start_day, end_day)
        top_targets = self.store.top_targets_for_period(start_day, end_day, limit=5)
        progress = self.store.weekly_progress(
            self.settings.weekly_goal_minutes, self.settings.daily_goal_minutes,
            goal_weekdays=set(self.settings.goal_weekdays),
        )
        change = progress.productive_seconds - progress.previous_productive_seconds

        active_days = [row for row in rows if row.total_seconds > 0]
        if active_days:
            average_score = round(sum(row.productivity_score for row in active_days) / len(active_days))
            weakest_day = min(active_days, key=lambda row: row.productivity_score)
            worst_hour = max(hourly_rows, key=lambda row: row.unproductive_seconds) if hourly_rows else None
            if worst_hour and worst_hour.unproductive_seconds > 0:
                # 점수는 다른 화면(대시보드·추세)과 같게 "점"
                insight_main = (
                    f"평균 생산성 점수는 {average_score}점이에요. 가장 약한 날은 {_day_label(date.fromisoformat(str(weakest_day.day)))}"
                    f" {weakest_day.productivity_score}점이고, 비생산 피크는 {worst_hour.hour}시예요."
                )
            else:
                insight_main = f"평균 생산성 점수는 {average_score}점이에요. 뚜렷한 비생산 피크 시간은 없어요."
        else:
            insight_main = "아직 기록이 없어요."

        if len(rows) >= 2:
            last_row, prev_row = rows[-1], rows[-2]
            if end_day == date.today():
                # 끝나지 않은 오늘은 어제의 같은 시각까지와 비교
                subject, same = "어제 같은 시각보다", "어제 같은 시각과"
                earlier = self.store.category_totals_before(
                    datetime.combine(end_day - timedelta(days=1), datetime.now().time())
                )
                before_productive, before_unproductive = earlier[Category.PRODUCTIVE], earlier[Category.UNPRODUCTIVE]
            else:
                subject, same = f"{end_day.month}월 {end_day.day}일은 전날보다", f"{end_day.month}월 {end_day.day}일은 전날과"
                before_productive, before_unproductive = prev_row.productive_seconds, prev_row.unproductive_seconds

            def _signed(seconds: int) -> str:
                sign = "+" if seconds >= 0 else "-"
                return f"{sign}{abs(seconds) // 60}분"

            productive_change = last_row.productive_seconds - before_productive
            unproductive_change = last_row.unproductive_seconds - before_unproductive
            if abs(productive_change) < 60 and abs(unproductive_change) < 60:
                # "+0분, +0분" 대신 (리포트 "기간 요약" 에 보이는 문장)
                insight_sub = f"{same} 생산·비생산 시간이 거의 같아요. "
            else:
                insight_sub = (
                    f"{subject} 생산 시간 {_signed(productive_change)}, "
                    f"비생산 시간 {_signed(unproductive_change)}이에요. "
                )
        else:
            insight_sub = ""
        if hourly_rows:
            worst_hour2 = max(hourly_rows, key=lambda row: row.unproductive_seconds)
            insight_sub += (
                f"{worst_hour2.hour}시 전후에 비생산 시간이 가장 많았어요. 이 시간대의 상위 활동을 먼저 점검해보세요."
                if worst_hour2.unproductive_seconds > 0
                else "뚜렷한 비생산 피크 시간은 아직 없어요."
            )
        else:
            insight_sub += "아직 기록이 없어요."

        weekly_distractions = [row for row in top_targets if row.category == Category.UNPRODUCTIVE][:3]
        if weekly_distractions:
            coaching = f"자주 반복된 비생산 활동은 '{_truncate(_display_label(weekly_distractions[0].label), 30)}'이에요."
        else:
            coaching = "뚜렷한 반복 비생산 활동은 아직 없어요."
        if hourly_rows:
            worst_hour3 = max(hourly_rows, key=lambda row: row.unproductive_seconds)
            if worst_hour3.unproductive_seconds > 0:
                coaching += f" {worst_hour3.hour}시 전후의 사용 패턴을 먼저 점검해보세요."

        active_weekdays = [row for row in weekdays if row.productive_seconds + row.unproductive_seconds + row.neutral_seconds > 0]
        if active_weekdays:
            weakest_weekday = max(active_weekdays, key=lambda row: row.unproductive_seconds)
            if weakest_weekday.unproductive_seconds > 0:
                weekday_text = (
                    f"{self._WEEKDAY_LABELS[weakest_weekday.weekday]}요일에 비생산 시간이 가장 많았어요 "
                    f"(합계 {_format_seconds(weakest_weekday.unproductive_seconds)})."
                )
            else:
                strongest_weekday = max(active_weekdays, key=lambda row: row.productive_seconds)
                weekday_text = f"{self._WEEKDAY_LABELS[strongest_weekday.weekday]}요일의 생산 흐름이 가장 안정적이에요."
        else:
            weekday_text = "아직 기록이 없어요."

        weekday_peak = max((row.productive_seconds for row in weekdays), default=0) or 1
        weekday_bars = [
            {
                "day": self._WEEKDAY_LABELS[row.weekday],
                "seconds": row.productive_seconds,
                "pct": round((row.productive_seconds / weekday_peak) * 100),
                "isWeekend": row.weekday >= 5,
            }
            for row in weekdays
        ]

        trend = [{"date": row.day, "score": row.productivity_score} for row in rows if row.total_seconds > 0]

        peak_cell = max((value for row in heat_grid for value in row), default=0) or 1
        heatmap = [
            {
                "day": self._WEEKDAY_LABELS[weekday],
                "cells": [round(seconds / peak_cell, 3) for seconds in heat_grid[weekday]],
                "seconds": list(heat_grid[weekday]),
            }
            for weekday in range(7)
        ]

        daily = [
            {
                "day": row.day,
                "total": _format_seconds(row.total_seconds),
                "prod": _format_seconds(row.productive_seconds),
                "score": row.productivity_score,
            }
            for row in reversed(rows)
        ]

        peak_top = max((row.seconds for row in top_targets), default=0) or 1
        top_activities = [
            {
                "name": _display_label(row.label),
                "time": _format_seconds(row.seconds),
                "ratio": row.seconds / peak_top,
                "color": {"productive": "#128C6E", "unproductive": "#D58528", "neutral": "#7A82D6"}[row.category.value],
            }
            for row in top_targets
        ]

        return {
            "period": period,
            "periodOptions": list(self.REPORT_RANGE_LABELS),
            "startIso": start_day.isoformat(),
            "endIso": end_day.isoformat(),
            "weeklyScorePct": round(progress.progress_ratio * 100),
            "weeklyProgressText": (
                f"{_format_seconds(progress.productive_seconds)} / {_format_seconds(progress.weekly_goal_minutes * 60)} "
                f"({round(progress.progress_ratio * 100)}%) · 일간 목표 달성 {progress.achieved_days}일 · "
                f"{_week_change_text(change)}"
            ),
            "coachingText": coaching,
            "weekdayText": weekday_text,
            "weekdayBars": weekday_bars,
            "insightMain": insight_main,
            "insightSub": insight_sub,
            "trend": trend,
            "heatmap": heatmap,
            "daily": daily,
            "topActivities": top_activities,
        }

    def get_report(self, period: str = "최근 7일") -> dict[str, Any]:
        today = date.today()
        start_day, end_day = _report_period_for_label(period, today)
        return self._build_report(start_day, end_day, period)

    def get_report_range(self, start_iso: str, end_iso: str) -> dict[str, Any]:
        try:
            start_day = _clamp_day(date.fromisoformat(start_iso))
            end_day = _clamp_day(date.fromisoformat(end_iso))
        except (TypeError, ValueError):
            return {**self.get_report(), "error": "날짜 형식이 올바르지 않아요."}
        if start_day > end_day:
            return {**self.get_report(), "error": "시작일이 종료일보다 늦을 수 없어요."}
        label = f"{start_day.strftime('%m/%d')}–{end_day.strftime('%m/%d')}"
        return self._build_report(start_day, end_day, label)
