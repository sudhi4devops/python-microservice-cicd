import logging
import time
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app import __version__
from app.config import settings
from app.models import Order, OrderCreate, OrderStatus
from app.store import InvalidTransition, OrderNotFound, OrderStore

logging.basicConfig(
    level=settings.log_level,
    format='{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}',
)
log = logging.getLogger("orders-api")

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "path", "status"])
LATENCY = Histogram("http_request_duration_seconds", "HTTP request latency", ["method", "path"])
ORDERS_CREATED = Counter("orders_created_total", "Orders created")

app = FastAPI(title="orders-api", version=__version__)
store = OrderStore()


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    route = request.scope.get("route")
    path = route.path if route else "unmatched"
    LATENCY.labels(request.method, path).observe(time.perf_counter() - start)
    REQUESTS.labels(request.method, path, response.status_code).inc()
    return response


@app.get("/health", tags=["ops"])
def health() -> dict:
    """Liveness: the process is up."""
    return {"status": "ok"}


@app.get("/ready", tags=["ops"])
def ready() -> dict:
    """Readiness: dependencies are reachable (in-memory store is always ready)."""
    return {"status": "ready"}


@app.get("/metrics", tags=["ops"], include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/version", tags=["ops"])
def version() -> dict:
    return {
        "version": __version__,
        "build": settings.version,
        "environment": settings.environment,
    }


@app.post("/orders", status_code=status.HTTP_201_CREATED, response_model=Order)
def create_order(payload: OrderCreate) -> Order:
    order = store.create(payload)
    ORDERS_CREATED.inc()
    log.info("order created id=%s", order.id)
    return order


@app.get("/orders", response_model=list[Order])
def list_orders() -> list[Order]:
    return store.list()


@app.get("/orders/{order_id}", response_model=Order)
def get_order(order_id: UUID) -> Order:
    try:
        return store.get(order_id)
    except OrderNotFound:
        raise HTTPException(status_code=404, detail="order not found") from None


@app.delete("/orders/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(order_id: UUID) -> Response:
    try:
        store.delete(order_id)
    except OrderNotFound:
        raise HTTPException(status_code=404, detail="order not found") from None
    except InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    log.info("order deleted id=%s", order_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/orders/{order_id}/{action}", response_model=Order)
def change_status(order_id: UUID, action: str) -> Order:
    transitions = {"ship": OrderStatus.SHIPPED, "cancel": OrderStatus.CANCELLED}
    if action not in transitions:
        raise HTTPException(status_code=400, detail="action must be 'ship' or 'cancel'")
    try:
        return store.update_status(order_id, transitions[action])
    except OrderNotFound:
        raise HTTPException(status_code=404, detail="order not found") from None
    except InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
