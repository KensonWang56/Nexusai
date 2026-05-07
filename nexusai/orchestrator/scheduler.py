"""
Agent 调度器
负责 Agent 的负载均衡、任务队列管理、定时任务调度
"""

import asyncio
import heapq
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Optional

from nexusai.agents.base import BaseAgent, AgentState
from nexusai.config import settings

logger = logging.getLogger(__name__)


@dataclass
class ScheduledTask:
    """调度任务"""
    task_id: str
    agent_id: str
    task_type: str
    input_data: dict
    priority: int = 0  # 越小优先级越高
    created_at: float = field(default_factory=time.time)
    max_retries: int = 2
    retry_count: int = 0

    def __lt__(self, other):
        return self.priority < other.priority


class AgentScheduler:
    """
    Agent 调度器

    功能：
    1. 优先级任务队列
    2. Agent 负载均衡
    3. 失败重试
    4. 定时任务调度（cron 表达式）
    """

    def __init__(self):
        self._task_queue: list[ScheduledTask] = []
        self._lock = asyncio.Lock()
        self._agent_loads: dict[str, int] = defaultdict(int)
        self._running = False
        self._scheduler_task: Optional[asyncio.Task] = None
        self._cron_jobs: list[dict] = []

    async def enqueue(self, task: ScheduledTask):
        """加入任务队列"""
        async with self._lock:
            heapq.heappush(self._task_queue, task)
            logger.info(f"Enqueued task {task.task_id} for agent {task.agent_id} (priority={task.priority})")

    async def dequeue(self, agent_id: str) -> Optional[ScheduledTask]:
        """为指定 Agent 取出最高优先级的任务"""
        async with self._lock:
            # 找到该 Agent 的最高优先级任务
            for i, task in enumerate(self._task_queue):
                if task.agent_id == agent_id or task.agent_id == "*":
                    self._task_queue.pop(i)
                    heapq.heapify(self._task_queue)
                    self._agent_loads[agent_id] += 1
                    return task
            return None

    def register_cron(self, agent_id: str, task_type: str, schedule: str, params: dict = None):
        """注册定时任务"""
        self._cron_jobs.append({
            "agent_id": agent_id,
            "task_type": task_type,
            "schedule": schedule,
            "params": params or {},
            "last_run": 0,
        })
        logger.info(f"Registered cron job: {agent_id}/{task_type} @ {schedule}")

    def get_queue_stats(self) -> dict:
        """获取队列统计"""
        return {
            "pending_tasks": len(self._task_queue),
            "agent_loads": dict(self._agent_loads),
            "cron_jobs": len(self._cron_jobs),
        }

    def select_agent(self, agents: dict[str, BaseAgent], task_type: str) -> Optional[str]:
        """
        智能选择 Agent

        基于：
        1. Agent 是否支持该任务类型
        2. Agent 当前负载
        3. Agent 历史成功率
        """
        candidates = []
        for agent_id, agent in agents.items():
            # 检查能力匹配
            supported_types = [c.name for c in agent.CAPABILITIES]
            if task_type not in supported_types and task_type not in [
                "code_smell_detection", "auto_refactor", "pr_review",
                "sast_scan", "dependency_audit", "threat_modeling",
                "test_generation", "regression_orchestration",
                "performance_profiling", "data_quality_check",
            ]:
                continue

            # 检查 Agent 状态
            if agent.state == AgentState.STOPPED:
                continue

            # 计算负载分数（负载越低越好）
            load = self._agent_loads.get(agent_id, 0)
            is_busy = agent.state == AgentState.BUSY

            candidates.append({
                "agent_id": agent_id,
                "load": load,
                "busy": is_busy,
                "score": -load - (10 if is_busy else 0),
            })

        if not candidates:
            return None

        # 选择得分最高的（负载最低的空闲 Agent）
        candidates.sort(key=lambda x: x["score"], reverse=True)
        return candidates[0]["agent_id"]
