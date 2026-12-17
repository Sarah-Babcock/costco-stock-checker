import pytest

from stock_checker.checker import AVAILABLE, UNAVAILABLE, Checker, Product, UnexpectedResponse

CARDS = Product("2007501", "Pokémon TCG 30th UPC 2-pack", "https://example.com/cards")


class FakeStore:
    def __init__(self, initial=None):
        self.data = dict(initial or {})
        self.writes = 0

    def get(self, item_number):
        return self.data.get(item_number)

    def put(self, item_number, state):
        self.data[item_number] = state
        self.writes += 1


class FakeNotifier:
    def __init__(self, fail=False):
        self.sent = []
        self.fail = fail

    def send(self, product):
        if self.fail:
            raise RuntimeError("pushover down")
        self.sent.append(product)


def make(available, store=None, notifier=None):
    store = store or FakeStore()
    notifier = notifier or FakeNotifier()

    def fetch(item):
        if isinstance(available, Exception):
            raise available
        return available

    return Checker(fetch, store, notifier), store, notifier


def test_alerts_when_item_becomes_available():
    checker, store, notifier = make(True, FakeStore({"2007501": UNAVAILABLE}))
    result = checker.check(CARDS)
    assert result.alerted
    assert notifier.sent == [CARDS]
    assert store.data["2007501"] == AVAILABLE


def test_alerts_on_first_ever_check_if_available():
    checker, _, notifier = make(True)
    assert checker.check(CARDS).alerted
    assert len(notifier.sent) == 1


def test_does_not_alert_again_while_still_available():
    checker, _, notifier = make(True, FakeStore({"2007501": AVAILABLE}))
    result = checker.check(CARDS)
    assert result.available and not result.alerted
    assert notifier.sent == []


def test_alerts_again_after_selling_out_and_returning():
    store = FakeStore()
    notifier = FakeNotifier()
    for available in [True, True, False, True]:
        checker, _, _ = make(available, store, notifier)
        checker.check(CARDS)
    assert len(notifier.sent) == 2


def test_unavailable_records_state_without_alert():
    checker, store, notifier = make(False, FakeStore({"2007501": AVAILABLE}))
    result = checker.check(CARDS)
    assert result.available is False
    assert notifier.sent == []
    assert store.data["2007501"] == UNAVAILABLE


def test_unavailable_skips_write_when_state_unchanged():
    checker, store, _ = make(False, FakeStore({"2007501": UNAVAILABLE}))
    checker.check(CARDS)
    assert store.writes == 0


def test_unexpected_response_is_reported_and_state_untouched():
    store = FakeStore({"2007501": UNAVAILABLE})
    checker, store, notifier = make(UnexpectedResponse("HTTP 429"), store)
    result = checker.check(CARDS)
    assert result.error == "HTTP 429"
    assert result.available is None
    assert store.writes == 0 and notifier.sent == []


def test_failed_alert_does_not_save_state_so_next_check_retries():
    store = FakeStore({"2007501": UNAVAILABLE})
    checker, store, _ = make(True, store, FakeNotifier(fail=True))
    with pytest.raises(RuntimeError):
        checker.check(CARDS)
    assert store.data["2007501"] == UNAVAILABLE
