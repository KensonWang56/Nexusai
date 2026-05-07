"""
LLM 统一调用客户端
封装 Anthropic API 调用，支持长链推理、流式输出、自动重试
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import AsyncIterator, Optional

import anthropic

from nexusai.config import settings

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """LLM 响应封装"""
    content: str
    thinking: Optional[str] = None
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0
    model: str = ""
    latency_ms: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass
class ConversationContext:
    """对话上下文管理"""
    messages: list = field(default_factory=list)
    system_prompt: str = ""
    total_input_tokens: int = 0
    total_output_tokens: int = 0

    def add_user_message(self, content: str):
        self.messages.append({"role": "user", "content": content})

    def add_assistant_message(self, content: str):
        self.messages.append({"role": "assistant", "content": content})

    def get_messages_for_api(self) -> list:
        return self.messages.copy()


class LLMClient:
    """
    LLM 统一调用客户端
    - 支持 Anthropic Claude API
    - 支持长链推理（Extended Thinking）
    - 支持 Prompt Caching
    - 自动重试与降级
    - Token 计量
    """

    def __init__(self):
        self._client = anthropic.AsyncAnthropic(
            api_key=settings.llm.api_key,
            timeout=settings.llm.timeout,
            max_retries=settings.llm.max_retries,
        )
        self._token_tracker = None  # 延迟注入，避免循环依赖

    def set_token_tracker(self, tracker):
        self._token_tracker = tracker

    async def complete(
        self,
        prompt: str,
        system: str = "",
        context: Optional[ConversationContext] = None,
        use_extended_thinking: bool = False,
        thinking_budget: Optional[int] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        agent_id: str = "unknown",
        task_id: str = "unknown",
    ) -> LLMResponse:
        """
        发送补全请求

        Args:
            prompt: 用户输入
            system: 系统提示词
            context: 对话上下文（用于多轮对话）
            use_extended_thinking: 是否启用长链推理
            thinking_budget: 思考 token 预算
            temperature: 温度参数
            max_tokens: 最大输出 token 数
            agent_id: 调用方 Agent ID
            task_id: 关联任务 ID

        Returns:
            LLMResponse 封装对象
        """
        start_time = time.monotonic()

        # 构建消息列表
        if context:
            messages = context.get_messages_for_api()
            messages.append({"role": "user", "content": prompt})
            if not system and context.system_prompt:
                system = context.system_prompt
        else:
            messages = [{"role": "user", "content": prompt}]

        # 系统提示词（支持 Prompt Caching）
        system_blocks = []
        if system:
            system_blocks.append({
                "type": "text",
                "text": system,
                "cache_control": {"type": "ephemeral"}
            })

        # 构建请求参数
        kwargs = {
            "model": settings.llm.model,
            "max_tokens": max_tokens or settings.llm.max_tokens,
            "temperature": temperature if temperature is not None else settings.llm.temperature,
            "top_p": settings.llm.top_p,
            "messages": messages,
        }
        if system_blocks:
            kwargs["system"] = system_blocks

        # 长链推理配置
        if use_extended_thinking and settings.llm.extended_thinking:
            kwargs["thinking"] = {
                "type": "enabled",
                "budget_tokens": thinking_budget or settings.llm.thinking_budget,
            }
            kwargs["temperature"] = 1  # thinking 模式必须为 1

        try:
            response = await self._client.messages.create(**kwargs)
            latency_ms = (time.monotonic() - start_time) * 1000

            # 解析响应
            content_text = ""
            thinking_text = None
            for block in response.content:
                if block.type == "text":
                    content_text = block.text
                elif block.type == "thinking":
                    thinking_text = block.thinking

            result = LLMResponse(
                content=content_text,
                thinking=thinking_text,
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
                cache_creation_input_tokens=getattr(response.usage, "cache_creation_input_tokens", 0),
                cache_read_input_tokens=getattr(response.usage, "cache_read_input_tokens", 0),
                model=response.model,
                latency_ms=latency_ms,
            )

            # 记录 Token 消耗
            if self._token_tracker:
                await self._token_tracker.track(
                    agent_id=agent_id,
                    task_id=task_id,
                    input_tokens=result.input_tokens,
                    output_tokens=result.output_tokens,
                    cache_creation_tokens=result.cache_creation_input_tokens,
                    cache_read_tokens=result.cache_read_input_tokens,
                    model=result.model,
                    latency_ms=latency_ms,
                )

            logger.info(
                f"LLM call completed | agent={agent_id} task={task_id} "
                f"input={result.input_tokens} output={result.output_tokens} "
                f"cache_hit={result.cache_read_input_tokens > 0} "
                f"latency={latency_ms:.0f}ms"
            )

            return result

        except anthropic.RateLimitError:
            logger.warning(f"Rate limited, falling back to {settings.llm.fallback_model}")
            kwargs["model"] = settings.llm.fallback_model
            response = await self._client.messages.create(**kwargs)
            latency_ms = (time.monotonic() - start_time) * 1000

            return LLMResponse(
                content=response.content[0].text,
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
                model=response.model,
                latency_ms=latency_ms,
            )

        except Exception as e:
            logger.error(f"LLM call failed: {e}", exc_info=True)
            raise

    async def complete_stream(
        self,
        prompt: str,
        system: str = "",
        agent_id: str = "unknown",
        task_id: str = "unknown",
    ) -> AsyncIterator[str]:
        """流式输出模式"""
        messages = [{"role": "user", "content": prompt}]

        system_blocks = []
        if system:
            system_blocks.append({
                "type": "text",
                "text": system,
                "cache_control": {"type": "ephemeral"}
            })

        kwargs = {
            "model": settings.llm.model,
            "max_tokens": settings.llm.max_tokens,
            "messages": messages,
        }
        if system_blocks:
            kwargs["system"] = system_blocks

        total_input = 0
        total_output = 0

        async with self._client.messages.stream(**kwargs) as stream:
            async for text in stream.text_stream:
                yield text

            final = await stream.get_final_message()
            total_input = final.usage.input_tokens
            total_output = final.usage.output_tokens

        if self._token_tracker:
            await self._token_tracker.track(
                agent_id=agent_id,
                task_id=task_id,
                input_tokens=total_input,
                output_tokens=total_output,
                model=settings.llm.model,
            )

    async def count_tokens(self, text: str) -> int:
        """估算 token 数量（简化实现）"""
        # 实际应使用 tiktoken 或 Anthropic 的 count_tokens API
        return len(text) // 4

    async def health_check(self) -> bool:
        """健康检查"""
        try:
            response = await self._client.messages.create(
                model=settings.llm.fallback_model,
                max_tokens=10,
                messages=[{"role": "user", "content": "ping"}],
            )
            return len(response.content) > 0
        except Exception as e:
            logger.error(f"LLM health check failed: {e}")
            return False
