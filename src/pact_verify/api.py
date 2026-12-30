from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .core import INPUT_LIMIT, Result, verify, verify_cycle


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    document: str = Field(max_length=INPUT_LIMIT)


class Single(Payload):
    prediction: dict[str, object]


class Quartet(Payload):
    predictions: dict[str, dict[str, object]]


app = FastAPI(title="PACT Verify", version="0.1.0")


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse(status_code=422, content={"error": "invalid_input"})


@app.post("/verify")
def check(body: Single) -> Result:
    return verify(body.document, body.prediction)


@app.post("/cycle")
def check_cycle(body: Quartet) -> Result:
    return verify_cycle(body.document, body.predictions)
