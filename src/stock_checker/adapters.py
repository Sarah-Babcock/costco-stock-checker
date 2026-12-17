"""Real-world versions of the Checker's collaborators: Costco over HTTP,
DynamoDB for state, and Pushover for alerts."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

from .checker import Product, UnexpectedResponse

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
COSTCO_INVENTORY_URL = "https://www.costco.com/AjaxSCInventoryUpdate"
PUSHOVER_URL = "https://api.pushover.net/1/messages.json"


def parse_inventory(body: str) -> bool:
    """Return isAvailable from a Costco inventory reply, or raise UnexpectedResponse."""
    try:
        data = json.loads(body)
    except ValueError:
        raise UnexpectedResponse(f"not JSON: {body[:200]!r}")
    if not isinstance(data, dict) or not isinstance(data.get("isAvailable"), bool):
        raise UnexpectedResponse(f"no isAvailable flag: {body[:200]!r}")
    # Costco says isAvailable=false with "No Data Found" for unknown item numbers.
    # Treat that as a config mistake, not as "out of stock".
    reason = (data.get("errorParam") or {}).get("Reason")
    if reason:
        raise UnexpectedResponse(f"Costco error: {reason}")
    return data["isAvailable"]


class CostcoFetcher:
    def __init__(self, warehouse: str, client_id: str, timeout: float = 10):
        self.warehouse = warehouse
        self.client_id = client_id
        self.timeout = timeout

    def __call__(self, item_number: str) -> bool:
        query = urllib.parse.urlencode(
            {"itemNumber": item_number, "warehouseNo": self.warehouse, "clientId": self.client_id}
        )
        req = urllib.request.Request(
            f"{COSTCO_INVENTORY_URL}?{query}",
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            raise UnexpectedResponse(f"HTTP {e.code}")
        except (urllib.error.URLError, TimeoutError) as e:
            raise UnexpectedResponse(f"request failed: {e}")
        return parse_inventory(body)


class DynamoStateStore:
    """One row per item: {item_number, state}."""

    def __init__(self, table_name: str, client=None):
        if client is None:
            import boto3

            client = boto3.client("dynamodb")
        self.client = client
        self.table_name = table_name

    def get(self, item_number: str) -> Optional[str]:
        resp = self.client.get_item(
            TableName=self.table_name,
            Key={"item_number": {"S": item_number}},
            ConsistentRead=True,
        )
        item = resp.get("Item")
        return item["state"]["S"] if item else None

    def put(self, item_number: str, state: str) -> None:
        self.client.put_item(
            TableName=self.table_name,
            Item={"item_number": {"S": item_number}, "state": {"S": state}},
        )


class PushoverNotifier:
    """Sends an emergency-priority alert: it repeats every `retry` seconds
    until acknowledged in the Pushover app, or until `expire` seconds pass."""

    def __init__(self, token: str, user: str, retry: int = 30, expire: int = 3600, timeout: float = 10):
        self.token = token
        self.user = user
        self.retry = retry
        self.expire = expire
        self.timeout = timeout

    def build_payload(self, product: Product) -> dict:
        return {
            "token": self.token,
            "user": self.user,
            "title": "Costco In Stock",
            "message": f"{product.name} is AVAILABLE at Costco!",
            "url": product.url,
            "url_title": "Open product page",
            "priority": 2,
            "retry": self.retry,
            "expire": self.expire,
        }

    def send(self, product: Product) -> None:
        data = urllib.parse.urlencode(self.build_payload(product)).encode()
        req = urllib.request.Request(PUSHOVER_URL, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            body = json.loads(resp.read())
        if body.get("status") != 1:
            raise RuntimeError(f"Pushover rejected the alert: {body.get('errors')}")


def read_secure_parameters(names: list[str], client=None) -> dict[str, str]:
    """Read encrypted SSM parameters, returning {name: value}."""
    if client is None:
        import boto3

        client = boto3.client("ssm")
    resp = client.get_parameters(Names=names, WithDecryption=True)
    if resp.get("InvalidParameters"):
        raise RuntimeError(f"Missing SSM parameters: {resp['InvalidParameters']}")
    return {p["Name"]: p["Value"] for p in resp["Parameters"]}
