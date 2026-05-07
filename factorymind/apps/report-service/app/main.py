from __future__ import annotations

import io
import logging
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from sqlalchemy import select

from factorymind_shared.config import settings
from factorymind_shared.db.models import ComplianceReport
from factorymind_shared.db.session import SessionLocal

log = logging.getLogger("factorymind.report-service")


def _render_pdf(title: str, markdown: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    width, height = letter

    c.setFont("Helvetica-Bold", 14)
    c.drawString(0.75 * inch, height - 0.9 * inch, title[:110])

    c.setFont("Helvetica", 10)
    y = height - 1.3 * inch
    for line in markdown.splitlines():
        if y < 0.9 * inch:
            c.showPage()
            c.setFont("Helvetica", 10)
            y = height - 0.9 * inch
        c.drawString(0.75 * inch, y, line[:140])
        y -= 0.18 * inch

    c.showPage()
    c.save()
    return buf.getvalue()


def create_app() -> FastAPI:
    app = FastAPI(title="FactoryMind Report Service", version="0.1.0")

    @app.on_event("startup")
    async def _startup() -> None:
        logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
        log.info("startup complete")

    @app.get("/reports/{decision_result_id}.pdf")
    async def compliance_pdf(decision_result_id: uuid.UUID) -> Response:
        async with SessionLocal() as session:
            q = await session.execute(select(ComplianceReport).where(ComplianceReport.decision_result_id == decision_result_id))
            r = q.scalar_one_or_none()
            if not r:
                raise HTTPException(status_code=404, detail="Compliance report not found")
            pdf = _render_pdf(r.title, r.content_markdown)
            return Response(content=pdf, media_type="application/pdf")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok"}

    return app


app = create_app()

