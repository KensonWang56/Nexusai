"""
NexusAI 平台配置中心
所有 API 密钥和敏感配置均使用环境变量或占位符
"""

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class LLMConfig:
    """LLM 服务配置"""
    provider: str = "anthropic"
    api_key: str = os.getenv("ANTHROPIC_API_KEY", "sk-ant-api-key-placeholder-xxxxx")
    model: str = "claude-sonnet-4-6"
    max_tokens: int = 8192
    temperature: float = 0.3
    top_p: float = 0.95
    # 用于长链推理的扩展思考配置
    extended_thinking: bool = True
    thinking_budget: int = 10000
    # 备用模型
    fallback_model: str = "claude-haiku-4-5-20251001"
    # 请求超时（秒）
    timeout: int = 300
    # 最大重试次数
    max_retries: int = 3


@dataclass
class VectorStoreConfig:
    """向量数据库配置"""
    provider: str = "pinecone"
    api_key: str = os.getenv("PINECONE_API_KEY", "pinecone-api-key-placeholder-xxxxx")
    environment: str = "us-east-1-aws"
    index_name: str = "nexusai-code-embeddings"
    dimension: int = 1536
    metric: str = "cosine"
    # Embedding 模型
    embedding_model: str = "text-embedding-3-large"
    embedding_api_key: str = os.getenv("OPENAI_API_KEY", "openai-api-key-placeholder-xxxxx")


@dataclass
class DatabaseConfig:
    """数据库配置"""
    url: str = os.getenv("DATABASE_URL", "postgresql://nexusai:password-placeholder@localhost:5432/nexusai")
    pool_size: int = 20
    max_overflow: int = 10
    echo: bool = False


@dataclass
class RedisConfig:
    """Redis 配置（用于消息队列和缓存）"""
    url: str = os.getenv("REDIS_URL", "redis://:password-placeholder@localhost:6379/0")
    max_connections: int = 50
    decode_responses: bool = True


@dataclass
class TokenConfig:
    """Token 计量与限制配置"""
    # 日均 Token 预算
    daily_budget: int = 15_000_000
    # 单任务 Token 上限
    per_task_limit: int = 500_000
    # 告警阈值（百分比）
    alert_threshold: float = 0.85
    # 计量存储后端
    storage_backend: str = "postgres"
    # Prometheus 监控端点
    prometheus_gateway: str = os.getenv("PROMETHEUS_PUSHGATEWAY", "http://localhost:9091")


@dataclass
class SecurityConfig:
    """安全配置"""
    jwt_secret: str = os.getenv("JWT_SECRET", "jwt-secret-placeholder-xxxxx")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480
    # API 限流
    rate_limit_per_minute: int = 60
    # CORS
    cors_origins: list = field(default_factory=lambda: ["http://localhost:3000", "https://nexusai.internal"])


@dataclass
class GitConfig:
    """Git 集成配置"""
    github_token: str = os.getenv("GITHUB_TOKEN", "ghp_placeholder-token-xxxxx")
    github_org: str = "your-org"
    github_api_base: str = "https://api.github.com"
    # 自动创建 PR
    auto_create_pr: bool = True
    # PR 默认分支
    default_branch: str = "main"


@dataclass
class Settings:
    """全局配置聚合"""
    app_name: str = "NexusAI Agent Platform"
    version: str = "3.2.0"
    debug: bool = os.getenv("DEBUG", "false").lower() == "true"
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    llm: LLMConfig = field(default_factory=LLMConfig)
    vector_store: VectorStoreConfig = field(default_factory=VectorStoreConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    redis: RedisConfig = field(default_factory=RedisConfig)
    token: TokenConfig = field(default_factory=TokenConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    git: GitConfig = field(default_factory=GitConfig)


# 全局配置单例
settings = Settings()
