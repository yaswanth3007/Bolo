"""Bolo: speak the customer's list, get the bill."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, llm, parser

STATIC = os.path.join(os.path.dirname(__file__), "static")
UNITS = ("kg", "litre", "packet", "piece", "bunch", "bottle", "box")
PAYMENTS = ("cash", "upi", "card", "khata")


def shop_name() -> str:
    return os.environ.get("SHOP_NAME") or "Sri Lakshmi Kirana"


def now() -> datetime:
    return datetime.now(ZoneInfo(os.environ.get("APP_TIMEZONE") or "Asia/Kolkata"))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init()
    yield


app = FastAPI(title="Bolo", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def has_report() -> bool:
    """True once the end-of-day report module is plugged in (see MERGE.md)."""
    return any(getattr(route, "path", None) == "/report" for route in app.routes)


class ParseIn(BaseModel):
    text: str = Field(max_length=600)
    lang: str = "te-IN"


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    unit: str = "piece"
    price: float = Field(gt=0, le=1_000_000)
    aliases: list[str] = Field(default_factory=list, max_length=40)


class ItemUpdate(BaseModel):
    price: float | None = Field(default=None, gt=0, le=1_000_000)
    aliases: list[str] | None = Field(default=None, max_length=40)


class LineIn(BaseModel):
    item_id: int | None = None
    name: str = Field(min_length=1, max_length=80)
    local_name: str = ""
    qty: float = Field(gt=0, le=100_000)
    unit: str
    price: float = Field(ge=0, le=1_000_000)


class BillIn(BaseModel):
    lines: list[LineIn] = Field(min_length=1, max_length=200)
    agreed_final: float | None = Field(default=None, ge=0)
    discount: float = Field(default=0, ge=0)
    payment: str | None = None
    language: str = ""


class PaymentIn(BaseModel):
    payment: str


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(os.path.join(STATIC, "index.html"))


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/config")
def config() -> dict:
    return {"shop_name": shop_name(), "ai_parsing": llm.status(), "languages": ["te-IN", "hi-IN", "en-IN"],
            "report": has_report()}


@app.post("/api/parse")
def parse(body: ParseIn) -> dict:
    items = db.list_items()
    actions = parser.parse(body.text, items, body.lang)
    if llm.enabled() and [a["type"] for a in actions] == ["not_understood"]:
        guesses = llm.extract_items(body.text, items)
        actions = parser.from_ai(guesses or [], items, body.lang) or actions
    return {"text": body.text, "actions": actions}


@app.get("/api/catalog")
def catalog() -> list[dict]:
    return db.list_items()


@app.post("/api/catalog", status_code=201)
def add_item(body: ItemIn) -> dict:
    if body.unit not in UNITS:
        raise HTTPException(422, f"Unit must be one of: {', '.join(UNITS)}")
    aliases = [a.strip() for a in body.aliases if a.strip()]
    name = body.name.strip()
    return db.add_item(name, body.unit, round(body.price, 2), [name.lower(), *aliases])


@app.put("/api/catalog/{item_id}")
def update_item(item_id: int, body: ItemUpdate) -> dict:
    item = db.update_item(item_id, price=body.price, aliases=body.aliases)
    if not item:
        raise HTTPException(404, "No item with that id")
    return item


class SuggestIn(BaseModel):
    text: str = Field(max_length=600)
    lang: str = "te-IN"


@app.post("/api/suggest")
def suggest(body: SuggestIn) -> dict:
    """Top three guesses for words that failed twice in a row."""
    return {"text": body.text, "suggestions": parser.suggest(body.text, db.list_items(), body.lang)}


def _totals(body: BillIn) -> tuple[list[dict], float, float, float]:
    if body.payment is not None and body.payment not in PAYMENTS:
        raise HTTPException(422, "Payment must be cash, upi, card or khata")
    lines = [{**ln.model_dump(), "amount": round(ln.qty * ln.price, 2)} for ln in body.lines]
    subtotal = round(sum(ln["amount"] for ln in lines), 2)
    if body.agreed_final is not None:
        if body.agreed_final > subtotal:
            raise HTTPException(422, "The final price can't be more than the bill total")
        final = round(body.agreed_final, 2)
        discount = round(subtotal - final, 2)
    else:
        discount = round(min(body.discount, subtotal), 2)
        final = round(subtotal - discount, 2)
    return lines, subtotal, discount, final


@app.post("/api/bills", status_code=201)
def create_bill(body: BillIn) -> dict:
    lines, subtotal, discount, final = _totals(body)
    return db.add_bill(now().isoformat(timespec="seconds"), lines, subtotal, discount, final, body.payment,
                       body.language)


@app.put("/api/bills/{bill_id}")
def replace_bill(bill_id: int, body: BillIn) -> dict:
    """A reopened bill, finished again. Its latest version is the only one kept."""
    if not db.get_bill(bill_id):
        raise HTTPException(404, "No bill with that id")
    lines, subtotal, discount, final = _totals(body)
    return db.replace_bill(bill_id, lines, subtotal, discount, final, body.payment)


@app.get("/api/bills/{bill_id}")
def get_bill(bill_id: int) -> dict:
    bill = db.get_bill(bill_id)
    if not bill:
        raise HTTPException(404, "No bill with that id")
    return bill


@app.patch("/api/bills/{bill_id}")
def tag_payment(bill_id: int, body: PaymentIn) -> dict:
    if body.payment not in PAYMENTS:
        raise HTTPException(422, "Payment must be cash, upi, card or khata")
    bill = db.set_payment(bill_id, body.payment)
    if not bill:
        raise HTTPException(404, "No bill with that id")
    return bill
