
import logging
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from app.ai_service import ai_service
from app.config import settings
from app.db import SupportTicket, get_db, init_db
from app.schemas import SupportRequest, SupportResponse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(name)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
        logger.info("Database initialized successfully")
    except Exception as exc:
        logger.error("Failed to initialize database on startup: %s", exc)
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/support", response_model=SupportResponse, status_code=status.HTTP_200_OK)
def create_support_ticket(
    payload: SupportRequest,
    db: Session = Depends(get_db),
) -> SupportResponse:
    ai_result = ai_service.classify_message(payload.message)

    ticket = SupportTicket(
        customer_id=payload.customer_id,
        message=payload.message,
        category=ai_result.category,
        requires_crm=ai_result.requires_crm,
        status="processed",
    )

    try:
        db.add(ticket)
        db.commit()
        db.refresh(ticket)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("PostgreSQL write error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database temporarily unavailable. Please try again later.",
        ) from exc

    return SupportResponse(
        ticket_id=ticket.id,
        customer_id=ticket.customer_id,
        message=ticket.message,
        category=ticket.category,
        requires_crm=ticket.requires_crm,
        status=ticket.status,
        created_at=ticket.created_at,
    )
