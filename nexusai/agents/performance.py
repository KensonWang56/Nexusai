"""
Performance Agent - 性能分析与优化建议智能体
性能剖析、瓶颈定位、优化方案生成
"""

import json
import logging
from typing import Optional

from nexusai.agents.base import BaseAgent, AgentCapability, TaskResult

logger = logging.getLogger(__name__)


class PerformanceAgent(BaseAgent):
    AGENT_ID = "performance"
    AGENT_NAME = "Performance Agent"
    DESCRIPTION = "性能分析与优化建议智能体，自动定位瓶颈并生成优化方案"
    CAPABILITIES = [
        AgentCapability(
            name="performance_profiling",
            description="分析代码性能瓶颈，定位热点函数",
            input_schema={"code": "str", "profile_data": "dict"},
            output_schema={"bottlenecks": "list", "hotspots": "list"},
        ),
        AgentCapability(
            name="optimization_suggestions",
            description="基于性能分析结果生成优化建议",
            input_schema={"bottlenecks": "list", "constraints": "dict"},
            output_schema={"suggestions": "list", "estimated_improvement": "float"},
        ),
        AgentCapability(
            name="database_query_optimization",
            description="分析和优化数据库查询",
            input_schema={"queries": "list", "schema": "dict"},
            output_schema={"optimized_queries": "list", "index_suggestions": "list"},
        ),
    ]

    def get_system_prompt(self) -> str:
        return """你是一位性能优化专家，精通系统性能分析和优化技术。

你的核心职责：
1. 性能剖析：分析代码和系统性能数据，定位性能瓶颈
2. 瓶颈定位：识别 CPU 密集、IO 密集、内存泄漏等性能问题
3. 优化方案：生成具体的优化建议和代码修改方案

优化原则：
- 数据驱动：基于实际性能数据做决策
- 渐进优化：先优化最大的瓶颈
- 权衡取舍：考虑性能与可维护性的平衡
- 基准测试：优化前后都要有量化对比"""

    async def execute(self, task: dict) -> TaskResult:
        task_type = task.get("type", "unknown")
        task_id = task.get("task_id", "unknown")

        handler_map = {
            "performance_profiling": self._profile_performance,
            "optimization_suggestions": self._generate_suggestions,
            "database_query_optimization": self._optimize_queries,
        }
        handler = handler_map.get(task_type, self._generic_perf_task)
        return await handler(task)

    async def _profile_performance(self, task: dict) -> TaskResult:
        """性能剖析"""
        code = task.get("input", {}).get("code", "")
        profile_data = task.get("input", {}).get("profile_data", {})

        prompt = f"""请分析以下代码的性能特征：

代码：
```python
{code}
```

性能数据：
{json.dumps(profile_data, ensure_ascii=False, indent=2)}

请识别：
1. CPU 密集型操作
2. IO 密集型操作
3. 内存使用热点
4. 潜在的 N+1 查询问题
5. 不必要的循环和重复计算

输出 JSON：
{{
    "overall_score": 0-100,
    "bottlenecks": [
        {{
            "type": "cpu/io/memory/database",
            "location": "...",
            "severity": "high/medium/low",
            "description": "...",
            "estimated_impact": "..."
        }}
    ],
    "hotspots": [
        {{"function": "...", "file": "...", "line": 0, "time_percentage": 0.0}}
    ]
}}"""

        response = await self.think(prompt, budget=10000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_profile": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "performance_profiling"},
        )

    async def _generate_suggestions(self, task: dict) -> TaskResult:
        """生成优化建议"""
        bottlenecks = task.get("input", {}).get("bottlenecks", [])
        constraints = task.get("input", {}).get("constraints", {})

        prompt = f"""请基于以下性能瓶颈生成优化建议：

瓶颈列表：
{json.dumps(bottlenecks, ensure_ascii=False, indent=2)}

约束条件：
{json.dumps(constraints, ensure_ascii=False, indent=2)}

请为每个瓶颈提供：
1. 具体的优化方案
2. 优化后的代码示例
3. 预期的性能提升
4. 实施难度和风险

输出 JSON：
{{
    "suggestions": [
        {{
            "bottleneck_id": "...",
            "optimization_type": "...",
            "description": "...",
            "code_example": "...",
            "estimated_improvement": "50% faster",
            "difficulty": "easy/medium/hard",
            "risks": []
        }}
    ],
    "total_estimated_improvement": "..."
}}"""

        response = await self.think(prompt, budget=10000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_suggestions": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "optimization_suggestions"},
        )

    async def _optimize_queries(self, task: dict) -> TaskResult:
        """数据库查询优化"""
        queries = task.get("input", {}).get("queries", [])
        schema = task.get("input", {}).get("schema", {})

        prompt = f"""请分析和优化以下数据库查询：

表结构：
{json.dumps(schema, ensure_ascii=False, indent=2)}

查询列表：
{json.dumps(queries, ensure_ascii=False, indent=2)}

请：
1. 识别慢查询
2. 建议索引
3. 优化查询语句
4. 识别 N+1 查询问题

输出 JSON：
{{
    "optimized_queries": [
        {{
            "original": "...",
            "optimized": "...",
            "explanation": "...",
            "estimated_speedup": "..."
        }}
    ],
    "index_suggestions": [
        {{"table": "...", "columns": [], "type": "btree/hash/gin/gist", "reason": "..."}}
    ]
}}"""

        response = await self.think(prompt, budget=8000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_optimization": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "database_query_optimization"},
        )

    async def _generic_perf_task(self, task: dict) -> TaskResult:
        input_data = task.get("input", {})
        prompt = f"请分析以下性能问题：\n{json.dumps(input_data, ensure_ascii=False)}"
        response = await self.think(prompt)
        return TaskResult(
            task_id=task.get("task_id", ""),
            agent_id=self.AGENT_ID,
            success=True,
            output={"analysis": response},
        )
