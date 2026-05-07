"""
Data Pipeline Agent - 数据流处理与 ETL 编排智能体
数据清洗、ETL 编排、数据质量校验
"""

import json
import logging
from typing import Optional

from nexusai.agents.base import BaseAgent, AgentCapability, TaskResult

logger = logging.getLogger(__name__)


class DataPipelineAgent(BaseAgent):
    AGENT_ID = "data_pipeline"
    AGENT_NAME = "Data Pipeline Agent"
    DESCRIPTION = "数据流处理与 ETL 编排智能体，负责数据清洗、ETL 编排、质量校验"
    CAPABILITIES = [
        AgentCapability(
            name="data_quality_check",
            description="检查数据质量，识别异常值、缺失值、重复数据",
            input_schema={"data_sample": "list", "schema": "dict"},
            output_schema={"quality_score": "float", "issues": "list"},
        ),
        AgentCapability(
            name="etl_pipeline_design",
            description="设计 ETL 数据管道",
            input_schema={"source": "dict", "destination": "dict", "transformations": "list"},
            output_schema={"pipeline_dag": "dict", "code": "str"},
        ),
        AgentCapability(
            name="data_transformation",
            description="生成数据转换代码",
            input_schema={"input_schema": "dict", "output_schema": "dict", "rules": "list"},
            output_schema={"transform_code": "str", "test_cases": "list"},
        ),
    ]

    def get_system_prompt(self) -> str:
        return """你是一位数据工程专家，精通数据管道设计、ETL 编排和数据质量管理。

你的核心职责：
1. 数据质量检查：识别数据中的异常值、缺失值、格式错误、重复数据
2. ETL 管道设计：设计高效、可靠的数据抽取-转换-加载管道
3. 数据转换：生成数据清洗和转换的代码

数据工程原则：
- 数据质量优先：在数据进入分析流程前确保质量
- 幂等性：ETL 任务应该可重复执行且结果一致
- 可观测性：每个环节都应该有监控和日志
- 容错性：处理异常数据时不应中断整个管道"""

    async def execute(self, task: dict) -> TaskResult:
        task_type = task.get("type", "unknown")
        task_id = task.get("task_id", "unknown")

        handler_map = {
            "data_quality_check": self._check_data_quality,
            "etl_pipeline_design": self._design_etl_pipeline,
            "data_transformation": self._generate_transformation,
        }
        handler = handler_map.get(task_type, self._generic_data_task)
        return await handler(task)

    async def _check_data_quality(self, task: dict) -> TaskResult:
        """数据质量检查"""
        data_sample = task.get("input", {}).get("data_sample", [])
        schema = task.get("input", {}).get("schema", {})

        prompt = f"""请检查以下数据的质量：

数据 Schema：
{json.dumps(schema, ensure_ascii=False, indent=2)}

数据样本（前 20 条）：
{json.dumps(data_sample[:20], ensure_ascii=False, indent=2)}

请检查：
1. 缺失值分析
2. 异常值检测
3. 数据类型一致性
4. 格式规范性
5. 重复数据检测
6. 业务规则校验

输出 JSON：
{{
    "quality_score": 0-100,
    "total_records": 0,
    "issues": [
        {{
            "type": "missing_value/outlier/format_error/duplicate/rule_violation",
            "column": "...",
            "count": 0,
            "severity": "high/medium/low",
            "description": "...",
            "sample_values": [],
            "suggested_fix": "..."
        }}
    ],
    "recommendations": ["数据质量改进建议"]
}}"""

        response = await self.think(prompt, budget=8000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_report": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "data_quality_check"},
        )

    async def _design_etl_pipeline(self, task: dict) -> TaskResult:
        """设计 ETL 管道"""
        source = task.get("input", {}).get("source", {})
        destination = task.get("input", {}).get("destination", {})
        transformations = task.get("input", {}).get("transformations", [])

        prompt = f"""请设计一个 ETL 数据管道：

数据源：
{json.dumps(source, ensure_ascii=False, indent=2)}

目标：
{json.dumps(destination, ensure_ascii=False, indent=2)}

转换需求：
{json.dumps(transformations, ensure_ascii=False, indent=2)}

请输出：
1. 管道 DAG（有向无环图）描述
2. 每个节点的详细配置
3. Python 实现代码（使用 Apache Airflow 或 Prefect）

输出 JSON：
{{
    "pipeline_dag": {{
        "nodes": [{{"id": "...", "type": "extract/transform/load", "config": {{}}}}],
        "edges": [{{"from": "...", "to": "..."}}]
    }},
    "code": "完整的 Python ETL 代码",
    "schedule": "cron 表达式",
    "monitoring_config": {{}}
}}"""

        response = await self.think(prompt, budget=10000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_design": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "etl_pipeline_design"},
        )

    async def _generate_transformation(self, task: dict) -> TaskResult:
        """生成数据转换代码"""
        input_schema = task.get("input", {}).get("input_schema", {})
        output_schema = task.get("input", {}).get("output_schema", {})
        rules = task.get("input", {}).get("rules", [])

        prompt = f"""请生成数据转换代码：

输入 Schema：
{json.dumps(input_schema, ensure_ascii=False, indent=2)}

输出 Schema：
{json.dumps(output_schema, ensure_ascii=False, indent=2)}

转换规则：
{json.dumps(rules, ensure_ascii=False, indent=2)}

请生成：
1. Python 转换函数
2. 单元测试用例
3. 异常数据处理逻辑

输出 JSON：
{{
    "transform_code": "完整的 Python 转换代码",
    "test_cases": ["测试用例代码"],
    "edge_case_handling": "异常处理说明"
}}"""

        response = await self.think(prompt, budget=8000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"transform_code": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "data_transformation"},
        )

    async def _generic_data_task(self, task: dict) -> TaskResult:
        input_data = task.get("input", {})
        prompt = f"请处理以下数据任务：\n{json.dumps(input_data, ensure_ascii=False)}"
        response = await self.think(prompt)
        return TaskResult(
            task_id=task.get("task_id", ""),
            agent_id=self.AGENT_ID,
            success=True,
            output={"result": response},
        )
