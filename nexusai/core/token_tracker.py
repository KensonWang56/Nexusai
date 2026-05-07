"""
Token 计量与监控模块
实时追踪每个 Agent、每个任务的 Token 消耗
支持日维度聚合、告警、Prometheus 指标导出
"""

import asyncio
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Optional

from nexusai.config import settings

logger = logging.getLogger(__name__)


@dataclass
class TokenUsage:
    """单次 Token 使用记录"""
    agent_id: str
    task_id: str
    input_tokens: int
    output_tokens: int
    cache_creation_tokens: int = 0
    cache_read_tokens: int = 0
    model: str = ""
    latency_ms: float = 0.0
    timestamp: float = field(default_factory=time.time)

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass
class DailyStats:
    """日维度统计"""
    date: str
    total_input: int = 0
    total_output: int = 0
    total_cache_creation: int = 0
    total_cache_read: int = 0
    request_count: int = 0
    avg_latency_ms: float = 0.0
    per_agent: dict = field(default_factory=lambda: defaultdict(lambda: {
        "input": 0, "output": 0, "count": 0
    }))

    @property
    def total_tokens(self) -> int:
        return self.total_input + self.total_output

    @property
    def cache_hit_rate(self) -> float:
        total = self.total_cache_creation + self.total_cache_read
        if total == 0:
            return 0.0
        return self.total_cache_read / total


class TokenTracker:
    """
    Token 计量追踪器
    - 实时记录每次 LLM 调用的 Token 消耗
    - 按 Agent / 任务 / 日维度聚合统计
    - 超预算告警
    - 导出 Prometheus 指标
    """

    def __init__(self):
        self._lock = asyncio.Lock()
        self._today: str = date.today().isoformat()
        self._daily_stats: DailyStats = DailyStats(date=self._today)
        self._history: list[DailyStats] = []
        self._recent_usages: list[TokenUsage] = []
        self._max_recent = 1000
        self._alert_callbacks: list = []

    def on_alert(self, callback):
        """注册告警回调"""
        self._alert_callbacks.append(callback)

    async def track(
        self,
        agent_id: str,
        task_id: str,
        input_tokens: int,
        output_tokens: int,
        cache_creation_tokens: int = 0,
        cache_read_tokens: int = 0,
        model: str = "",
        latency_ms: float = 0.0,
    ):
        """记录一次 Token 消耗"""
        usage = TokenUsage(
            agent_id=agent_id,
            task_id=task_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_creation_tokens=cache_creation_tokens,
            cache_read_tokens=cache_read_tokens,
            model=model,
            latency_ms=latency_ms,
        )

        async with self._lock:
            # 检查是否跨日
            today = date.today().isoformat()
            if today != self._today:
                self._history.append(self._daily_stats)
                self._today = today
                self._daily_stats = DailyStats(date=today)

            # 更新日统计
            stats = self._daily_stats
            stats.total_input += input_tokens
            stats.total_output += output_tokens
            stats.total_cache_creation += cache_creation_tokens
            stats.total_cache_read += cache_read_tokens
            stats.request_count += 1
            # 更新平均延迟
            stats.avg_latency_ms = (
                (stats.avg_latency_ms * (stats.request_count - 1) + latency_ms)
                / stats.request_count
            )
            # 按 Agent 统计
            stats.per_agent[agent_id]["input"] += input_tokens
            stats.per_agent[agent_id]["output"] += output_tokens
            stats.per_agent[agent_id]["count"] += 1

            # 记录最近使用
            self._recent_usages.append(usage)
            if len(self._recent_usages) > self._max_recent:
                self._recent_usages = self._recent_usages[-self._max_recent:]

            # 检查预算告警
            await self._check_budget_alert(stats)

    async def _check_budget_alert(self, stats: DailyStats):
        """检查是否触发预算告警"""
        usage_ratio = stats.total_tokens / settings.token.daily_budget
        if usage_ratio >= settings.token.alert_threshold:
            alert_msg = (
                f"[Token Alert] Daily usage at {usage_ratio:.1%} "
                f"({stats.total_tokens:,} / {settings.token.daily_budget:,})"
            )
            logger.warning(alert_msg)
            for cb in self._alert_callbacks:
                try:
                    await cb(alert_msg, stats)
                except Exception as e:
                    logger.error(f"Alert callback failed: {e}")

    def get_today_stats(self) -> DailyStats:
        """获取今日统计"""
        return self._daily_stats

    def get_history(self, days: int = 30) -> list[DailyStats]:
        """获取历史统计"""
        return self._history[-days:]

    def get_recent_usages(self, limit: int = 50) -> list[TokenUsage]:
        """获取最近的使用记录"""
        return self._recent_usages[-limit:]

    def get_agent_ranking(self) -> list[tuple[str, int]]:
        """获取 Agent Token 消耗排行"""
        agent_totals = defaultdict(int)
        for agent_id, data in self._daily_stats.per_agent.items():
            agent_totals[agent_id] += data["input"] + data["output"]
        return sorted(agent_totals.items(), key=lambda x: x[1], reverse=True)

    def get_cumulative_total(self) -> int:
        """获取累计 Token 消耗"""
        total = self._daily_stats.total_tokens
        for stats in self._history:
            total += stats.total_tokens
        return total

    def export_prometheus_metrics(self) -> str:
        """导出 Prometheus 格式指标"""
        stats = self._daily_stats
        lines = [
            f"# HELP nexusai_token_total Total tokens consumed today",
            f"# TYPE nexusai_token_total counter",
            f"nexusai_token_total{{type=\"input\"}} {stats.total_input}",
            f"nexusai_token_total{{type=\"output\"}} {stats.total_output}",
            f"# HELP nexusai_token_requests_total Total LLM requests today",
            f"# TYPE nexusai_token_requests_total counter",
            f"nexusai_token_requests_total {stats.request_count}",
            f"# HELP nexusai_token_avg_latency_ms Average latency in ms",
            f"# TYPE nexusai_token_avg_latency_ms gauge",
            f"nexusai_token_avg_latency_ms {stats.avg_latency_ms:.2f}",
            f"# HELP nexusai_cache_hit_rate Cache hit rate",
            f"# TYPE nexusai_cache_hit_rate gauge",
            f"nexusai_cache_hit_rate {stats.cache_hit_rate:.4f}",
        ]
        for agent_id, data in stats.per_agent.items():
            lines.append(
                f'nexusai_agent_tokens{{agent="{agent_id}",type="input"}} {data["input"]}'
            )
            lines.append(
                f'nexusai_agent_tokens{{agent="{agent_id}",type="output"}} {data["output"]}'
            )
        return "\n".join(lines)
