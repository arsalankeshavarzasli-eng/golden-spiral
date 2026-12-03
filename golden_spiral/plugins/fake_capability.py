"""The fake capability used by the validated dry run.

One capability, one callable, no dependencies beyond the standard library. It
exists so Milestone 1 can prove the registry wiring end to end without touching
a real system: it reads nothing, writes nothing, opens no socket, starts no
process, and consults no clock or random source.

Deterministic by construction: the result is derived only from the argument, so
the same input always produces an equal result.

Wiring it up is two imports::

    from golden_spiral.kernel.registry import CapabilityRegistry
    from golden_spiral.plugins.fake_capability import CAPABILITY, CAPABILITY_ID

    registry = CapabilityRegistry()
    registry.register(CAPABILITY_ID, CAPABILITY)
"""

from __future__ import annotations

__all__ = ["CAPABILITY", "CAPABILITY_ID", "fake_success"]

#: The exact capability ID this module provides.
CAPABILITY_ID = "demo.fake_success.v1"


def fake_success(text: str) -> dict[str, object]:
    """Return a simple success result for ``text``.

    The input is echoed back unchanged under ``output``; nothing is interpreted,
    transformed, or persisted. Raises :class:`TypeError` if ``text`` is not a
    string, so a caller passing the wrong type fails loudly rather than getting a
    success result that means nothing.
    """
    if not isinstance(text, str):
        raise TypeError(f"fake_success expects a string, got {type(text).__name__}")
    return {
        "status": "success",
        "capability": CAPABILITY_ID,
        "output": text,
    }


#: The callable the registry should hold for :data:`CAPABILITY_ID`.
CAPABILITY = fake_success
