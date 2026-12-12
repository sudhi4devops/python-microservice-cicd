"""In-memory repository. Swap for a database-backed one without touching the API layer."""

from threading import Lock
from uuid import UUID

from app.models import Order, OrderCreate, OrderStatus


class OrderNotFound(Exception):
    pass


class InvalidTransition(Exception):
    pass


class OrderStore:
    def __init__(self) -> None:
        self._orders: dict[UUID, Order] = {}
        self._lock = Lock()

    def create(self, data: OrderCreate) -> Order:
        order = Order(**data.model_dump())
        with self._lock:
            self._orders[order.id] = order
        return order

    def get(self, order_id: UUID) -> Order:
        try:
            return self._orders[order_id]
        except KeyError as exc:
            raise OrderNotFound(str(order_id)) from exc

    def list(self) -> list[Order]:
        return sorted(self._orders.values(), key=lambda o: o.created_at)

    def update_status(self, order_id: UUID, status: OrderStatus) -> Order:
        with self._lock:
            order = self.get(order_id)
            if order.status != OrderStatus.PENDING:
                raise InvalidTransition(f"order is already {order.status}")
            updated = order.model_copy(update={"status": status})
            self._orders[order_id] = updated
            return updated

    def delete(self, order_id: UUID) -> None:
        """Remove an order. Only pending orders can be deleted."""
        with self._lock:
            order = self.get(order_id)
            if order.status != OrderStatus.PENDING:
                raise InvalidTransition(f"cannot delete an order that is {order.status}")
            del self._orders[order_id]
