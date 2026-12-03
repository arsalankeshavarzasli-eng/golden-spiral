"""The deterministic runner.

This runner does not execute anything. It turns a validated agent definition into
exactly one request - the capability to invoke and the input to give it - and
stops there. Invocation belongs to whatever consumes the request, so this module
holds no capability, calls no capability, and does not import the registry.

Given a definition that has already passed
:func:`golden_spiral.kernel.validation.validate_agent`::

    {
        "version": "0.0.1",
        "agent_id": "demo.small_agent.v1",
        "runner": "deterministic",
        "capability": "demo.fake_success.v1",
        "allowed_capabilities": ["demo.fake_success.v1"],
        "input": "ping"
    }

the runner returns::

    {"capability_id": "demo.fake_success.v1", "input": "ping"}

Deterministic by construction: the request is a pure function of two fields, with
no clock, no random source, no ordering, and no I/O.
"""

from __future__ import annotations

from typing import Any, Mapping

__all__ = ["RUNNER_ID", "build_request", "run"]

#: The runner name a definition must declare (``"runner": "deterministic"``).
RUNNER_ID = "deterministic"


def build_request(definition: Mapping[str, Any]) -> dict[str, str]:
    """Return the single request described by ``definition``.

    The result has exactly two keys, ``capability_id`` and ``input``. The
    definition is expected to be validated already; this function performs no
    type or policy checks of its own beyond confirming the two fields exist.
    """
    if not isinstance(definition, Mapping):
        raise TypeError(
            f"definition must be a mapping, got {type(definition).__name__}"
        )

    try:
        capability_id = definition["capability"]
        input_text = definition["input"]
    except KeyError as missing:
        raise ValueError(
            f"definition is missing {missing.args[0]!r}; validate it first"
        ) from None

    return {"capability_id": capability_id, "input": input_text}


#: Alias so a caller can treat every runner uniformly as ``runner.run(definition)``.
run = build_request
