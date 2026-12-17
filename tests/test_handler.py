import json

import pytest

from stock_checker.checker import CheckResult, Product
from stock_checker.handler import ChecksFailed, load_products, run

CARDS = Product("2007501", "Cards", "https://example.com/cards")


class ScriptedChecker:
    def __init__(self, results):
        self.results = list(results)
        self.calls = 0

    def check(self, product):
        self.calls += 1
        return self.results.pop(0)


def test_checks_twice_with_a_pause_between():
    checker = ScriptedChecker([CheckResult("2007501", False), CheckResult("2007501", False)])
    sleeps = []
    run(checker, [CARDS], checks=2, interval=30, sleep=sleeps.append)
    assert checker.calls == 2
    assert sleeps == [30]  # one pause, between the two checks


def test_any_failed_check_fails_the_run_after_all_checks_finish():
    checker = ScriptedChecker([CheckResult("2007501", None, error="HTTP 429"), CheckResult("2007501", False)])
    with pytest.raises(ChecksFailed, match="1 of 2 checks failed: HTTP 429"):
        run(checker, [CARDS], checks=2, interval=0, sleep=lambda s: None)
    assert checker.calls == 2


def test_load_products_from_env_json():
    raw = json.dumps([{"item_number": "2007501", "name": "Cards", "url": "https://example.com"}])
    assert load_products(raw) == [Product("2007501", "Cards", "https://example.com")]
