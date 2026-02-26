from __future__ import annotations

from fastapi import FastAPI

from app.config import settings
from app.web.routes import enrichment, reports, scoring

app = FastAPI(
    title="Real Estate Investment Scoring API",
    description="Steps 1-7: Scoring, Caching, Enrichment, Reporting",
    version="1.0.0",
)

app.include_router(scoring.router, prefix=settings.api_v1_prefix)
app.include_router(reports.router, prefix=settings.api_v1_prefix)
app.include_router(enrichment.router, prefix=settings.api_v1_prefix)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "version": "1.0.0",
        "steps_implemented": [1, 2, 3, 4, 5, 6, 7],
        "features": [
            "scoring_5_components",
            "cache_ttl_24h",
            "contradiction_detection",
            "confidence_calculation",
            "batch_processing",
            "html_reports",
            "enrichment_updates",
        ],
    }


@app.get("/")
def root():
    return {
        "message": "Real Estate Investment Scoring API v1.0.0",
        "docs": "/docs",
        "steps": "1-7 complete",
        "endpoints": {
            "scoring": "/api/v1/listings/{id}/score",
            "batch": "/api/v1/scores/batch-compute",
            "enrichment": "/api/v1/listings/{id}/enrichment",
            "gaps": "/api/v1/listings/{id}/data-gaps",
            "report": "/api/v1/reports/{id}.html",
            "comparables": "/api/v1/listings/{id}/comparables",
        },
    }
