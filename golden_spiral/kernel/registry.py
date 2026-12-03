"""Minimal in-memory capability registry.

Maps an exact capability ID (for example ``demo.fake_success.v1``) to the callable
that implements it. Everything lives in one dictionary for the lifetime of the
registry object: no discovery, no plugins, no persistence, no I/O.

Two rules, both enforced rather than assumed:

* an ID may be registered once - a second registration is an error, not a silent
  overwrite that would make behaviour depend on call order;
* resolving an ID that was never registered raises an error naming what *is*
  available, so a typo surfaces immediately instead of returning ``None``.
"""

from __future__ import annotations

from typing import Callable, Iterator

__all__ = [
    "Capability",
    "CapabilityRegistry",
    "DuplicateCapabilityError",
    "UnknownCapabilityError",
]

#: A capability implementation: any callable. Arity and meaning belong to the
#: capability itself, not to the registry.
Capability = Callable[..., object]


class DuplicateCapabilityError(ValueError):
    """A capability ID was registered twice."""

    def __init__(self, capability_id: str) -> None:
        self.capability_id = capability_id
        super().__init__(f"capability {capability_id!r} is already registered")


class UnknownCapabilityError(LookupError):
    """Resolution was asked for a capability ID that is not registered."""

    def __init__(self, capability_id: str, known: tuple[str, ...]) -> None:
        self.capability_id = capability_id
        self.known = known
        if known:
            message = (
                f"unknown capability {capability_id!r}; "
                f"registered: {', '.join(known)}"
            )
        else:
            message = (
                f"unknown capability {capability_id!r}; "
                "no capabilities are registered"
            )
        super().__init__(message)


class CapabilityRegistry:
    """An in-memory mapping of capability ID to implementation."""

    def __init__(self) -> None:
        self._capabilities: dict[str, Capability] = {}

    def register(self, capability_id: str, implementation: Capability) -> None:
        """Register ``implementation`` under the exact ``capability_id``.

        Raises :class:`DuplicateCapabilityError` when the ID is taken,
        :class:`ValueError` when the ID is not a clean non-empty string, and
        :class:`TypeError` when the implementation is not callable.
        """
        if (
            not isinstance(capability_id, str)
            or not capability_id.strip()
            or capability_id != capability_id.strip()
        ):
            raise ValueError(
                "capability ID must be a non-empty string without surrounding whitespace"
            )
        if not callable(implementation):
            raise TypeError(f"implementation for {capability_id!r} must be callable")
        if capability_id in self._capabilities:
            raise DuplicateCapabilityError(capability_id)
        self._capabilities[capability_id] = implementation

    def resolve(self, capability_id: str) -> Capability:
        """Return the implementation registered under ``capability_id``.

        Raises :class:`UnknownCapabilityError` when nothing is registered under
        that ID. Matching is exact: no normalisation, no case folding.
        """
        try:
            return self._capabilities[capability_id]
        except KeyError:
            raise UnknownCapabilityError(capability_id, self.ids()) from None

    def ids(self) -> tuple[str, ...]:
        """Registered capability IDs, sorted, as a tuple."""
        return tuple(sorted(self._capabilities))

    def __contains__(self, capability_id: object) -> bool:
        return isinstance(capability_id, str) and capability_id in self._capabilities

    def __len__(self) -> int:
        return len(self._capabilities)

    def __iter__(self) -> Iterator[str]:
        return iter(self.ids())

    def __repr__(self) -> str:
        return f"CapabilityRegistry({list(self.ids())!r})"
