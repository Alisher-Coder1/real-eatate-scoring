from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.analytics.comparables import get_comparable_listings
from app.db.models.listing import Listing
from app.db.session import get_db
from app.services.report_service import ReportService

router = APIRouter(tags=["reports"])


@router.get("/reports/{listing_id}.html", response_class=HTMLResponse)
def get_html_report(listing_id: str, request: Request, db: Session = Depends(get_db)):
    report_data = ReportService(db).generate_report_data(listing_id)
    if not report_data:
        raise HTTPException(status_code=404, detail="Listing not found")
    return HTMLResponse(content=generate_report_html(report_data))


@router.get("/listings/{listing_id}/comparables")
def get_listing_comparables(listing_id: str, limit: int = 5, db: Session = Depends(get_db)):
    from uuid import UUID

    try:
        uuid_id = UUID(listing_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid listing ID")

    listing = db.query(Listing).filter(Listing.id == uuid_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    comparables = get_comparable_listings(
        db,
        city=listing.city,
        property_type=listing.property_type,
        square_meters=float(listing.square_meters) if listing.square_meters else None,
        exclude_id=listing.id,
        limit=limit,
    )

    return {
        "listing_id": str(listing_id),
        "base_listing": {"city": listing.city, "property_type": listing.property_type, "price": float(listing.price) if listing.price else None},
        "comparables_count": len(comparables),
        "comparables": [
            {"id": str(c.id), "external_id": c.external_id, "price": float(c.price) if c.price else None, "city": c.city, "score_total": c.score_total}
            for c in comparables
        ],
    }


def generate_report_html(data: dict) -> str:
    scores = data["scores"]
    contradictions = data["contradictions"]
    recommendation = data["recommendation"]
    confidence = data["confidence"]
    listing = data["listing"]

    rec_colors = {"BUY": "#28a745", "CONSIDER": "#ffc107", "PASS": "#6c757d", "AVOID": "#dc3545"}
    rec_color = rec_colors.get(recommendation, "#6c757d")

    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset='utf-8' />
  <meta name='viewport' content='width=device-width, initial-scale=1' />
  <title>Investment Report - {listing.get('external_id','Unknown')}</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }}
    .container {{ max-width: 900px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
    .header {{ border-bottom: 3px solid {rec_color}; padding-bottom: 20px; margin-bottom: 30px; }}
    .recommendation {{ background: {rec_color}; color: white; padding: 15px 25px; border-radius: 5px; font-size: 24px; font-weight: bold; display: inline-block; }}
    .score-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; margin: 30px 0; }}
    .score-card {{ background: #f8f9fa; padding: 20px; border-radius: 5px; text-align: center; }}
    .score-value {{ font-size: 36px; font-weight: bold; color: #333; }}
    .score-label {{ color: #666; margin-top: 5px; }}
    .total-score {{ background: #007bff; color: white; }}
    .contradiction {{ padding: 10px; margin: 5px 0; border-left: 4px solid; }}
    .critical {{ background: #f8d7da; border-color: #dc3545; }}
    .major {{ background: #fff3cd; border-color: #ffc107; }}
    .minor {{ background: #d1ecf1; border-color: #17a2b8; }}
    .confidence-badge {{ display:inline-block; padding:5px 15px; border-radius:15px; font-size:14px; margin-left:12px; }}
    .confidence-high {{ background:#d4edda; color:#155724; }}
    .confidence-medium {{ background:#fff3cd; color:#856404; }}
    .confidence-low {{ background:#f8d7da; color:#721c24; }}
  </style>
</head>
<body>
  <div class='container'>
    <div class='header'>
      <h1>Investment Analysis Report</h1>
      <p>Property: {listing.get('title','N/A')} ({listing.get('external_id')})</p>
      <div class='recommendation'>{recommendation}</div>
      <span class='confidence-badge confidence-{confidence['level']}'>
        {confidence['level'].upper()} CONFIDENCE {'(cached)' if confidence['was_cached'] else '(fresh)'}
      </span>
    </div>

    <div class='score-grid'>
      <div class='score-card'><div class='score-value'>{scores.get('developer',0):.0f}</div><div class='score-label'>Developer</div></div>
      <div class='score-card'><div class='score-value'>{scores.get('project',0):.0f}</div><div class='score-label'>Project</div></div>
      <div class='score-card'><div class='score-value'>{scores.get('location',0):.0f}</div><div class='score-label'>Location</div></div>
      <div class='score-card'><div class='score-value'>{scores.get('price',0):.0f}</div><div class='score-label'>Price</div></div>
      <div class='score-card'><div class='score-value'>{scores.get('liquidity',0):.0f}</div><div class='score-label'>Liquidity</div></div>
      <div class='score-card total-score'><div class='score-value'>{scores.get('total',0):.0f}</div><div class='score-label'>TOTAL SCORE</div></div>
    </div>

    <div style='margin: 20px 0;'>
      <h3>Property Details</h3>
      <p><b>Type:</b> {listing.get('property_type','N/A')}</p>
      <p><b>City:</b> {listing.get('city','N/A')}</p>
      <p><b>Price:</b> {listing.get('price','N/A')} {listing.get('currency','')}</p>
      <p><b>Size:</b> {listing.get('square_meters','N/A')} sqm</p>
      <p><b>Contract:</b> {listing.get('contract_type','N/A')}</p>
      <p><b>Land Status:</b> {listing.get('land_status','N/A')}</p>
    </div>

    {('<div><h3>⚠️ Detected Issues</h3>' + ''.join([f"<div class=\"contradiction {c['severity']}\"><b>{c['field']}:</b> {c['message']} ({c['severity']})</div>" for c in contradictions]) + '</div>') if contradictions else '<div style="margin:20px 0; padding:15px; background:#d4edda; border-radius:5px;"><b>✓ No Issues Detected</b></div>'}

  </div>
</body>
</html>"""
