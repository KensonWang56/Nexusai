"""
Test Orchestrator - 测试编排与质量保障智能体
自动生成测试用例、编排回归测试、分析覆盖率
"""

import json
import logging
from typing import Optional

from nexusai.agents.base import BaseAgent, AgentCapability, TaskResult

logger = logging.getLogger(__name__)


class TestOrchestrator(BaseAgent):
    AGENT_ID = "test_orchestrator"
    AGENT_NAME = "Test Orchestrator"
    DESCRIPTION = "测试编排与质量保障智能体，自动生成测试用例并执行回归测试"
    CAPABILITIES = [
        AgentCapability(
            name="test_generation",
            description="基于代码语义自动生成单元测试和集成测试用例",
            input_schema={"file_path": "str", "code": "str", "framework": "str"},
            output_schema={"test_code": "str", "coverage_targets": "list"},
        ),
        AgentCapability(
            name="regression_orchestration",
            description="智能编排回归测试，精准选择受影响的测试用例",
            input_schema={"changed_files": "list", "test_suite": "str"},
            output_schema={"selected_tests": "list", "estimated_time": "float"},
        ),
        AgentCapability(
            name="coverage_analysis",
            description="分析测试覆盖率，识别未覆盖的代码路径",
            input_schema={"coverage_report": "dict"},
            output_schema={"gaps": "list", "suggestions": "list"},
        ),
        AgentCapability(
            name="mutation_testing",
            description="变异测试，验证测试用例的有效性",
            input_schema={"source_code": "str", "test_code": "str"},
            output_schema={"mutation_score": "float", "survived_mutants": "list"},
        ),
    ]

    def get_system_prompt(self) -> str:
        return """你是一位测试工程专家，精通各类测试框架和测试方法论。

你的核心职责：
1. 测试用例生成：基于代码语义自动生成高覆盖率的单元测试和集成测试
2. 回归测试编排：根据代码变更精准选择需要执行的测试用例
3. 覆盖率分析：识别测试盲区，生成补充测试建议
4. 变异测试：通过变异测试验证测试用例的有效性

测试原则：
- AAA 模式（Arrange-Act-Assert）
- 每个测试只验证一个行为
- 测试应该快速、独立、可重复
- 优先测试边界条件和异常路径"""

    async def execute(self, task: dict) -> TaskResult:
        task_type = task.get("type", "unknown")
        task_id = task.get("task_id", "unknown")

        handler_map = {
            "test_generation": self._generate_tests,
            "regression_orchestration": self._orchestrate_regression,
            "coverage_analysis": self._analyze_coverage,
            "mutation_testing": self._mutation_testing,
        }
        handler = handler_map.get(task_type, self._generic_test_task)
        return await handler(task)

    async def _generate_tests(self, task: dict) -> TaskResult:
        """生成测试用例"""
        file_path = task.get("input", {}).get("file_path", "")
        code = task.get("input", {}).get("code", "")
        framework = task.get("input", {}).get("framework", "pytest")

        # 检索相关测试模式
        patterns = await self.search_context(
            f"test pattern {framework} unit test best practice", top_k=5
        )

        prompt = f"""请为以下代码生成完整的测试用例：

文件路径：{file_path}
测试框架：{framework}

源代码：
```python
{code}
```

测试模式参考：
{'---'.join(patterns)}

要求：
1. 覆盖所有公开方法
2. 包含正常路径和异常路径测试
3. 包含边界条件测试
4. 使用 mock 隔离外部依赖
5. 测试命名清晰，遵循 test_<method>_<scenario>_<expected> 格式

输出 JSON：
{{
    "test_code": "完整的测试代码",
    "test_cases": [
        {{
            "name": "test_xxx",
            "description": "...",
            "type": "unit/integration",
            "covers": ["method1", "method2"],
            "edge_cases": ["边界条件1"]
        }}
    ],
    "estimated_coverage": 0.0,
    "mock_requirements": ["需要 mock 的依赖"]
}}"""

        await self.emit_progress(0.2, "分析代码结构...")
        response = await self.think(prompt, budget=12000)
        await self.emit_progress(0.8, "生成测试用例...")

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"test_code": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "test_generation", "file": file_path},
        )

    async def _orchestrate_regression(self, task: dict) -> TaskResult:
        """编排回归测试"""
        changed_files = task.get("input", {}).get("changed_files", [])

        prompt = f"""请根据以下代码变更，智能选择需要执行的回归测试用例：

变更文件列表：
{json.dumps(changed_files, ensure_ascii=False, indent=2)}

请分析：
1. 每个变更文件影响了哪些模块
2. 哪些测试用例覆盖了受影响的模块
3. 按优先级排序测试用例（先执行高风险区域的测试）
4. 估算总执行时间

输出 JSON：
{{
    "impact_analysis": [
        {{"changed_file": "...", "affected_modules": [], "risk_level": "..."}}
    ],
    "selected_tests": [
        {{"test_file": "...", "test_name": "...", "priority": 1, "reason": "..."}}
    ],
    "estimated_time_seconds": 0,
    "skipped_tests": 0,
    "total_tests": 0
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
            metadata={"task_type": "regression_orchestration"},
        )

    async def _analyze_coverage(self, task: dict) -> TaskResult:
        """覆盖率分析"""
        coverage = task.get("input", {}).get("coverage_report", {})

        prompt = f"""请分析以下测试覆盖率报告，识别测试盲区：

覆盖率数据：
{json.dumps(coverage, ensure_ascii=False, indent=2)}

请输出：
1. 未覆盖的代码路径及原因分析
2. 高风险未覆盖区域（如核心业务逻辑、边界条件）
3. 补充测试的具体建议

输出 JSON 格式。"""

        response = await self.think(prompt, budget=6000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_analysis": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "coverage_analysis"},
        )

    async def _mutation_testing(self, task: dict) -> TaskResult:
        """变异测试"""
        source = task.get("input", {}).get("source_code", "")
        tests = task.get("input", {}).get("test_code", "")

        prompt = f"""请对以下代码进行变异测试分析：

源代码：
```python
{source}
```

测试代码：
```python
{tests}
```

请：
1. 识别可能的变异点（算术运算符、比较运算符、返回值等）
2. 分析哪些变异会被测试捕获（杀死），哪些会存活
3. 计算变异分数
4. 为存活的变异生成补充测试

输出 JSON：
{{
    "mutation_score": 0.0,
    "total_mutants": 0,
    "killed": 0,
    "survived": 0,
    "survived_mutants": [
        {{"location": "...", "original": "...", "mutated": "...", "suggested_test": "..."}}
    ]
}}"""

        response = await self.think(prompt, budget=10000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_analysis": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "mutation_testing"},
        )

    async def _generic_test_task(self, task: dict) -> TaskResult:
        input_data = task.get("input", {})
        prompt = f"请处理以下测试任务：\n{json.dumps(input_data, ensure_ascii=False)}"
        response = await self.think(prompt)
        return TaskResult(
            task_id=task.get("task_id", ""),
            agent_id=self.AGENT_ID,
            success=True,
            output={"result": response},
        )
