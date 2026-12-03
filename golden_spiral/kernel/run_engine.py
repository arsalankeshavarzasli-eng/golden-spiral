"""The minimal run engine.

One definition, one request, one capability invocation. The engine is the only
component that executes anything: the runner builds a request, the registry is
asked for the implementation, and the engine calls it exactly once.

Order matters, and is deliberate:

1. validate the definition - a malformed definition is rejected before any lookup;
2. select the runner and let it build the single request;
3. check the request's capability against ``allowed_capabilities`` - the engine
   does not trust the runner to have picked a permitted capability;
4. resolve that ID through the registry - never by importing a plugin directly;
5. execute once and return ``{"status", "capability_id", "output"}``.

Nothing here prompts for approval, persists results, emits events, or touches the
network. Failures raise; none of them are converted into a success result.
"""

from __future__ import annotations

from typing import Any, Callable, Mapping

from ..runners.deterministic import RUNNER_ID as DETERMINISTIC_RUNNER_ID
from ..runners.deterministic import build_request
from .registry import CapabilityRegistry
from .validation import validate_agent

__all__ = [
    "CapabilityExecutionError",
    "CapabilityNotPermittedError",
    "RunEngineError",
    "STATUS_SUCCESS",
    "UnsupportedRunnerError",
    "run_agent",
]

#: The only status this milestone reports for a completed run.
STATUS_SUCCESS = "success"

#: Runner name -> the callable that turns a definition into one request.
#: Populated with the deterministic runner only: other runners are not supported.
_REQUEST_BUILDERS: dict[str, Callable[[Mapping[str, Any]], dict[str, str]]] = {
    DETERMINISTIC_RUNNER_ID: build_request,
}


class RunEngineError(RuntimeError):
    """Base class for failures the engine detects itself."""


class UnsupportedRunnerError(RunEngineError):
    """The definition names a runner this milestone cannot use."""


class CapabilityNotPermittedError(RunEngineError):
    """The requested capability is not listed in ``allowed_capabilities``."""


class CapabilityExecutionError(RunEngineError):
    """The capability was resolved and invoked, but raised."""


def run_agent(
    definition: Mapping[str, Any], registry: CapabilityRegistry
) -> dict[str, Any]:
    """Validate ``definition``, then run its single capability once.

    Returns ``{"status": "success", "capability_id": <id>, "output": <result>}``.
    Raises :class:`~golden_spiral.kernel.validation.AgentValidationError`,
    :class:`UnsupportedRunnerError`, :class:`CapabilityNotPermittedError`,
    :class:`~golden_spiral.kernel.registry.UnknownCapabilityError`, or
    :class:`CapabilityExecutionError`; a failed run never returns a result.
    """
    if not isinstance(registry, CapabilityRegistry):
        raise TypeError(
            f"registry must be a CapabilityRegistry, got {type(registry).__name__}"
        )

    validated = validate_agent(definition)

    runner_id = validated["runner"]
    build = _REQUEST_BUILDERS.get(runner_id)
    if build is None:
        raise UnsupportedRunnerError(
            f"runner {runner_id!r} has no request builder; this milestone supports "
            f"only {DETERMINISTIC_RUNNER_ID!r}"
        )

    request = build(validated)

    capability_id = request["capability_id"]
    allowed = validated["allowed_capabilities"]
    if capability_id not in allowed:
        raise CapabilityNotPermittedError(
            f"capability {capability_id!r} is not in allowed_capabilities "
            f"({allowed!r})"
        )

    capability = registry.resolve(capability_id)

    try:
        output = capability(request["input"])
    except Exception as exc:
        raise CapabilityExecutionError(
            f"capability {capability_id!r} failed: {type(exc).__name__}: {exc}"
        ) from exc

    return {
        "status": STATUS_SUCCESS,
        "capability_id": capability_id,
        "output": output,
    }
