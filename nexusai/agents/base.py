"""
智能体基类
所有专业 Agent 继承此基类，统一生命周期管理和接口规范
"""

import asyncio
import logging
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

from nexusai.core.llm_client import LLMClient, ConversationContext
from nexusai.core.token_tracker import TokenTracker
from nexusai.core.event_bus import EventBus, Event, EventType
from nexusai.core.vector_store import VectorStore
from nexusai.config import settings

logger = logging.getLogger(__name__)


class AgentState(str, Enum):
    """Agent 运行状态"""
    IDLE = "idle"
    BUSY = "busy"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass
class TaskResult:
    """任务执行结果"""
    task_id: str
    agent_id: str
    success: bool
    output: Any = None
    error: Optional[str] = None
    tokens_used: int = 0
    duration_ms: float = 0.0
    metadata: dict = field(default_factory=dict)


@dataclass
class AgentCapability:
    """Agent 能力描述"""
    name: str
    description: str
    input_schema: dict = field(default_factory=dict)
    output_schema: dict = field(default_factory=dict)


class BaseAgent(ABC):
    """
    智能体基类

    提供：
    - 统一的生命周期管理（start / stop / execute）
    - LLM 调用封装（支持长链推理）
    - Token 计量集成
    - 事件发布
    - 向量检索
    - 对话上下文管理
    """

    # 子类必须定义
    AGENT_ID: str = ""
    AGENT_NAME: str = ""
    DESCRIPTION: str = ""
    CAPABILITIES: list[AgentCapability] = []

    def __init__(
        self,
        llm_client: LLMClient,
        token_tracker: TokenTracker,
        event_bus: EventBus,
        vector_store: Optional[VectorStore] = None,
    ):
        self.llm = llm_client
        self.token_tracker = token_tracker
        self.event_bus = event_bus
        self.vector_store = vector_store
        self.state = AgentState.IDLE
        self._context = ConversationContext()
        self._current_task_id: str = ""
        self._start_time: float = 0.0

    @property
    def agent_id(self) -> str:
        return self.AGENT_ID

    @abstractmethod
    def get_system_prompt(self) -> str:
        """返回该 Agent 的系统提示词"""
        ...

    @abstractmethod
    async def execute(self, task: dict) -> TaskResult:
        """
        执行任务（子类实现核心逻辑）

        Args:
            task: 任务描述字典，包含:
                - task_id: 任务 ID
                - type: 任务类型
                - input: 输入数据
                - params: 附加参数

        Returns:
            TaskResult 执行结果
        """
        ...

    async def start(self):
        """启动 Agent"""
        logger.info(f"Agent {self.AGENT_NAME} ({self.AGENT_ID}) starting...")
        self.state = AgentState.IDLE
        self._context.system_prompt = self.get_system_prompt()

        # 发布注册事件
        await self.event_bus.publish(Event(
            event_type=EventType.AGENT_REGISTERED,
            source=self.AGENT_ID,
            payload={"name": self.AGENT_NAME, "capabilities": [c.name for c in self.CAPABILITIES]},
        ))
        logger.info(f"Agent {self.AGENT_NAME} started")

    async def stop(self):
        """停止 Agent"""
        self.state = AgentState.STOPPED
        logger.info(f"Agent {self.AGENT_NAME} stopped")

    async def run_task(self, task: dict) -> TaskResult:
        """
        执行任务的包装方法，处理状态管理和事件发布
        """
        task_id = task.get("task_id", str(uuid.uuid4())[:8])
        self._current_task_id = task_id
        self._start_time = time.monotonic()

        # 状态变更
        self.state = AgentState.BUSY
        await self.event_bus.publish(Event(
            event_type=EventType.TASK_STARTED,
            source=self.AGENT_ID,
            task_id=task_id,
            payload={"task_type": task.get("type", "unknown")},
        ))

        try:
            result = await self.execute(task)
            duration_ms = (time.monotonic() - self._start_time) * 1000
            result.duration_ms = duration_ms

            await self.event_bus.publish(Event(
                event_type=EventType.TASK_COMPLETED,
                source=self.AGENT_ID,
                task_id=task_id,
                payload={
                    "success": result.success,
                    "tokens_used": result.tokens_used,
                    "duration_ms": duration_ms,
                },
            ))

            self.state = AgentState.IDLE
            return result

        except Exception as e:
            duration_ms = (time.monotonic() - self._start_time) * 1000
            self.state = AgentState.ERROR
            logger.error(f"Agent {self.AGENT_ID} task {task_id} failed: {e}", exc_info=True)

            await self.event_bus.publish(Event(
                event_type=EventType.TASK_FAILED,
                source=self.AGENT_ID,
                task_id=task_id,
                payload={"error": str(e), "duration_ms": duration_ms},
            ))

            return TaskResult(
                task_id=task_id,
                agent_id=self.AGENT_ID,
                success=False,
                error=str(e),
                duration_ms=duration_ms,
            )

    async def think(self, prompt: str, budget: int = 8000) -> str:
        """
        调用 LLM 进行长链推理

        Args:
            prompt: 推理输入
            budget: 思考 token 预算

        Returns:
            推理结果文本
        """
        response = await self.llm.complete(
            prompt=prompt,
            system=self.get_system_prompt(),
            context=self._context,
            use_extended_thinking=True,
            thinking_budget=budget,
            agent_id=self.AGENT_ID,
            task_id=self._current_task_id,
        )
        return response.content

    async def reason(self, prompt: str) -> str:
        """
        调用 LLM 进行普通推理（不启用 extended thinking）
        """
        response = await self.llm.complete(
            prompt=prompt,
            system=self.get_system_prompt(),
            context=self._context,
            agent_id=self.AGENT_ID,
            task_id=self._current_task_id,
        )
        return response.content

    async def search_context(self, query: str, top_k: int = 5) -> list[str]:
        """从向量数据库检索相关上下文"""
        if not self.vector_store:
            return []
        results = await self.vector_store.query(query, top_k=top_k)
        return [r.content for r in results]

    async def emit_progress(self, progress: float, message: str = ""):
        """发布进度事件"""
        await self.event_bus.publish(Event(
            event_type=EventType.TASK_PROGRESS,
            source=self.AGENT_ID,
            task_id=self._current_task_id,
            payload={"progress": progress, "message": message},
        ))
