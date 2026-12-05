"""Request-local operational counters. Never retain provider rows or exception text."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
import json
import logging
from time import perf_counter
from typing import Any

from google.api_core.exceptions import DeadlineExceeded, ResourceExhausted, ServiceUnavailable

LOGGER = logging.getLogger("uvicorn.error.campaignrelay.operations")
WINDOWS = {1: "daily", 7: "seven_day", 30: "thirty_day"}


@dataclass
class ProviderCall:
    operation: str
    quota_category: str
    reports_requested: int
    duration_ms: int = 0
    status: str = "failure"
    quota_reports_observed: int = 0
    tokens_consumed_observed: int | None = None
    tokens_remaining_project_property_hour: int | None = None
    tokens_remaining_property_day: int | None = None

    def read_quota(self, reports: tuple[Any, ...]) -> None:
        for report in reports:
            if "property_quota" not in report:
                continue
            quota = report.property_quota
            if "tokens_per_day" in quota:
                self.quota_reports_observed += 1
                self.tokens_consumed_observed = (self.tokens_consumed_observed or 0) + quota.tokens_per_day.consumed
                remaining = quota.tokens_per_day.remaining
                self.tokens_remaining_property_day = min(self.tokens_remaining_property_day, remaining) if (
                    self.tokens_remaining_property_day is not None
                ) else remaining
            if "tokens_per_project_per_hour" in quota:
                remaining = quota.tokens_per_project_per_hour.remaining
                self.tokens_remaining_project_property_hour = min(
                    self.tokens_remaining_project_property_hour, remaining,
                ) if self.tokens_remaining_project_property_hour is not None else remaining


@dataclass
class GrowthObservation:
    outcome: str = "failure"
    calls: list[ProviderCall] = field(default_factory=list)


_active: ContextVar[GrowthObservation | None] = ContextVar("growth_observation", default=None)


def _elapsed(since: float) -> int:
    return round((perf_counter() - since) * 1000)


@contextmanager
def observe_growth(days: int) -> Iterator[GrowthObservation]:
    observation = GrowthObservation()
    token = _active.set(observation)
    started = perf_counter()
    try:
        yield observation
    finally:
        _active.reset(token)
        LOGGER.info("growth_operations %s", json.dumps({
            "window": WINDOWS[days],
            "outcome": observation.outcome,
            "dashboard_duration_ms": _elapsed(started),
            "rpc_attempts": len(observation.calls),
            "quota_source": "provider_metadata_only",
            "calls": [asdict(call) for call in observation.calls],
        }, separators=(",", ":")))


def report_rpc(
    method: Callable[..., Any], request: Any, *, operation: str, timeout: float,
) -> Any:
    observation = _active.get()
    if observation is None:
        return method(request=request, timeout=timeout, retry=None)
    is_batch = operation == "segments"
    requests = tuple(request.requests) if is_batch else (request,)
    for report in requests:
        report.return_property_quota = True
    call = ProviderCall(operation, "funnel" if operation == "funnel" else "core", len(requests))
    observation.calls.append(call)
    started = perf_counter()
    try:
        response = method(request=request, timeout=timeout, retry=None)
    except (DeadlineExceeded, TimeoutError):
        call.status = "timeout"
        raise
    except (ResourceExhausted, ServiceUnavailable):
        call.status = "unavailable"
        raise
    finally:
        call.duration_ms = _elapsed(started)
    call.status = "success"
    call.read_quota(tuple(response.reports) if is_batch else (response,))
    return response
