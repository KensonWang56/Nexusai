"""
Doc Generator Agent - 智能文档生成与维护
自动生成 API 文档、架构文档、变更日志
"""

import json
import logging
from typing import Optional

from nexusai.agents.base import BaseAgent, AgentCapability, TaskResult

logger = logging.getLogger(__name__)


class DocGeneratorAgent(BaseAgent):
    AGENT_ID = "doc_generator"
    AGENT_NAME = "Doc Generator"
    DESCRIPTION = "智能文档生成与维护，自动生成 API 文档、架构文档、变更日志"
    CAPABILITIES = [
        AgentCapability(
            name="api_doc_generation",
            description="从代码中提取 API 接口信息，生成 OpenAPI 规范文档",
            input_schema={"code": "str", "framework": "str"},
            output_schema={"openapi_spec": "dict", "markdown_doc": "str"},
        ),
        AgentCapability(
            name="changelog_generation",
            description="基于 Git 提交历史自动生成变更日志",
            input_schema={"commits": "list", "version": "str"},
            output_schema={"changelog": "str", "breaking_changes": "list"},
        ),
        AgentCapability(
            name="architecture_doc",
            description="从代码结构自动生成架构文档",
            input_schema={"project_structure": "dict", "dependencies": "list"},
            output_schema={"architecture_doc": "str", "diagram_description": "str"},
        ),
    ]

    def get_system_prompt(self) -> str:
        return """你是一位技术文档专家，擅长从代码中提取信息并生成清晰、专业的技术文档。

你的核心职责：
1. API 文档生成：从代码注释和函数签名中提取 API 接口信息
2. 变更日志：基于 Git 提交历史生成结构化的变更日志
3. 架构文档：分析代码结构，生成系统架构说明文档

文档原则：
- 清晰准确：文档内容必须与代码行为一致
- 结构化：使用标准的文档结构（如 OpenAPI、Markdown）
- 示例驱动：提供使用示例和代码片段
- 版本化：文档与代码版本保持同步"""

    async def execute(self, task: dict) -> TaskResult:
        task_type = task.get("type", "unknown")
        task_id = task.get("task_id", "unknown")

        handler_map = {
            "api_doc_generation": self._generate_api_doc,
            "changelog_generation": self._generate_changelog,
            "architecture_doc": self._generate_architecture_doc,
        }
        handler = handler_map.get(task_type, self._generic_doc_task)
        return await handler(task)

    async def _generate_api_doc(self, task: dict) -> TaskResult:
        """生成 API 文档"""
        code = task.get("input", {}).get("code", "")
        framework = task.get("input", {}).get("framework", "fastapi")

        prompt = f"""请从以下代码中提取 API 接口信息，生成 OpenAPI 规范文档：

框架：{framework}

代码：
```python
{code}
```

请输出：
1. OpenAPI 3.0 规范（JSON 格式）
2. Markdown 格式的 API 使用文档

输出 JSON：
{{
    "openapi_spec": {{...}},
    "markdown_doc": "...",
    "endpoints_count": 0,
    "models_count": 0
}}"""

        response = await self.think(prompt, budget=8000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"markdown_doc": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "api_doc_generation"},
        )

    async def _generate_changelog(self, task: dict) -> TaskResult:
        """生成变更日志"""
        commits = task.get("input", {}).get("commits", [])
        version = task.get("input", {}).get("version", "unreleased")

        prompt = f"""请根据以下 Git 提交历史生成变更日志：

版本：{version}

提交记录：
{json.dumps(commits, ensure_ascii=False, indent=2)}

请按照 Keep a Changelog 格式生成：
- Added（新增功能）
- Changed（变更）
- Deprecated（废弃）
- Removed（移除）
- Fixed（修复）
- Security（安全）

输出 JSON：
{{
    "changelog": "Markdown 格式的变更日志",
    "breaking_changes": ["破坏性变更列表"],
    "highlights": ["重要变更摘要"]
}}"""

        response = await self.think(prompt, budget=6000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"changelog": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "changelog_generation"},
        )

    async def _generate_architecture_doc(self, task: dict) -> TaskResult:
        """生成架构文档"""
        structure = task.get("input", {}).get("project_structure", {})
        deps = task.get("input", {}).get("dependencies", [])

        prompt = f"""请根据以下项目结构生成架构文档：

项目结构：
{json.dumps(structure, ensure_ascii=False, indent=2)}

依赖列表：
{json.dumps(deps, ensure_ascii=False, indent=2)}

请生成：
1. 系统概述
2. 模块说明
3. 数据流描述
4. 部署架构
5. 技术栈说明

输出 Markdown 格式的架构文档。"""

        response = await self.think(prompt, budget=8000)

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output={"architecture_doc": response},
            metadata={"task_type": "architecture_doc"},
        )

    async def _generic_doc_task(self, task: dict) -> TaskResult:
        input_data = task.get("input", {})
        prompt = f"请处理以下文档任务：\n{json.dumps(input_data, ensure_ascii=False)}"
        response = await self.think(prompt)
        return TaskResult(
            task_id=task.get("task_id", ""),
            agent_id=self.AGENT_ID,
            success=True,
            output={"doc": response},
        )
