import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.action_tools import ToolError
from app.data import store
from app.schemas import ErrorDetail, HealthResponse, ToolRequest, ToolResponse
from app.tools import TOOL_REGISTRY

app = FastAPI(title="Alcovia Tools Service")


def _error_response(code: str, message: str) -> JSONResponse:
    body = ToolResponse(ok=False, error=ErrorDetail(code=code, message=message)).model_dump(exclude_none=True)
    return JSONResponse(status_code=200, content=body)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return _error_response("invalid_request", str(exc))


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@app.get("/tools")
def list_tools() -> dict[str, list[dict[str, object]]]:
    return {
        "tools": [
            {"name": name, "description": desc, "parameters": model.model_json_schema()}
            for name, (model, _, desc) in TOOL_REGISTRY.items()
        ]
    }


@app.post("/reset")
def reset_state() -> dict[str, bool]:
    store.reset()
    return {"ok": True}


@app.post("/tools/{tool_name}", response_model=ToolResponse, response_model_exclude_none=True)
def call_tool(tool_name: str, req: ToolRequest) -> ToolResponse | JSONResponse:
    entry = TOOL_REGISTRY.get(tool_name)
    if not entry:
        return _error_response("invalid_request", f"Unknown tool: {tool_name}")
    args_model, handler, _ = entry
    try:
        parsed_args = args_model.model_validate(req.args)
        data = handler(store, req.caller_id, req.role, parsed_args)
    except ValidationError as exc:
        return _error_response("invalid_request", str(exc))
    except ToolError as exc:
        return _error_response(exc.code, exc.message)
    return ToolResponse(ok=True, data=data)


if __name__ == "__main__":
    uvicorn.run(app)
