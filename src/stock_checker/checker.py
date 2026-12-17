"""Core stock-check logic, with no AWS or network code.

The Checker is given three collaborators (fetch availability, remember state,
send alerts) so it can be tested with simple fakes. The real AWS/HTTP versions
live in adapters.py.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable, Optional, Protocol

logger = logging.getLogger(__name__)

AVAILABLE = "available"
UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class Product:
    item_number: str
    name: str
    url: str


class UnexpectedResponse(Exception):
    """Costco answered with something other than a normal inventory reply."""


class StateStore(Protocol):
    def get(self, item_number: str) -> Optional[str]: ...
    def put(self, item_number: str, state: str) -> None: ...


class Notifier(Protocol):
    def send(self, product: Product) -> None: ...


# Returns True/False for availability, or raises UnexpectedResponse.
FetchAvailability = Callable[[str], bool]


@dataclass
class CheckResult:
    item_number: str
    available: Optional[bool]  # None when the check failed
    alerted: bool = False
    error: Optional[str] = None


class Checker:
    def __init__(self, fetch: FetchAvailability, store: StateStore, notifier: Notifier):
        self.fetch = fetch
        self.store = store
        self.notifier = notifier

    def check(self, product: Product) -> CheckResult:
        try:
            available = self.fetch(product.item_number)
        except UnexpectedResponse as e:
            logger.warning("Unexpected response for %s: %s", product.item_number, e)
            return CheckResult(product.item_number, None, error=str(e))

        previous = self.store.get(product.item_number)

        if available:
            # Alert only on the change to available, not on every check.
            if previous != AVAILABLE:
                # Send first, then save state: if sending fails, the next
                # check sees the old state and tries again.
                self.notifier.send(product)
                self.store.put(product.item_number, AVAILABLE)
                logger.info("%s became AVAILABLE; alert sent", product.item_number)
                return CheckResult(product.item_number, True, alerted=True)
            return CheckResult(product.item_number, True)

        if previous != UNAVAILABLE:
            self.store.put(product.item_number, UNAVAILABLE)
        return CheckResult(product.item_number, False)
