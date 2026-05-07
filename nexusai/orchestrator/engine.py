"""
编排引擎核心
负责工作流的执行、Agent 调度、状态管理
包含长链推理（Chain-of-Thought）的任务分解能力
"""

import asyncio
import logging
import time
import uuid
from typing import Optional

from nexusai.agents.base import BaseAgent, TaskResult
from nexusai.core.llm_client import LLMClient
from nexusai.core.token_tracker import TokenTracker
from nexusai.core.event_bus import EventBus, Event, EventType
from nexusai.orchestrator.workflow import (
    Workflow, WorkflowStep, WorkflowStatus, StepStatus,
)
from nexusai.config import settings

logger = logging.getLogger(__name__)


class OrchestratorEngine:
    """
    编排引擎

    核心职责：
    1. 长链推理：通过 CoT 对复杂任务进行语义理解和多步分解
    2. Agent 调度：根据任务类型和 Agent 能力进行智能调度
    3. 状态管理：管理工作流和步骤的执行状态
    4. 并行执行：支持 DAG 中无依赖关系的步骤并行执行
    5. 错误处理：失败重试、降级策略
    """

    def __init__(
        self,
        llm_client: LLMClient,
        token_tracker: TokenTracker,
        event_bus: EventBus,
    ):
        self.llm = llm_client
        self.token_tracker = token_tracker
        self.event_bus = event_bus
        self._agents: dict[str, BaseAgent] = {}
        self._workflows: dict[str, Workflow] = {}
        self._running_tasks: dict[str, asyncio.Task] = {}

    def register_agent(self, agent: BaseAgent):
        """注册 Agent"""
        self._agents[agent.agent_id] = agent
        logger.info(f"Registered agent: {agent.AGENT_NAME} ({agent.agent_id})")

    def get_agent(self, agent_id: str) -> Optional[BaseAgent]:
        return self._agents.get(agent_id)

    async def decompose_task(self, user_request: str) -> list[dict]:
        """
        通过长链推理（Chain-of-Thought）将用户请求分解为子任务

        这是编排引擎的核心能力：理解用户的高层意图，
        通过多步推理将其分解为可执行的子任务序列
        """
        available_agents = [
            {"id": a.agent_id, "name": a.AGENT_NAME, "capabilities": [c.name for c in a.CAPABILITIES]}
            for a in self._agents.values()
        ]

        prompt = f"""你是一个任务编排专家。请将以下用户请求分解为多个可执行的子任务。

用户请求：
{user_request}

可用的 Agent 列表：
{chr(10).join(f'- {a["id"]}: {a["name"]} ({", ".join(a["capabilities"])})' for a in available_agents)}

请使用长链推理，逐步分析：
1. 理解用户的最终目标
2. 识别完成目标所需的关键步骤
3. 确定每个步骤应该由哪个 Agent 执行
4. 分析步骤之间的依赖关系
5. 确定哪些步骤可以并行执行

输出 JSON：
{{
    "understanding": "对用户意图的理解",
    "sub_tasks": [
        {{
            "task_id": "task_1",
            "agent_id": "...",
            "task_type": "...",
            "description": "...",
            "input": {{}},
            "depends_on": [],
            "priority": 1
        }}
    ],
    "estimated_tokens": 0,
    "execution_plan": "执行计划说明"
}}"""

        response = await self.llm.complete(
            prompt=prompt,
            system="你是一个任务编排专家，擅长将复杂任务分解为可执行的子任务序列。",
            use_extended_thinking=True,
            thinking_budget=10000,
            agent_id="orchestrator",
            task_id="decompose",
        )

        import json
        try:
            result = json.loads(response.content)
            return result.get("sub_tasks", [])
        except json.JSONDecodeError:
            logger.error("Failed to parse task decomposition result")
            return []

    async def execute_workflow(self, workflow: Workflow) -> Workflow:
        """
        执行工作流

        按照 DAG 拓扑顺序执行步骤，支持并行执行
        """
        workflow.status = WorkflowStatus.RUNNING
        workflow.started_at = time.time()
        self._workflows[workflow.workflow_id] = workflow

        await self.event_bus.publish(Event(
            event_type=EventType.WORKFLOW_STARTED,
            source="orchestrator",
            workflow_id=workflow.workflow_id,
            payload={"name": workflow.name, "total_steps": len(workflow.steps)},
        ))

        try:
            while not workflow.is_complete():
                ready_steps = workflow.get_ready_steps()
                if not ready_steps:
                    # 检查是否有运行中的步骤
                    running = [s for s in workflow.steps if s.status == StepStatus.RUNNING]
                    if not running:
                        logger.error(f"Workflow {workflow.workflow_id} deadlocked")
                        workflow.status = WorkflowStatus.FAILED
                        break
                    await asyncio.sleep(0.5)
                    continue

                # 并行执行就绪的步骤（受 max_parallel 限制）
                batch = ready_steps[:workflow.max_parallel]
                tasks = [self._execute_step(workflow, step) for step in batch]
                await asyncio.gather(*tasks, return_exceptions=True)

            # 检查是否有失败的步骤
            failed = [s for s in workflow.steps if s.status == StepStatus.FAILED]
            if failed:
                workflow.status = WorkflowStatus.FAILED
            else:
                workflow.status = WorkflowStatus.COMPLETED

        except asyncio.TimeoutError:
            workflow.status = WorkflowStatus.FAILED
            logger.error(f"Workflow {workflow.workflow_id} timed out")
        except Exception as e:
            workflow.status = WorkflowStatus.FAILED
            logger.error(f"Workflow {workflow.workflow_id} failed: {e}", exc_info=True)

        workflow.completed_at = time.time()

        await self.event_bus.publish(Event(
            event_type=EventType.WORKFLOW_COMPLETED if workflow.status == WorkflowStatus.COMPLETED else EventType.WORKFLOW_FAILED,
            source="orchestrator",
            workflow_id=workflow.workflow_id,
            payload={
                "status": workflow.status.value,
                "duration_ms": workflow.duration_ms,
                "progress": workflow.progress,
            },
        ))

        return workflow

    async def _execute_step(self, workflow: Workflow, step: WorkflowStep):
        """执行单个工作流步骤"""
        agent = self._agents.get(step.agent_id)
        if not agent:
            step.status = StepStatus.FAILED
            step.error = f"Agent {step.agent_id} not found"
            return

        step.status = StepStatus.RUNNING
        step.started_at = time.time()

        await self.event_bus.publish(Event(
            event_type=EventType.TASK_STARTED,
            source=step.agent_id,
            task_id=step.step_id,
            workflow_id=workflow.workflow_id,
            payload={"task_type": step.task_type, "step_id": step.step_id},
        ))

        try:
            # 解析输入映射
            resolved_input = self._resolve_input_mapping(step.input_mapping, workflow.context)

            # 构建任务
            task = {
                "task_id": step.step_id,
                "type": step.task_type,
                "input": {**resolved_input, **step.params},
            }

            # 执行
            result = await agent.run_task(task)

            if result.success:
                step.status = StepStatus.COMPLETED
                step.result = result.output
                # 将结果存入工作流上下文，供后续步骤引用
                workflow.context[f"{step.step_id}.output"] = result.output
            else:
                step.status = StepStatus.FAILED
                step.error = result.error

        except Exception as e:
            step.status = StepStatus.FAILED
            step.error = str(e)
            logger.error(f"Step {step.step_id} failed: {e}", exc_info=True)

        step.completed_at = time.time()

        await self.event_bus.publish(Event(
            event_type=EventType.WORKFLOW_STEP_DONE,
            source=step.agent_id,
            task_id=step.step_id,
            workflow_id=workflow.workflow_id,
            payload={
                "status": step.status.value,
                "duration_ms": step.duration_ms,
            },
        ))

    def _resolve_input_mapping(self, mapping: dict, context: dict) -> dict:
        """解析输入映射，将 $step.output 等引用替换为实际值"""
        resolved = {}
        for key, value in mapping.items():
            if isinstance(value, str) and value.startswith("$"):
                ref = value[1:]
                resolved[key] = context.get(ref, value)
            else:
                resolved[key] = value
        return resolved

    async def execute_single_task(
        self,
        agent_id: str,
        task_type: str,
        input_data: dict,
        task_id: str = "",
    ) -> TaskResult:
        """执行单个任务（不走工作流）"""
        agent = self._agents.get(agent_id)
        if not agent:
            return TaskResult(
                task_id=task_id or str(uuid.uuid4())[:8],
                agent_id=agent_id,
                success=False,
                error=f"Agent {agent_id} not found",
            )

        task = {
            "task_id": task_id or str(uuid.uuid4())[:8],
            "type": task_type,
            "input": input_data,
        }
        return await agent.run_task(task)

    def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        return self._workflows.get(workflow_id)

    def list_workflows(self) -> list[dict]:
        return [
            {
                "workflow_id": w.workflow_id,
                "name": w.name,
                "status": w.status.value,
                "progress": w.progress,
                "duration_ms": w.duration_ms,
            }
            for w in self._workflows.values()
        ]

    def list_agents(self) -> list[dict]:
        return [
            {
                "agent_id": a.agent_id,
                "name": a.AGENT_NAME,
                "state": a.state.value,
                "capabilities": [c.name for c in a.CAPABILITIES],
            }
            for a in self._agents.values()
        ]
