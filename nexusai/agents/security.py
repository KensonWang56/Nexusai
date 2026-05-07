"""
Security Agent - 安全审计与漏洞扫描智能体
SAST 静态分析、依赖漏洞扫描、威胁建模、合规检查
"""

import json
import logging
from typing import Optional

from nexusai.agents.base import BaseAgent, AgentCapability, TaskResult

logger = logging.getLogger(__name__)


class SecurityAgent(BaseAgent):
    AGENT_ID = "security"
    AGENT_NAME = "Security Agent"
    DESCRIPTION = "安全审计与漏洞扫描智能体，覆盖 OWASP Top 10 全部风险类型"
    CAPABILITIES = [
        AgentCapability(
            name="sast_scan",
            description="静态应用安全测试，识别代码中的安全漏洞",
            input_schema={"path": "str", "language": "str"},
            output_schema={"vulnerabilities": "list", "risk_score": "float"},
        ),
        AgentCapability(
            name="dependency_audit",
            description="扫描项目依赖，识别已知 CVE 漏洞",
            input_schema={"manifest_path": "str", "lock_path": "str"},
            output_schema={"vulnerable_deps": "list", "total_deps": "int"},
        ),
        AgentCapability(
            name="threat_modeling",
            description="基于 STRIDE 模型进行威胁建模",
            input_schema={"architecture": "dict", "data_flows": "list"},
            output_schema={"threats": "list", "mitigations": "list"},
        ),
        AgentCapability(
            name="compliance_check",
            description="检查代码是否符合安全合规要求",
            input_schema={"path": "str", "standards": "list"},
            output_schema={"compliant": "bool", "violations": "list"},
        ),
    ]

    def get_system_prompt(self) -> str:
        return """你是一位资深的应用安全工程师，精通 OWASP Top 10、STRIDE 威胁建模和各类安全合规标准。

你的核心职责：
1. SAST 扫描：识别 SQL 注入、XSS、CSRF、路径遍历、命令注入等安全漏洞
2. 依赖审计：检查第三方依赖中的已知 CVE 漏洞
3. 威胁建模：基于 STRIDE 模型分析系统的安全威胁
4. 合规检查：验证代码是否符合 SOC2、GDPR、等保等安全标准

安全原则：
- 零信任：不信任任何外部输入
- 最小权限：只授予必要的权限
- 纵深防御：多层安全防护
- 安全左移：尽早发现安全问题"""

    async def execute(self, task: dict) -> TaskResult:
        task_type = task.get("type", "unknown")
        task_id = task.get("task_id", "unknown")

        handler_map = {
            "sast_scan": self._sast_scan,
            "dependency_audit": self._dependency_audit,
            "threat_modeling": self._threat_modeling,
            "compliance_check": self._compliance_check,
        }
        handler = handler_map.get(task_type, self._generic_security_scan)
        return await handler(task)

    async def _sast_scan(self, task: dict) -> TaskResult:
        """静态安全扫描"""
        path = task.get("input", {}).get("path", "")
        language = task.get("input", {}).get("language", "python")

        # 检索安全规则库
        rules = await self.search_context(
            f"security vulnerability pattern {language} OWASP", top_k=8
        )

        prompt = f"""请对以下代码进行静态安全扫描（SAST）：

扫描路径：{path}
编程语言：{language}

安全规则参考：
{'---'.join(rules)}

请检查以下 OWASP Top 10 风险：
1. A01:2021 - Broken Access Control
2. A02:2021 - Cryptographic Failures
3. A03:2021 - Injection (SQL, XSS, Command, etc.)
4. A04:2021 - Insecure Design
5. A05:2021 - Security Misconfiguration
6. A06:2021 - Vulnerable and Outdated Components
7. A07:2021 - Identification and Authentication Failures
8. A08:2021 - Software and Data Integrity Failures
9. A09:2021 - Security Logging and Monitoring Failures
10. A10:2021 - Server-Side Request Forgery (SSRF)

输出 JSON：
{{
    "risk_score": 0-100,
    "scan_summary": {{"total_files": 0, "total_vulns": 0, "by_severity": {{"critical": 0, "high": 0, "medium": 0, "low": 0}}}},
    "vulnerabilities": [
        {{
            "id": "VULN-001",
            "cwe": "CWE-89",
            "owasp": "A03:2021",
            "severity": "critical/high/medium/low",
            "file": "...",
            "line": 0,
            "code_snippet": "...",
            "description": "...",
            "impact": "...",
            "remediation": "...",
            "references": ["CVE-xxx", "CWE-xxx"]
        }}
    ]
}}"""

        await self.emit_progress(0.2, "正在执行安全扫描...")
        response = await self.think(prompt, budget=12000)
        await self.emit_progress(0.9, "扫描完成，生成报告...")

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_scan": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "sast_scan"},
        )

    async def _dependency_audit(self, task: dict) -> TaskResult:
        """依赖漏洞审计"""
        manifest = task.get("input", {}).get("manifest_content", "")
        lock_content = task.get("input", {}).get("lock_content", "")

        prompt = f"""请审计以下项目依赖的安全性：

依赖清单：
```
{manifest[:3000]}
```

请识别所有已知 CVE 漏洞，并输出：
{{
    "total_dependencies": 0,
    "vulnerable_count": 0,
    "vulnerable_deps": [
        {{
            "name": "...",
            "current_version": "...",
            "fixed_version": "...",
            "cve": "CVE-xxxx-xxxx",
            "severity": "...",
            "description": "...",
            "cvss_score": 0.0
        }}
    ]
}}"""

        response = await self.think(prompt, budget=8000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_audit": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "dependency_audit"},
        )

    async def _threat_modeling(self, task: dict) -> TaskResult:
        """STRIDE 威胁建模"""
        architecture = task.get("input", {}).get("architecture", {})
        data_flows = task.get("input", {}).get("data_flows", [])

        prompt = f"""基于 STRIDE 模型对以下系统进行威胁建模：

系统架构：
{json.dumps(architecture, ensure_ascii=False, indent=2)}

数据流：
{json.dumps(data_flows, ensure_ascii=False, indent=2)}

STRIDE 威胁类型：
- Spoofing（欺骗）
- Tampering（篡改）
- Repudiation（否认）
- Information Disclosure（信息泄露）
- Denial of Service（拒绝服务）
- Elevation of Privilege（权限提升）

输出 JSON：
{{
    "threats": [
        {{
            "id": "THREAT-001",
            "stride_category": "...",
            "component": "...",
            "description": "...",
            "likelihood": "high/medium/low",
            "impact": "high/medium/low",
            "risk_rating": "..."
        }}
    ],
    "mitigations": [
        {{
            "threat_id": "THREAT-001",
            "mitigation": "...",
            "implementation_priority": 1
        }}
    ]
}}"""

        response = await self.think(prompt, budget=10000)

        try:
            result_data = json.loads(response)
        except json.JSONDecodeError:
            result_data = {"raw_model": response}

        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output=result_data,
            metadata={"task_type": "threat_modeling"},
        )

    async def _compliance_check(self, task: dict) -> TaskResult:
        """合规检查"""
        path = task.get("input", {}).get("path", "")
        standards = task.get("input", {}).get("standards", ["OWASP", "SOC2"])

        prompt = f"""请检查以下代码是否符合安全合规标准：

路径：{path}
合规标准：{', '.join(standards)}

请逐项检查并输出合规报告。"""

        response = await self.think(prompt)
        return TaskResult(
            task_id=task_id,
            agent_id=self.AGENT_ID,
            success=True,
            output={"compliance_report": response},
            metadata={"task_type": "compliance_check"},
        )

    async def _generic_security_scan(self, task: dict) -> TaskResult:
        """通用安全扫描"""
        input_data = task.get("input", {})
        prompt = f"请对以下内容进行安全分析：\n{json.dumps(input_data, ensure_ascii=False)}"
        response = await self.think(prompt)
        return TaskResult(
            task_id=task.get("task_id", ""),
            agent_id=self.AGENT_ID,
            success=True,
            output={"security_analysis": response},
        )
