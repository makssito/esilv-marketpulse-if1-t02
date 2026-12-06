"""Unit tests for BloombergSource (with mocked blpapi) and build_price_source factory."""

from __future__ import annotations

import importlib
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from market_monitor.config import Settings
from market_monitor.data.cache import CachedPriceSource
from market_monitor.data.factory import build_price_source
from market_monitor.data.schema import PRICE_COLUMNS, SourceError
from market_monitor.data.source import (
    BLOOMBERG_REFDATA_SERVICE,
    BloombergSource,
    FallbackSource,
    resolve_bloomberg_security,
)


class _FakeElement:
    def __init__(self, data: Any) -> None:
        self._data = data

    def hasElement(self, name: str) -> bool:  # noqa: N802
        return isinstance(self._data, dict) and name in self._data

    def getElement(self, name: str) -> _FakeElement:  # noqa: N802
        return _FakeElement(self._data[name])

    def numValues(self) -> int:  # noqa: N802
        return len(self._data)

    def getValueAsElement(self, idx: int) -> _FakeElement:  # noqa: N802
        return _FakeElement(self._data[idx])

    def getElementAsDatetime(self, name: str) -> datetime:  # noqa: N802
        return self._data[name]

    def getElementAsFloat(self, name: str) -> float:  # noqa: N802
        return float(self._data[name])

    def __str__(self) -> str:
        return str(self._data)


class _FakeEvent:
    PARTIAL_RESPONSE = 1
    RESPONSE = 2
    TIMEOUT = 3

    def __init__(self, event_type: int, messages: list[_FakeElement] | None = None) -> None:
        self._event_type = event_type
        self._messages = messages or []

    def eventType(self) -> int:  # noqa: N802
        return self._event_type

    def __iter__(self):
        return iter(self._messages)


class _FakeRequest:
    def __init__(self, name: str) -> None:
        self.name = name
        self.appended: dict[str, list[Any]] = {}
        self.values: dict[str, Any] = {}

    def append(self, field: str, value: Any) -> None:
        self.appended.setdefault(field, []).append(value)

    def set(self, field: str, value: Any) -> None:
        self.values[field] = value


def _make_fake_blpapi(
    events: list[_FakeEvent],
    *,
    start_ok: bool = True,
    open_service_ok: bool = True,
) -> tuple[Any, dict[str, Any]]:
    """Build a minimal fake `blpapi` module recording session and request state."""
    state: dict[str, Any] = {"stopped": False, "request": None, "host": None, "port": None}

    class FakeSessionOptions:
        def setServerHost(self, host: str) -> None:  # noqa: N802
            state["host"] = host

        def setServerPort(self, port: int) -> None:  # noqa: N802
            state["port"] = port

    class FakeService:
        def createRequest(self, name: str) -> _FakeRequest:  # noqa: N802
            req = _FakeRequest(name)
            state["request"] = req
            return req

    class FakeSession:
        def __init__(self, _opts: FakeSessionOptions) -> None:
            self._events = iter(events)

        def start(self) -> bool:
            return start_ok

        def openService(self, service_name: str) -> bool:  # noqa: N802
            state["service"] = service_name
            return open_service_ok

        def getService(self, _service_name: str) -> FakeService:  # noqa: N802
            return FakeService()

        def sendRequest(self, req: _FakeRequest) -> None:  # noqa: N802
            state["sent_request"] = req

        def nextEvent(self, _timeout_ms: int) -> _FakeEvent:  # noqa: N802
            return next(self._events)

        def stop(self) -> None:
            state["stopped"] = True

    module = SimpleNamespace(
        SessionOptions=FakeSessionOptions,
        Session=FakeSession,
        Event=_FakeEvent,
    )
    return module, state


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("NVDA", "NVDA US Equity"),
        ("tsla", "TSLA US Equity"),
        ("NVDA US Equity", "NVDA US Equity"),
        ("AAPL", "AAPL US Equity"),
    ],
)
def test_resolve_bloomberg_security(raw: str, expected: str) -> None:
    assert resolve_bloomberg_security(raw) == expected


@pytest.mark.parametrize(
    ("ticker", "expected_sec"), [("NVDA", "NVDA US Equity"), ("TSLA", "TSLA US Equity")]
)
def test_bloomberg_source_parses_chunked_responses(ticker: str, expected_sec: str) -> None:
    chunk_1 = _FakeEvent(
        _FakeEvent.PARTIAL_RESPONSE,
        [
            _FakeElement(
                {
                    "securityData": {
                        "fieldData": [
                            {
                                "date": datetime(2026, 1, 5),
                                "PX_OPEN": 130.0,
                                "PX_HIGH": 133.0,
                                "PX_LOW": 129.0,
                                "PX_LAST": 132.0,
                                "PX_VOLUME": 40_000_000.0,
                            }
                        ]
                    }
                }
            )
        ],
    )
    chunk_2 = _FakeEvent(
        _FakeEvent.RESPONSE,
        [
            _FakeElement(
                {
                    "securityData": {
                        "fieldData": [
                            {
                                "date": datetime(2026, 1, 6),
                                "PX_OPEN": 132.0,
                                "PX_HIGH": 135.0,
                                "PX_LOW": 131.0,
                                "PX_LAST": 134.5,
                                "PX_VOLUME": 42_000_000.0,
                            }
                        ]
                    }
                }
            )
        ],
    )
    fake_blp, state = _make_fake_blpapi([chunk_1, chunk_2])
    src = BloombergSource(host="bbg-sapi.internal", port=8194, blpapi_module=fake_blp)

    df = src.history(ticker, date(2026, 1, 5), date(2026, 1, 6))

    assert state["host"] == "bbg-sapi.internal"
    assert state["port"] == 8194
    assert state["service"] == BLOOMBERG_REFDATA_SERVICE
    assert state["sent_request"].name == "HistoricalDataRequest"
    assert state["sent_request"].appended["securities"] == [expected_sec]
    assert state["sent_request"].values["startDate"] == "20260105"
    assert state["sent_request"].values["endDate"] == "20260106"
    assert state["stopped"] is True
    assert tuple(df.columns) == PRICE_COLUMNS
    assert len(df) == 2
    assert df["close"].iloc[-1] == pytest.approx(134.5)


def test_bloomberg_source_handles_security_error_and_stops_session() -> None:
    err_event = _FakeEvent(
        _FakeEvent.RESPONSE,
        [_FakeElement({"securityData": {"securityError": {"message": "Unknown security"}}})],
    )
    fake_blp, state = _make_fake_blpapi([err_event])
    src = BloombergSource(blpapi_module=fake_blp)

    with pytest.raises(SourceError, match="securityError"):
        src.history("BAD US Equity", date(2026, 1, 5), date(2026, 1, 6))
    assert state["stopped"] is True


def test_bloomberg_source_handles_timeout_and_session_failures() -> None:
    fake_timeout, state_timeout = _make_fake_blpapi([_FakeEvent(_FakeEvent.TIMEOUT)])
    with pytest.raises(SourceError, match="Timed out"):
        BloombergSource(blpapi_module=fake_timeout).history(
            "NVDA", date(2026, 1, 5), date(2026, 1, 6)
        )
    assert state_timeout["stopped"] is True

    fake_start_fail, _ = _make_fake_blpapi([], start_ok=False)
    with pytest.raises(SourceError, match="Failed to start Bloomberg session"):
        BloombergSource(blpapi_module=fake_start_fail).history(
            "NVDA", date(2026, 1, 5), date(2026, 1, 6)
        )

    fake_svc_fail, state_svc = _make_fake_blpapi([], open_service_ok=False)
    with pytest.raises(SourceError, match="Failed to open Bloomberg service"):
        BloombergSource(blpapi_module=fake_svc_fail).history(
            "NVDA", date(2026, 1, 5), date(2026, 1, 6)
        )
    assert state_svc["stopped"] is True


def test_bloomberg_source_missing_blpapi_raises_clear_source_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _fail_import(name: str) -> Any:
        raise ImportError(f"No module named {name!r}")

    monkeypatch.setattr(importlib, "import_module", _fail_import)
    src = BloombergSource()

    with pytest.raises(SourceError, match="blpapi package is not installed"):
        src.history("NVDA", date(2026, 1, 5), date(2026, 1, 6))


def test_build_price_source_factory(tmp_path: Path) -> None:
    fallback_cfg = Settings(data_source="fallback", cache_dir=tmp_path)
    wrapped = build_price_source(fallback_cfg, use_cache=True)
    assert isinstance(wrapped, CachedPriceSource)
    assert isinstance(wrapped.source, FallbackSource)

    bbg_cfg = Settings(
        data_source="bloomberg",
        bloomberg_host="10.0.0.5",
        bloomberg_port=8195,
        cache_dir=tmp_path,
    )
    bbg_raw = build_price_source(bbg_cfg, use_cache=False)
    assert isinstance(bbg_raw, BloombergSource)
    assert bbg_raw.host == "10.0.0.5"
    assert bbg_raw.port == 8195

    with pytest.raises(ValueError, match="Unsupported DATA_SOURCE"):
        build_price_source(Settings(data_source="unknown", cache_dir=tmp_path))
