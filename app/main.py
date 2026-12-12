from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from typing_extensions import Annotated

from . import engine
from .common import DISCLAIMER, VENDOR, require_auth

app = FastAPI(title="Global Supplement Compliance API", version="1.0.0",
              description=f"US + EU + Korea supplement ingredient and claim screening by {VENDOR}." + "\n\n" + DISCLAIMER)


class ScreenRequest(BaseModel):
    ingredients: list[Annotated[str, StringConstraints(max_length=300)]] = Field(
        default_factory=list, max_length=200, examples=[["Vitamin C", "Yohimbe bark"]])
    claim_text: str = Field(default="", max_length=20000, examples=["Cures diabetes naturally."])


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": app.version}


@app.post("/v1/screen", dependencies=[Depends(require_auth)])
def screen(request: ScreenRequest) -> dict:
    try:
        return engine.screen(request.ingredients, request.claim_text)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
