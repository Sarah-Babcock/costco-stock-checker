"""Lambda entry point.

EventBridge Scheduler calls this once a minute. Lambda can't be scheduled more
often than that, so each run checks CHECKS_PER_RUN times, CHECK_INTERVAL_SECONDS
apart (by default: twice, 30 seconds apart = a check every 30 seconds).

If any check fails (Costco blocks us, times out, or the reply changes shape),
the run raises an error at the end. That shows up in Lambda's Errors metric,
which a CloudWatch alarm watches.
"""

from __future__ import annotations

import json
import logging
import os
import time

from .adapters import CostcoFetcher, DynamoStateStore, PushoverNotifier, read_secure_parameters
from .checker import Checker, Product

logger = logging.getLogger()
logger.setLevel(logging.INFO)

_checker = None  # built once per Lambda container, reused across runs


class ChecksFailed(Exception):
    pass


def load_products(raw: str) -> list[Product]:
    return [Product(p["item_number"], p["name"], p["url"]) for p in json.loads(raw)]


def build_checker() -> Checker:
    token_param = os.environ["PUSHOVER_TOKEN_PARAM"]
    user_param = os.environ["PUSHOVER_USER_PARAM"]
    secrets = read_secure_parameters([token_param, user_param])
    return Checker(
        fetch=CostcoFetcher(os.environ["WAREHOUSE"], os.environ["CLIENT_ID"]),
        store=DynamoStateStore(os.environ["TABLE_NAME"]),
        notifier=PushoverNotifier(secrets[token_param], secrets[user_param]),
    )


def run(checker: Checker, products: list[Product], checks: int, interval: float, sleep=time.sleep):
    results = []
    for i in range(checks):
        if i > 0:
            sleep(interval)
        for product in products:
            result = checker.check(product)
            logger.info(json.dumps(result.__dict__))
            results.append(result)
    failures = [r for r in results if r.error]
    if failures:
        raise ChecksFailed(f"{len(failures)} of {len(results)} checks failed: {failures[0].error}")
    return results


def lambda_handler(event, context):
    global _checker
    if _checker is None:
        _checker = build_checker()
    results = run(
        _checker,
        load_products(os.environ["PRODUCTS"]),
        checks=int(os.environ.get("CHECKS_PER_RUN", "2")),
        interval=float(os.environ.get("CHECK_INTERVAL_SECONDS", "30")),
    )
    return {"checks": len(results), "alerts": sum(r.alerted for r in results)}
