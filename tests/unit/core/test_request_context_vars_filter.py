from contextvars import Context
from logging import INFO, LogRecord
from types import ModuleType

import pytest

from src.core.logging import RequestContextVarsFilter


@pytest.mark.parametrize(
    argnames="request_id",
    argvalues=[None, "request-1"],
)
def test_request_context_vars_filter_adds_available_context(
    logging_module: ModuleType,
    request_id: str | None,
) -> None:
    """Add available request context without creating absent fields."""
    record: LogRecord = LogRecord(
        name="test",
        level=INFO,
        pathname=__file__,
        lineno=1,
        msg="Test log record.",
        args=(),
        exc_info=None,
    )
    request_context_vars_filter: RequestContextVarsFilter = (
        logging_module.RequestContextVarsFilter()
    )

    def apply_filter() -> bool:
        """Apply the filter inside an independent request context."""
        if request_id is not None:
            logging_module.request_id_context_var.set(request_id)
        result: bool = request_context_vars_filter.filter(record=record)
        return result

    filter_result: bool = Context().run(apply_filter)

    assert filter_result is True
    if request_id is None:
        assert "request_id" not in record.__dict__
    else:
        assert record.__dict__["request_id"] == request_id
