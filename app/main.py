from fastapi import FastAPI

from app.schemas import HealthResponse

app = FastAPI(title="Alcovia Tools Service")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()
