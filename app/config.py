"""Application configuration management"""
from functools import lru_cache
from typing import Optional
from urllib.parse import quote

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Environment
    env: str = "development"
    
    # Database Configuration
    db_host: str = "localhost"
    db_port: int = 3307
    db_user: str = "wheelshift_ai"
    db_password: str
    db_name: str = "wheelshift_db"
    
    # Redis Configuration
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 1
    redis_password: Optional[str] = None
    
    # Feature Flags
    enable_collaborative_filtering: bool = True
    min_interactions_threshold: int = 50
    min_clients_threshold: int = 10
    
    # Caching Configuration
    cache_ttl_ondemand: int = 1800  # 30 minutes, content and hybrid results
    cache_ttl_precomputed: int = 86400  # 24 hours, collaborative results
    
    # Similarity Configuration
    price_band_percentage: float = 0.15
    
    # Feature Weights
    weight_price: float = 0.25
    weight_brand: float = 0.20
    weight_body_type: float = 0.15
    weight_year: float = 0.15
    weight_mileage: float = 0.10
    weight_fuel_type: float = 0.10
    weight_transmission: float = 0.05
    
    # Hybrid Model Weights
    content_based_weight: float = 0.6
    collaborative_weight: float = 0.4

    # Lead Scoring — signal weights (points, must sum to 100)
    ls_weight_purchase_history: int = Field(30, ge=0)
    ls_weight_inquiry_type: int = Field(20, ge=0)
    ls_weight_reservation: int = Field(15, ge=0)
    ls_weight_inquiry_frequency: int = Field(15, ge=0)
    ls_weight_response_engage: int = Field(10, ge=0)
    ls_weight_price_band: int = Field(10, ge=0)

    # Lead Scoring — label thresholds
    ls_hot_threshold: int = 70
    ls_warm_threshold: int = 40

    # Lead Scoring — frequency signal window
    ls_frequency_window_days: int = 90

    # Lead Scoring — cache TTL (short: inquiry state changes often)
    cache_ttl_lead_score: int = 900  # 15 minutes

    # Inventory health — age limits in days (backend dashboards call 60+ days "aging")
    ih_fresh_days: int = 30
    ih_aging_days: int = 60
    ih_stale_days: int = 90

    # Inventory health — lowest score per label; below at-risk is STALE
    ih_healthy_threshold: int = 60
    ih_at_risk_threshold: int = 35

    # Inventory health — demand and market-price windows
    ih_demand_window_days: int = 30
    ih_sales_window_days: int = 365
    ih_min_comparables: int = 3

    # Internal service-to-service authentication
    # Required in every environment: the service does not start without it.
    api_key: str

    # Logging
    log_level: str = "INFO"
    log_format: str = "json"
    
    @model_validator(mode="after")
    def check_lead_score_weights(self) -> "Settings":
        total = (
            self.ls_weight_purchase_history + self.ls_weight_inquiry_type
            + self.ls_weight_reservation + self.ls_weight_inquiry_frequency
            + self.ls_weight_response_engage + self.ls_weight_price_band
        )
        if total != 100:
            raise ValueError(f"The LS_WEIGHT_* settings must add up to 100, not {total}")
        return self
    
    @property
    def database_url(self) -> URL:
        """Database URL for SQLAlchemy, with credentials escaped"""
        return URL.create(
            "mysql+pymysql",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"charset": "utf8mb4"},
        )
    
    @property
    def redis_url(self) -> str:
        """Construct Redis URL"""
        auth = f":{quote(self.redis_password, safe='')}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()
