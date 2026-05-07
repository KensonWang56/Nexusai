"""
事件总线模块
基于 Redis Pub/Sub 实现 Agent 间的异步消息通信
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Callable, Coroutine, Optional

import redis.asyncio as aioredis

from nexusai.config import settings

logger = logging.getLogger(__name__)


class EventType(str, Enum):
    """事件类型枚举"""
    # 任务生命周期
    TASK_CREATED = "task.created"
    TASK_ASSIGNED = "task.assigned"
    TASK_STARTED = "task.started"
    TASK_PROGRESS = "task.progress"
    TASK_COMPLETED = "task.completed"
    TASK_FAILED = "task.failed"
    TASK_CANCELLED = "task.cancelled"

    # Agent 状态
    AGENT_REGISTERED = "agent.registered"
    AGENT_HEARTBEAT = "agent.heartbeat"
    AGENT_BUSY = "agent.busy"
    AGENT_IDLE = "agent.idle"

    # 工作流
    WORKFLOW_STARTED = "workflow.started"
    WORKFLOW_STEP_DONE = "workflow.step_done"
    WORKFLOW_COMPLETED = "workflow.completed"
    WORKFLOW_FAILED = "workflow.failed"

    # 系统
    ALERT = "system.alert"
    METRIC = "system.metric"


@dataclass
class Event:
    """事件数据结构"""
    event_type: str
    source: str  # 发送方 Agent ID
    payload: dict = field(default_factory=dict)
    task_id: str = ""
    workflow_id: str = ""
    timestamp: float = field(default_factory=time.time)
    event_id: str = ""

    def __post_init__(self):
        if not self.event_id:
            import uuid
            self.event_id = str(uuid.uuid4())[:8]

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_json(cls, data: str) -> "Event":
        d = json.loads(data)
        return cls(**d)


EventHandler = Callable[[Event], Coroutine[Any, Any, None]]


class EventBus:
    """
    事件总线
    - 基于 Redis Pub/Sub 的发布订阅
    - 支持事件过滤和路由
    - 支持死信队列
    """

    def __init__(self):
        self._redis: Optional[aioredis.Redis] = None
        self._handlers: dict[str, list[EventHandler]] = {}
        self._global_handlers: list[EventHandler] = []
        self._channel = "nexusai:events"
        self._running = False
        self._listener_task: Optional[asyncio.Task] = None

    async def connect(self):
        """建立 Redis 连接"""
        self._redis = aioredis.from_url(
            settings.redis.url,
            max_connections=settings.redis.max_connections,
            decode_responses=True,
        )
        await self._redis.ping()
        logger.info("EventBus connected to Redis")

    async def disconnect(self):
        """断开连接"""
        self._running = False
        if self._listener_task:
            self._listener_task.cancel()
        if self._redis:
            await self._redis.close()
        logger.info("EventBus disconnected")

    def subscribe(self, event_type: str, handler: EventHandler):
        """订阅特定事件类型"""
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)

    def subscribe_all(self, handler: EventHandler):
        """订阅所有事件"""
        self._global_handlers.append(handler)

    async def publish(self, event: Event):
        """发布事件"""
        if not self._redis:
            await self.connect()

        message = event.to_json()
        await self._redis.publish(self._channel, message)
        logger.debug(f"Published event: {event.event_type} from {event.source}")

        # 本地分发也触发
        await self._dispatch(event)

    async def start_listening(self):
        """启动事件监听"""
        if not self._redis:
            await self.connect()

        self._running = True
        self._listener_task = asyncio.create_task(self._listen_loop())
        logger.info("EventBus listener started")

    async def _listen_loop(self):
        """监听循环"""
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(self._channel)

        try:
            while self._running:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=1.0,
                )
                if message and message["type"] == "message":
                    try:
                        event = Event.from_json(message["data"])
                        await self._dispatch(event)
                    except Exception as e:
                        logger.error(f"Failed to process event: {e}")
        finally:
            await pubsub.unsubscribe(self._channel)
            await pubsub.close()

    async def _dispatch(self, event: Event):
        """分发事件到处理器"""
        handlers = self._handlers.get(event.event_type, [])
        all_handlers = handlers + self._global_handlers

        for handler in all_handlers:
            try:
                await handler(event)
            except Exception as e:
                logger.error(f"Handler error for {event.event_type}: {e}")

    async def get_pending_events(self, queue_name: str = "dead_letter") -> list[Event]:
        """获取死信队列中的事件"""
        if not self._redis:
            return []
        key = f"nexusai:{queue_name}"
        events = []
        while True:
            data = await self._redis.lpop(key)
            if not data:
                break
            events.append(Event.from_json(data))
        return events
