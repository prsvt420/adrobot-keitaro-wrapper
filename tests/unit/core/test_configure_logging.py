import json
import logging
import logging.config
from collections.abc import Iterator
from contextvars import Token
from copy import deepcopy
from datetime import UTC, datetime
from logging import Handler, Logger, LogRecord, Manager, RootLogger
from time import gmtime
from types import ModuleType
from typing import Any, Literal
from weakref import ReferenceType, WeakValueDictionary

import pytest
from _pytest.capture import CaptureResult
from uvicorn.config import LOGGING_CONFIG


@pytest.fixture(autouse=True)
def _isolate_logging(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Keep dictConfig from closing or replacing pytest logging handlers."""
    root: RootLogger = RootLogger(level=logging.WARNING)
    manager: Manager = Manager(root)
    handlers: WeakValueDictionary[str, Handler] = WeakValueDictionary()
    handler_references: list[ReferenceType[Handler]] = []

    with monkeypatch.context() as logging_patch:
        logging_patch.setattr(target=logging, name="root", value=root)
        logging_patch.setattr(target=Logger, name="root", value=root)
        logging_patch.setattr(target=Logger, name="manager", value=manager)
        logging_patch.setattr(target=logging, name="_handlers", value=handlers)
        logging_patch.setattr(
            target=logging,
            name="_handlerList",
            value=handler_references,
        )

        try:
            yield
        finally:
            # shutdown's default argument refers to the original registry.
            logging.shutdown(handlerList=handler_references)


def test_configure_logging_formats_json_with_utc_and_context(
    logging_module: ModuleType,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Write one JSON line with UTC time, extra fields and exception data."""
    logging_module.configure_logging()
    logger: Logger = logging.getLogger(name="test.structured_logging")
    request_id_token: Token[str | None] = (
        logging_module.request_id_context_var.set("request-json-1")
    )
    try:
        try:
            raise ValueError("Invalid\nvalue")
        except ValueError as error:
            record: LogRecord = logger.makeRecord(
                name=logger.name,
                level=logging.ERROR,
                fn=__file__,
                lno=1,
                msg="Operation failed\nRetry later",
                args=(),
                exc_info=(type(error), error, error.__traceback__),
                extra={
                    "event": "offer_update_failed",
                    "offer_id": 17,
                },
            )
        record.created = datetime(
            year=2024, month=1, day=2, hour=3, minute=4, second=5, tzinfo=UTC
        ).timestamp()

        logger.handle(record=record)
    finally:
        logging_module.request_id_context_var.reset(request_id_token)

    output: str = capsys.readouterr().out
    payload: dict[str, Any] = json.loads(s=output)
    formatter: logging.Formatter | None = (
        logging.getLogger().handlers[0].formatter
    )

    assert logging.getLogger().level == logging.INFO
    assert formatter is not None
    assert formatter.converter is gmtime
    assert output.count("\n") == 1
    assert "\\n" in output
    assert payload["timestamp"] == "2024-01-02T03:04:05Z"
    assert payload["level"] == "ERROR"
    assert payload["logger"] == "test.structured_logging"
    assert payload["message"] == "Operation failed\nRetry later"
    assert payload["event"] == "offer_update_failed"
    assert payload["offer_id"] == 17
    assert payload["request_id"] == "request-json-1"
    assert "Traceback (most recent call last):" in payload["exc_info"]
    assert "ValueError: Invalid\nvalue" in payload["exc_info"]
    assert "asctime" not in payload
    assert "levelname" not in payload
    assert "name" not in payload


@pytest.mark.parametrize(
    argnames=("log_level", "expected_level"),
    argvalues=[
        ("DEBUG", logging.DEBUG),
        ("INFO", logging.INFO),
        ("WARNING", logging.WARNING),
        ("ERROR", logging.ERROR),
        ("CRITICAL", logging.CRITICAL),
    ],
)
def test_configure_logging_applies_log_levels(
    logging_module: ModuleType,
    capsys: pytest.CaptureFixture[str],
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
    expected_level: int,
) -> None:
    """Apply the selected threshold to application and server logs."""
    logging.config.dictConfig(config=deepcopy(LOGGING_CONFIG))
    logging_module.configure_logging(log_level=log_level)
    logger_names: tuple[str, ...] = (
        "test.log_levels",
        "fastapi",
        "uvicorn",
        "uvicorn.error",
        "uvicorn.access",
    )

    for name in logger_names:
        logger: Logger = logging.getLogger(name=name)
        logger.log(level=expected_level - 10, msg="Filtered message")
        logger.log(level=expected_level, msg="Visible message")

    lines: list[str] = capsys.readouterr().out.splitlines()
    payloads: list[dict[str, Any]] = [json.loads(s=line) for line in lines]
    assert len(payloads) == len(logger_names)
    assert [payload["logger"] for payload in payloads] == list(logger_names)
    assert all(payload["message"] == "Visible message" for payload in payloads)
    assert all(payload["level"] == log_level for payload in payloads)
    assert logging.getLogger().level == expected_level
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        server_logger: Logger = logging.getLogger(name=name)
        assert server_logger.level == expected_level
        assert server_logger.propagate is False


@pytest.mark.parametrize(
    argnames="logger_name",
    argvalues=["uvicorn", "uvicorn.error", "uvicorn.access"],
)
def test_configure_logging_replaces_uvicorn_output(
    logging_module: ModuleType,
    capsys: pytest.CaptureFixture[str],
    logger_name: str,
) -> None:
    """Replace server handlers with JSON stdout without color metadata."""
    logging.config.dictConfig(config=deepcopy(LOGGING_CONFIG))
    logging_module.configure_logging()
    logger: Logger = logging.getLogger(name=logger_name)

    logger.info(
        "Started server process [%d]",
        42,
        extra={"color_message": "Started server process [\x1b[36m%d\x1b[0m]"},
    )

    captured: CaptureResult[str] = capsys.readouterr()
    lines: list[str] = captured.out.splitlines()
    assert captured.err == ""
    assert len(lines) == 1
    payload: dict[str, Any] = json.loads(s=lines[0])
    assert payload["logger"] == logger_name
    assert payload["level"] == "INFO"
    assert payload["message"] == "Started server process [42]"
    assert "color_message" not in payload


def test_configure_logging_reconfigures_without_duplicate_output(
    logging_module: ModuleType,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Keep a single output record per logger after repeated setup."""
    logging.config.dictConfig(config=deepcopy(LOGGING_CONFIG))
    logging_module.configure_logging()
    logging_module.configure_logging()
    logger_names: tuple[str, ...] = (
        "test.reconfigured",
        "test.reconfigured.worker",
        "fastapi",
        "uvicorn",
        "uvicorn.error",
        "uvicorn.access",
    )

    for name in logger_names:
        logging.getLogger(name=name).info(msg="One output record")

    lines: list[str] = capsys.readouterr().out.splitlines()
    payloads: list[dict[str, Any]] = [json.loads(s=line) for line in lines]
    assert len(logging.getLogger().handlers) == 1
    assert len(payloads) == len(logger_names)
    assert [payload["logger"] for payload in payloads] == list(logger_names)


def test_configure_logging_keeps_existing_loggers_enabled(
    logging_module: ModuleType,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Keep unrelated loggers usable when applying application setup."""
    logger: Logger = logging.getLogger(name="existing.worker")
    logger.setLevel(level=logging.INFO)

    logging_module.configure_logging()
    logger.info(msg="Existing logger remains enabled")

    payload: dict[str, Any] = json.loads(s=capsys.readouterr().out)
    assert logger.disabled is False
    assert payload["logger"] == "existing.worker"
    assert payload["message"] == "Existing logger remains enabled"


def test_logging_module_exposes_configure_logging(
    logging_module: ModuleType,
) -> None:
    """Expose logging setup through its module."""
    from src.core.logging import configure_logging

    assert configure_logging is logging_module.configure_logging
