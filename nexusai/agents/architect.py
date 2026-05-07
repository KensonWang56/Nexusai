"""
Architect Agent - 架构设计与决策智能体
负责系统架构设计、技术选型、架构评审、技术债评估
"""

import json
import logging
from typing import Optional

from nexusai.agents.base import BaseAgent, AgentCapability, TaskResult

logger = logging.getLogger(__name__)


class ArchitectAgent(BaseAgent):
    AGENT_ID = "architect"
    AGENT_NAME = "Architect Agent"
    DESCRIPTION = "架构设计与决策智能体，负责系统架构评审、技术选型、技术债评估"
    CAPABILITIES = [
        AgentCapability(
            name="architecture_review",
            description="对系统架构进行评审，识别设计缺陷和改进点",
            input_schema={"codebase_path": "str", "focus_areas": "list[str]"},
            output_schema={"score": "float", "issues": "list", "recommendations": "list"},
        ),
        AgentCapability(
            name="tech_debt_assessment",
            description="评估代码库中的技术债，生成优先级排序的改进清单",
            input_schema={"scan_results": "dict", "team_capacity": "int"},
            output_schema={"debt_items": "list", "priority_matrix": "dict"},
        ),
        AgentCapability(
            name="tech_selection",
            description="基于需求和技术约束进行技术选型分析",
            input_schema={"requirements": "list", "constraints": "list"},
            output_schema={"recommendations": "list", "tradeoffs": "dict"},
        ),
    ]

    def get_system_prompt(self) -> str:
        return """你是一位资深的软件架构师，拥有 15 年以上的大型分布式系统设计经验。

你的核心职责：
1. 架构评审：分析系统架构的合理性、可扩展性、可维护性
2. 技术债评估：识别代码中的架构级技术债，评估影响范围和修复优先级
3. 技术选型：根据业务需求和技术约束，提供技术方案对比和推荐
4. 重构指导：为代码重构提供架构层面的指导和约束

工作原则：
- 始终从系统全局视角思考问题
- 优先考虑可维护性和可扩展性
- 给出的建议必须可执行、可量化
- 使用长链推理（Chain-of-Thought）进行深度分析"""

    async def execute(self, task: dict) -> TaskResult:
        task_type = task.get("type", "unknown")
        task_id = task.get("task_id", "unknown")

        if task_type == "architecture_review":
            return await self._review_architecture(task)
        elif task_type == "tech_debt_assessment":
            return await self._assess_tech_debt(task)
        elif task_type == "tech_selection":
            return await self._tech_selection(task)
        else:
            return await self._generic_analysis(task)

    async def _review_architecture(self, task: dict) -> TaskResult:
        """架构评审"""
        codebase_path = task.get("input", {}).get("codebase_path", "")
        focus_areas = task.get("input", {}).get("focus_areas", ["scalability", "maintainability"])

        # 从向量数据库检索相关架构文档和代码片段
        context_snippets = await self.search_context(
            f"architecture design patterns {codebase_path}", top_k=10
        )
        context_text = "\n---\n".join(context_snippets) if context_snippets else "无历史上下文"

        prompt = f"""请对以下代码库进行架构评审：

代码库路径：{codebase_path}
评审关注点：{', '.join(focus_areas)}

相关上下文：
{context_text}

请按以下格式输出 JSON：
{{
    "overall_score": 0-100,
    "strengths": ["优势1", "优势2"],
    "issues": [
        {{"severity": "high/medium/low", "category": "...", "description": "...", "location": "..."}},
    ],
    "recommendations": [
        {{"priority": 1, "action": "...", "effort": "...", "impact": "..."}},
    ]
}}"""

        await self.emit_progress(0.2, "开始架构评审...")
        response = await self.think(prompt, budget=10000)
        await self.emit_progress(0.8, "评审完成，生成报告...")

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_analysis": response}

        await self.emit_progress(1.0, "架构评审完成")
        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "architecture_review"},
        )

    async def _assess_tech_debt(self, task: dict) -> TaskResult:
        """技术债评估"""
        scan_results = task.get("input", {}).get("scan_results", {})
        team_capacity = task.get("input", {}).get("team_capacity", 5)

        prompt = f"""基于以下代码扫描结果，评估技术债并生成优先级排序的改进清单：

扫描结果：
{json.dumps(scan_results, ensure_ascii=False, indent=2)}

团队可用人力：{team_capacity} 人

请使用长链推理，逐步分析：
1. 识别所有技术债项
2. 评估每项的影响范围（代码行数、模块数）
3. 评估修复难度和风险
4. 基于影响/难度矩阵进行优先级排序
5. 生成可分配给 {team_capacity} 人的迭代计划

输出 JSON 格式：{{
    "debt_items": [{{"id": "...", "name": "...", "severity": "...", "affected_modules": [], "effort_days": 0, "risk": "...", "priority": 0}}],
    "priority_matrix": {{"high_impact_low_effort": [], "high_impact_high_effort": [], "low_impact_low_effort": [], "low_impact_high_effort": []}},
    "sprint_plan": [{{"sprint": 1, "items": [], "total_effort": 0}}]
}}"""

        await self.emit_progress(0.1, "开始技术债评估...")
        response = await self.think(prompt, budget=12000)
        await self.emit_progress(0.9, "评估完成...")

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_analysis": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "tech_debt_assessment"},
        )

    async def _tech_selection(self, task: dict) -> TaskResult:
        """技术选型分析"""
        requirements = task.get("input", {}).get("requirements", [])
        constraints = task.get("input", {}).get("constraints", [])

        prompt = f"""请基于以下需求和约束进行技术选型分析：

需求：
{chr(10).join(f'- {r}' for r in requirements)}

约束条件：
{chr(10).join(f'- {c}' for c in constraints)}

请对比至少 3 个候选方案，从以下维度分析：
- 性能 / 可扩展性 / 社区活跃度 / 学习曲线 / 运维成本 / 团队熟悉度

输出 JSON：{{
    "candidates": [{{"name": "...", "pros": [], "cons": [], "score": 0-100}}],
    "recommendation": "...",
    "tradeoffs": {{}},
    "migration_plan": "..."
}}"""

        response = await self.think(prompt, budget=8000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_analysis": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "tech_selection"},
        )

    async def _generic_analysis(self, task: dict) -> TaskResult:
        """通用架构分析"""
        input_data = task.get("input", {})
        prompt = f"请对以下内容进行架构层面的分析：\n{json.dumps(input_data, ensure_ascii=False)}"

        response = await self.think(prompt)
        return TaskResult(
            task_id=task.get("task_id", ""),
            agent_id=self.AGENT_ID,
            success=True,
            output={"analysis": response},
        )
