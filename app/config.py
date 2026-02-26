from __future__ import annotations

from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://user:pass@localhost/dbname"

    # API
    api_v1_prefix: str = "/api/v1"
    debug: bool = False

    # ==========================================
    # STEP 6: SCORING WEIGHTS (0-100 scale)
    # ==========================================
    SCORE_WEIGHT_DEVELOPER: float = 0.20
    SCORE_WEIGHT_PROJECT: float = 0.20
    SCORE_WEIGHT_LOCATION: float = 0.25
    SCORE_WEIGHT_PRICE: float = 0.20
    SCORE_WEIGHT_LIQUIDITY: float = 0.15

    # Cache TTL hours
    SCORE_CACHE_TTL_HOURS: int = 24

    # ==========================================
    # STEP 7: CONFIDENCE THRESHOLDS
    # ==========================================
    CONFIDENCE_HIGH_THRESHOLD: float = 0.8
    CONFIDENCE_MEDIUM_THRESHOLD: float = 0.5

    # Contradiction penalties
    CONTRADICTION_MINOR_PENALTY: float = 5.0
    CONTRADICTION_MAJOR_PENALTY: float = 15.0
    CONTRADICTION_CRITICAL_PENALTY: float = 30.0

    class Config:
        env_file = ".env"

    def validate_weights(self) -> bool:
        total = (
            self.SCORE_WEIGHT_DEVELOPER
            + self.SCORE_WEIGHT_PROJECT
            + self.SCORE_WEIGHT_LOCATION
            + self.SCORE_WEIGHT_PRICE
            + self.SCORE_WEIGHT_LIQUIDITY
        )
        if abs(total - 1.0) > 0.001:
            raise ValueError(f"Weights must sum to 1.0, got {total}")
        return True


@lru_cache()
def get_settings() -> Settings:
    s = Settings()
    s.validate_weights()
    return s


settings = get_settings()
