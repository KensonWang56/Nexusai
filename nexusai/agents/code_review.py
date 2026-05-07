"""
Code Review Agent - 智能代码审查与反馈
基于团队规范和最佳实践进行自动化代码审查
"""

import json
import logging
from typing import Optional

from nexusai.agents.base import BaseAgent, AgentCapability, TaskResult

logger = logging.getLogger(__name__)


class CodeReviewAgent(BaseAgent):
    AGENT_ID = "code_review"
    AGENT_NAME = "Code Review Agent"
    DESCRIPTION = "智能代码审查与反馈，基于团队规范和最佳实践进行自动化审查"
    CAPABILITIES = [
        AgentCapability(
            name="pr_review",
            description="对 Pull Request 进行全面审查",
            input_schema={"pr_diff": "str", "pr_description": "str"},
            output_schema={"comments": "list", "approval": "bool", "score": "float"},
        ),
        AgentCapability(
            name="style_check",
            description="检查代码风格是否符合团队规范",
            input_schema={"code": "str", "language": "str", "style_guide": "str"},
            output_style={"violations": "list", "score": "float"},
        ),
        AgentCapability(
            name="best_practice_check",
            description="检查代码是否遵循最佳实践",
            input_schema={"code": "str", "language": "str"},
            output_schema={"issues": "list", "suggestions": "list"},
        ),
    ]

    def get_system_prompt(self) -> str:
        return """你是一位严格的代码审查专家，精通多种编程语言的最佳实践和设计模式。

你的核心职责：
1. PR 审查：全面审查代码变更，包括逻辑正确性、代码风格、安全性、性能
2. 风格检查：验证代码是否符合团队编码规范
3. 最佳实践：检查代码是否遵循语言和框架的最佳实践

审查标准：
- 代码可读性：命名清晰、逻辑简洁、注释适度
- 设计模式：合理使用设计模式，避免过度设计
- 错误处理：完善的异常处理和边界条件处理
- 性能：避免性能陷阱，合理使用缓存和并发
- 安全性：避免常见安全漏洞
- 可测试性：代码结构便于单元测试"""

    async def execute(self, task: dict) -> TaskResult:
        task_type = task.get("type", "unknown")
        task_id = task.get("task_id", "unknown")

        if task_type == "pr_review":
            return await self._review_pr(task)
        elif task_type == "style_check":
            return await self._check_style(task)
        elif task_type == "best_practice_check":
            return await self._check_best_practices(task)
        else:
            return await self._generic_review(task)

    async def _review_pr(self, task: dict) -> TaskResult:
        """审查 Pull Request"""
        pr_diff = task.get("input", {}).get("pr_diff", "")
        pr_description = task.get("input", {}).get("pr_description", "")
        pr_title = task.get("input", {}).get("pr_title", "")

        # 检索相关的编码规范
        guidelines = await self.search_context(
            "coding standard best practice review guideline", top_k=5
        )

        prompt = f"""请对以下 Pull Request 进行全面审查：

PR 标题：{pr_title}
PR 描述：{pr_description}

代码变更（diff）：
```
{pr_diff[:8000]}
```

团队编码规范参考：
{'---'.join(guidelines)}

请从以下维度审查：
1. 逻辑正确性
2. 代码风格一致性
3. 安全性检查
4. 性能影响评估
5. 可维护性评估
6. 测试覆盖评估

输出 JSON：
{{
    "overall_score": 0-100,
    "approval": true/false,
    "summary": "审查总结",
    "comments": [
        {{
            "file": "...",
            "line": 0,
            "severity": "error/warning/suggestion",
            "category": "logic/style/security/performance/maintainability",
            "message": "...",
            "suggestion": "..."
        }}
    ],
    "strengths": ["优点1", "优点2"],
    "blocking_issues": ["阻塞问题（如有）"]
}}"""

        await self.emit_progress(0.2, "开始代码审查...")
        response = await self.think(prompt, budget=10000)
        await self.emit_progress(0.8, "生成审查报告...")

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_review": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "pr_review"},
        )

    async def _check_style(self, task: dict) -> TaskResult:
        """检查代码风格"""
        code = task.get("input", {}).get("code", "")
        language = task.get("input", {}).get("language", "python")
        style_guide = task.get("input", {}).get("style_guide", "PEP8")

        prompt = f"""请检查以下代码是否符合 {style_guide} 风格规范：

语言：{language}
风格指南：{style_guide}

代码：
```{language}
{code}
```

请列出所有风格违规项，并给出修正建议。"""

        response = await self.think(prompt, budget=6000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"style_report": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "style_check"},
        )

    async def _check_best_practices(self, task: dict) -> TaskResult:
        """检查最佳实践"""
        code = task.get("input", {}).get("code", "")
        language = task.get("input", {}).get("language", "python")

        prompt = f"""请检查以下代码是否遵循 {language} 最佳实践：

```{language}
{code}
```

检查维度：
- SOLID 原则
- DRY 原则
- KISS 原则
- 错误处理
- 类型注解
- 文档字符串"""

        response = await self.think(prompt, budget=6000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"best_practice_report": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "best_practice_check"},
        )

    async def _generic_review(self, task: dict) -> TaskResult:
        input_data = task.get("input", {})
        prompt = f"请审查以下代码：\n{json.dumps(input_data, ensure_ascii=False)}"
        response = await self.think(prompt)
        return TaskResult(
            task_id=task.get("task_id", ""),
            agent_id=self.AGENT_ID,
            success=True,
            output={"review": response},
        )
