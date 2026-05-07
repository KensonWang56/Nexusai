"""
工作流定义模块
定义多 Agent 协作的工作流 DAG
"""

import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class WorkflowStatus(str, Enum):
    CREATED = "created"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class WorkflowStep:
    """工作流步骤"""
    step_id: str
    agent_id: str
    task_type: str
    input_mapping: dict = field(default_factory=dict)
    params: dict = field(default_factory=dict)
    depends_on: list[str] = field(default_factory=list)
    condition: Optional[str] = None  # 条件表达式
    status: StepStatus = StepStatus.PENDING
    result: Any = None
    error: Optional[str] = None
    started_at: float = 0.0
    completed_at: float = 0.0

    @property
    def duration_ms(self) -> float:
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at) * 1000
        return 0.0


@dataclass
class Workflow:
    """工作流定义"""
    workflow_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    description: str = ""
    steps: list[WorkflowStep] = field(default_factory=list)
    status: WorkflowStatus = WorkflowStatus.CREATED
    context: dict = field(default_factory=dict)  # 工作流级别的共享上下文
    created_at: float = 0.0
    started_at: float = 0.0
    completed_at: float = 0.0
    max_parallel: int = 4  # 最大并行步骤数
    timeout_seconds: int = 3600  # 工作流超时

    @property
    def duration_ms(self) -> float:
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at) * 1000
        return 0.0

    @property
    def progress(self) -> float:
        if not self.steps:
            return 0.0
        completed = sum(1 for s in self.steps if s.status in (StepStatus.COMPLETED, StepStatus.SKIPPED))
        return completed / len(self.steps)

    def get_step(self, step_id: str) -> Optional[WorkflowStep]:
        for step in self.steps:
            if step.step_id == step_id:
                return step
        return None

    def get_ready_steps(self) -> list[WorkflowStep]:
        """获取当前可以执行的步骤（所有依赖已完成）"""
        ready = []
        for step in self.steps:
            if step.status != StepStatus.PENDING:
                continue
            deps_met = all(
                self.get_step(dep) and self.get_step(dep).status == StepStatus.COMPLETED
                for dep in step.depends_on
            )
            if deps_met:
                ready.append(step)
        return ready

    def is_complete(self) -> bool:
        return all(
            s.status in (StepStatus.COMPLETED, StepStatus.SKIPPED, StepStatus.FAILED)
            for s in self.steps
        )


# ===== 预定义工作流模板 =====

def create_code_refactor_workflow(codebase_path: str, focus_areas: list[str] = None) -> Workflow:
    """全链路代码重构工作流"""
    return Workflow(
        name="全链路代码重构",
        description="扫描 → 分析 → 重构 → 测试 → 审查 → 安全扫描",
        steps=[
            WorkflowStep(
                step_id="scan",
                agent_id="refactor",
                task_type="code_smell_detection",
                input_mapping={"path": "$codebase_path", "language": "python"},
            ),
            WorkflowStep(
                step_id="assess",
                agent_id="architect",
                task_type="tech_debt_assessment",
                input_mapping={"scan_results": "$scan.output"},
                depends_on=["scan"],
            ),
            WorkflowStep(
                step_id="refactor",
                agent_id="refactor",
                task_type="auto_refactor",
                input_mapping={"files": "$assess.output.debt_items[:10]"},
                depends_on=["assess"],
            ),
            WorkflowStep(
                step_id="test",
                agent_id="test_orchestrator",
                task_type="test_generation",
                input_mapping={"files": "$refactor.output.refactored_files"},
                depends_on=["refactor"],
            ),
            WorkflowStep(
                step_id="review",
                agent_id="code_review",
                task_type="pr_review",
                input_mapping={"changes": "$refactor.output", "tests": "$test.output"},
                depends_on=["test"],
            ),
            WorkflowStep(
                step_id="security",
                agent_id="security",
                task_type="sast_scan",
                input_mapping={"path": "$codebase_path"},
                depends_on=["refactor"],
            ),
        ],
        context={"codebase_path": codebase_path, "focus_areas": focus_areas or []},
    )


def create_security_audit_workflow(project_path: str) -> Workflow:
    """安全合规自动化审计流"""
    return Workflow(
        name="安全合规自动化审计",
        description="依赖扫描 → SAST → 威胁建模 → 修复建议 → 回归验证",
        steps=[
            WorkflowStep(
                step_id="dep_scan",
                agent_id="security",
                task_type="dependency_audit",
                input_mapping={"manifest_path": "requirements.txt"},
            ),
            WorkflowStep(
                step_id="sast",
                agent_id="security",
                task_type="sast_scan",
                input_mapping={"path": "$project_path"},
            ),
            WorkflowStep(
                step_id="threat_model",
                agent_id="architect",
                task_type="threat_modeling",
                input_mapping={"architecture": "$sast.output"},
                depends_on=["sast"],
            ),
            WorkflowStep(
                step_id="remediation",
                agent_id="refactor",
                task_type="auto_refactor",
                input_mapping={"vulnerabilities": "$sast.output.vulnerabilities"},
                depends_on=["threat_model"],
            ),
            WorkflowStep(
                step_id="verify",
                agent_id="test_orchestrator",
                task_type="regression_orchestration",
                input_mapping={"changes": "$remediation.output"},
                depends_on=["remediation"],
            ),
        ],
        context={"project_path": project_path},
    )


def create_perf_optimization_workflow(service_name: str) -> Workflow:
    """智能性能优化工作流"""
    return Workflow(
        name="智能性能优化",
        description="监控 → 瓶颈定位 → 方案生成 → 实现 → 验证",
        steps=[
            WorkflowStep(
                step_id="collect_metrics",
                agent_id="data_pipeline",
                task_type="data_quality_check",
                input_mapping={"source": "$service_name"},
            ),
            WorkflowStep(
                step_id="analyze",
                agent_id="performance",
                task_type="performance_profiling",
                input_mapping={"profile_data": "$collect_metrics.output"},
                depends_on=["collect_metrics"],
            ),
            WorkflowStep(
                step_id="design_fix",
                agent_id="architect",
                task_type="tech_selection",
                input_mapping={"bottlenecks": "$analyze.output.bottlenecks"},
                depends_on=["analyze"],
            ),
            WorkflowStep(
                step_id="implement",
                agent_id="refactor",
                task_type="auto_refactor",
                input_mapping={"optimization": "$design_fix.output"},
                depends_on=["design_fix"],
            ),
            WorkflowStep(
                step_id="verify",
                agent_id="test_orchestrator",
                task_type="test_generation",
                input_mapping={"changes": "$implement.output"},
                depends_on=["implement"],
            ),
        ],
        context={"service_name": service_name},
    )
