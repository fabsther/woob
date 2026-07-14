import sys
from datetime import date
from decimal import Decimal
from inspect import unwrap
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

# Woob modules are loaded as top-level packages from the modules directory.
sys.path.insert(0, str(Path(__file__).parents[2] / "modules"))

from boursorama.browser import BoursoramaBrowser  # noqa: E402

from woob.capabilities.bank import (  # noqa: E402
    MarketOrderDirection,
    MarketOrderPayment,
    MarketOrderRequest,
)


def make_order_request() -> MarketOrderRequest:
    order = MarketOrderRequest()
    order.stock_symbol = "BRENT.TEST"
    order.direction = MarketOrderDirection.BUY
    order.quantity = Decimal("2")
    order.order_type = "LIM"
    order.payment_method = MarketOrderPayment.CASH
    order.validity_date = date(2026, 7, 31)
    order.ordervalue = Decimal("10.25")
    return order


def test_prepare_market_order_only_checks_order() -> None:
    browser = object.__new__(BoursoramaBrowser)
    account = SimpleNamespace(
        id="market-account", url="https://clients.boursobank.com/compte/ord/account-key/positions"
    )
    process = {
        "resourceId": "preview-123",
        "prepareOrderData": {
            "sideList": ["B", "S"],
            "listRiskMd": ["CPT"],
            "listOrdType": {"b": ["LIM", "ATP"], "s": ["LIM"]},
        },
        "prefillOrderData": {"orderValidity": "2026-07-31"},
    }
    check = {
        "checkOrderData": {"orderSide": "B", "orderQuantity": 2, "orderType": "LIM"},
        "acceptabilityMessages": [],
    }

    with patch.object(BoursoramaBrowser, "_trading_api_request", side_effect=[process, check]) as request:
        preview = unwrap(BoursoramaBrowser.prepare_market_order)(browser, account, make_order_request())

    assert preview.resource_id == "preview-123"
    assert request.call_count == 2
    assert request.call_args_list[0].args[1:3] == ("GET", "/_user_/_{user_hash}_/trading/order/prepare")
    assert request.call_args_list[1].args[1:3] == ("POST", "/_user_/_{user_hash}_/trading/ordersimple/check")
    assert request.call_args_list[1].kwargs["payload"]["orderPriceLimit"] == "10.25"


def test_execute_market_order_uses_separate_confirmation_call() -> None:
    browser = object.__new__(BoursoramaBrowser)
    account = SimpleNamespace(
        id="market-account", url="https://clients.boursobank.com/compte/ord/account-key/positions"
    )
    process = {
        "resourceId": "preview-123",
        "prepareOrderData": {
            "sideList": ["B"],
            "listRiskMd": ["CPT"],
            "listOrdType": {"b": ["LIM"]},
        },
        "prefillOrderData": {"orderValidity": "2026-07-31"},
    }
    check = {"checkOrderData": {"orderSide": "B"}, "acceptabilityMessages": []}

    with patch.object(BoursoramaBrowser, "_trading_api_request", side_effect=[process, check]):
        preview = unwrap(BoursoramaBrowser.prepare_market_order)(browser, account, make_order_request())

    confirmation = {"orderId": "order-456", "orderStateLabel": "En cours"}
    with patch.object(BoursoramaBrowser, "_trading_api_request", return_value=confirmation) as request:
        order = unwrap(BoursoramaBrowser.execute_market_order)(browser, preview)

    assert order.id == "order-456"
    assert order.state == "En cours"
    assert request.call_args.args[1:3] == ("POST", "/_user_/_{user_hash}_/trading/ordersimple/confirm")
    assert request.call_args.kwargs["payload"] == {"resourceId": "preview-123"}


def test_market_order_api_mapping() -> None:
    raw = {
        "reference": "order-1",
        "name": "Brent product",
        "symbol": "BRENT.TEST",
        "side": "S",
        "type": "LIM",
        "riskMode": "CPT",
        "quantity": 3,
        "limit": 12.5,
        "statusLabel": "Exécuté",
        "validityDate": "2026-07-31",
        "instrument": {"currency": "EUR", "exchangeLabel": "Euronext", "isin": "FR0000000001"},
    }

    order = BoursoramaBrowser._market_order_from_api(raw)

    assert order.id == "order-1"
    assert order.direction == MarketOrderDirection.SALE
    assert order.quantity == Decimal("3")
    assert order.ordervalue == Decimal("12.5")
    assert order.validity_date == date(2026, 7, 31)
