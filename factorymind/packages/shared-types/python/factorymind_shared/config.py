from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Postgres
    POSTGRES_DB: str = "factorymind"
    POSTGRES_USER: str = "factorymind"
    POSTGRES_PASSWORD: str = "factorymind"
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432

    # Redis
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379

    # Kafka/Redpanda
    KAFKA_BROKERS: str = "redpanda:9092"

    # API
    API_JWT_SECRET: str = "dev_secret_change_me"
    API_JWT_ISSUER: str = "factorymind"

    # Demo
    DEMO_SEED: bool = True
    LOG_LEVEL: str = "INFO"

    # Policy weights
    POLICY_MODE: str = "balanced"
    WEIGHT_RISK: float = 0.40
    WEIGHT_CARBON: float = 0.20
    WEIGHT_DOWNTIME: float = 0.30
    WEIGHT_COST: float = 0.10

    @property
    def postgres_dsn(self) -> str:
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def redis_dsn(self) -> str:
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    @property
    def kafka_brokers_list(self) -> list[str]:
        return [b.strip() for b in self.KAFKA_BROKERS.split(",") if b.strip()]


settings = Settings()

