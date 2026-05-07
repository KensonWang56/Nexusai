"""
Refactor Agent - 代码重构与技术债治理智能体
自动扫描代码异味，生成重构方案，执行代码修改
"""

import json
import logging
from typing import Optional

from nexusai.agents.base import BaseAgent, AgentCapability, TaskResult

logger = logging.getLogger(__name__)


class RefactorAgent(BaseAgent):
    AGENT_ID = "refactor"
    AGENT_NAME = "Refactor Agent"
    DESCRIPTION = "代码重构与技术债治理智能体，自动识别代码异味并生成重构 PR"
    CAPABILITIES = [
        AgentCapability(
            name="code_smell_detection",
            description="扫描代码库，识别 30+ 种代码异味",
            input_schema={"path": "str", "language": "str"},
            output_schema={"smells": "list", "summary": "dict"},
        ),
        AgentCapability(
            name="auto_refactor",
            description="基于架构规范自动生成重构代码",
            input_schema={"file_path": "str", "smell_type": "str", "context": "dict"},
            output_schema={"original": "str", "refactored": "str", "diff": "str"},
        ),
        AgentCapability(
            name="pr_generation",
            description="将重构结果打包为 Pull Request",
            input_schema={"changes": "list", "branch_name": "str"},
            output_schema={"pr_url": "str", "pr_number": "int"},
        ),
    ]

    def get_system_prompt(self) -> str:
        return """你是一位代码重构专家，精通多种编程语言的设计模式和最佳实践。

你的核心职责：
1. 代码异味检测：识别 Duplicated Code, Long Method, God Class, Feature Envy 等 30+ 种代码异味
2. 自动重构：基于最新架构规范生成重构代码，保持行为不变
3. PR 生成：将重构结果打包为结构清晰的 Pull Request

重构原则：
- 每次重构只做一件事（单一职责）
- 保持外部行为不变（行为保持）
- 重构后必须通过所有现有测试
- 生成清晰的 commit message 和 PR 描述"""

    async def execute(self, task: dict) -> TaskResult:
        task_type = task.get("type", "unknown")
        task_id = task.get("task_id", "unknown")

        if task_type == "code_smell_detection":
            return await self._detect_smells(task)
        elif task_type == "auto_refactor":
            return await self._auto_refactor(task)
        elif task_type == "batch_refactor":
            return await self._batch_refactor(task)
        else:
            return await self._generic_refactor(task)

    async def _detect_smells(self, task: dict) -> TaskResult:
        """检测代码异味"""
        path = task.get("input", {}).get("path", "")
        language = task.get("input", {}).get("language", "python")

        # 检索代码库中的相关代码
        context = await self.search_context(f"code smell anti-pattern {language}", top_k=5)
        context_text = "\n---\n".join(context) if context else ""

        prompt = f"""请扫描以下路径的代码，识别所有代码异味：

路径：{path}
语言：{language}
参考上下文：
{context_text}

请识别以下类型的代码异味：
- Duplicated Code（重复代码）
- Long Method（过长方法）
- God Class（上帝类）
- Feature Envy（特性依恋）
- Data Clumps（数据泥团）
- Primitive Obsession（基本类型偏执）
- Switch Statements（switch 滥用）
- Parallel Inheritance（平行继承体系）
- Lazy Class（冗余类）
- Speculative Generality（夸夸其谈未来性）
- Temporary Field（令人迷惑的临时字段）
- Message Chains（消息链）
- Middle Man（中间人）
- Inappropriate Intimacy（不当亲密关系）

输出 JSON：
{{
    "scan_summary": {{"total_files": 0, "total_smells": 0, "by_severity": {{"high": 0, "medium": 0, "low": 0}}}},
    "smells": [
        {{
            "file": "...",
            "line_start": 0,
            "line_end": 0,
            "type": "...",
            "severity": "high/medium/low",
            "description": "...",
            "suggested_refactoring": "..."
        }}
    ]
}}"""

        await self.emit_progress(0.2, "正在扫描代码...")
        response = await self.think(prompt, budget=10000)
        await self.emit_progress(0.9, "扫描完成...")

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_scan": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "code_smell_detection"},
        )

    async def _auto_refactor(self, task: dict) -> TaskResult:
        """自动重构单个文件"""
        file_path = task.get("input", {}).get("file_path", "")
        smell_type = task.get("input", {}).get("smell_type", "")
        original_code = task.get("input", {}).get("code", "")

        # 检索相关重构模式
        patterns = await self.search_context(
            f"refactoring pattern {smell_type}", top_k=3
        )

        prompt = f"""请对以下代码进行重构：

文件路径：{file_path}
代码异味类型：{smell_type}

原始代码：
```python
{original_code}
```

相关重构模式参考：
{'---'.join(patterns)}

请输出重构后的完整代码，并确保：
1. 外部行为完全不变
2. 保持原有的函数签名和类接口
3. 代码更清晰、更易维护

输出 JSON：
{{
    "refactored_code": "完整重构后代码",
    "changes_description": "变更说明",
    "risk_assessment": "风险评估",
    "test_suggestions": ["建议补充的测试用例"]
}}"""

        await self.emit_progress(0.3, "生成重构方案...")
        response = await self.think(prompt, budget=12000)
        await self.emit_progress(0.8, "重构完成...")

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"refactored_code": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "auto_refactor", "file": file_path},
        )

    async def _batch_refactor(self, task: dict) -> TaskResult:
        """批量重构"""
        files = task.get("input", {}).get("files", [])
        total = len(files)
        results = []

        for i, file_info in enumerate(files):
            await self.emit_progress(i / total, f"处理文件 {i+1}/{total}: {file_info.get('path', '')}")
            sub_result = await self._auto_refactor({
                "task_id": f"{task.get('task_id', '')}-{i}",
                "type": "auto_refactor",
                "input": file_info,
            })
            results.append(sub_result)

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=all(r.success for r in results),
            output={"refactored_files": [r.output for r in results], "total": total},
            metadata={"task_type": "batch_refactor"},
        )

    async def _generic_refactor(self, task: dict) -> TaskResult:
        """通用重构"""
        input_data = task.get("input", {})
        prompt = f"请分析以下代码并提供重构建议：\n{json.dumps(input_data, ensure_ascii=False)}"
        response = await self.think(prompt)
        return TaskResult(
            task_id=task.get("task_id", ""),
            agent_id=self.AGENT_ID,
            success=True,
            output={"analysis": response},
        )
