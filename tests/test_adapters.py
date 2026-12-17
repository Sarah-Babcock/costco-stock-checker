import json

import pytest

from stock_checker.adapters import DynamoStateStore, PushoverNotifier, parse_inventory
from stock_checker.checker import Product, UnexpectedResponse

# Real replies captured from Costco's inventory URL.
IN_STOCK = """{
\t"isAvailable": true,
\t"itemNumber": "1985364",
\t"backorderType": "0",
\t"inventoryFlag": "0",
\t"catentryId": "3074457345621806201",
\t"ffmCenter": "10151",
\t"viewTaskName": "AjaxActionResponse",
\t"storeId": "10301",
\t"errorParam": {}
}"""
OUT_OF_STOCK = IN_STOCK.replace("true", "false")
UNKNOWN_ITEM = json.dumps(
    {"isAvailable": False, "itemNumber": "4201028418", "errorParam": {"Reason": "No Data Found"}}
)


def test_parses_in_stock():
    assert parse_inventory(IN_STOCK) is True


def test_parses_out_of_stock():
    assert parse_inventory(OUT_OF_STOCK) is False


def test_unknown_item_is_an_error_not_out_of_stock():
    with pytest.raises(UnexpectedResponse, match="No Data Found"):
        parse_inventory(UNKNOWN_ITEM)


def test_html_block_page_is_an_error():
    with pytest.raises(UnexpectedResponse, match="not JSON"):
        parse_inventory("<!DOCTYPE html><html><title>Error</title></html>")


def test_missing_flag_is_an_error():
    with pytest.raises(UnexpectedResponse, match="no isAvailable"):
        parse_inventory('{"itemNumber": "2007501"}')


def test_pushover_payload_is_emergency_priority_with_link():
    product = Product("2007501", "Cards", "https://example.com/cards")
    payload = PushoverNotifier("tok", "usr").build_payload(product)
    assert payload["priority"] == 2  # repeats until acknowledged
    assert payload["retry"] >= 30  # Pushover's minimum
    assert payload["url"] == "https://example.com/cards"
    assert "Cards" in payload["message"]


class FakeDynamo:
    def __init__(self):
        self.items = {}

    def get_item(self, TableName, Key, ConsistentRead):
        item = self.items.get(Key["item_number"]["S"])
        return {"Item": item} if item else {}

    def put_item(self, TableName, Item):
        self.items[Item["item_number"]["S"]] = Item


def test_dynamo_store_round_trip():
    store = DynamoStateStore("table", client=FakeDynamo())
    assert store.get("2007501") is None
    store.put("2007501", "available")
    assert store.get("2007501") == "available"
