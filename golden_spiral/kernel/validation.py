"""Minimal validation of the small agent definition.

Standard library only. This is not a validation framework: it checks the six
fields of one declarative definition, and it does no I/O — the caller passes an
already-parsed mapping and gets either a validated copy or a short list of
problems naming the offending field.

Definition shape (see ``examples/validated_dry_run/agent.json``):

    version               "0.0.1"
    agent_id              non-empty string
    runner                "deterministic"
    capability            non-empty string
    allowed_capabilities  list of strings, must contain `capability`
    input                 string

Rejected: missing fields, wrong types, unsupported version, unsupported runner,
and a capability that is not listed in ``allowed_capabilities``. Unknown extra
fields are ignored rather than policed, so the check stays as small as the
milestone needs.
"""

from __future__ import annotations

from typing import Any, Mapping

__all__ = [
    "REQUIRED_FIELDS",
    "SUPPORTED_RUNNERS",
    "SUPPORTED_VERSIONS",
    "AgentValidationError",
    "is_valid",
    "validate_agent",
]

REQUIRED_FIELDS: tuple[str, ...] = (
    "version",
    "agent_id",
    "runner",
    "capability",
    "allowed_capabilities",
    "input",
)

#: Definition version this milestone understands.
SUPPORTED_VERSIONS: frozenset[str] = frozenset({"0.0.1"})

#: Runners this milestone can honour. All are offline and side-effect free.
SUPPORTED_RUNNERS: frozenset[str] = frozenset({"deterministic"})


class AgentValidationError(ValueError):
    """One or more fields are missing, mistyped, unsupported or inconsistent."""

    def __init__(self, problems: list[str]) -> None:
        self.problems: tuple[str, ...] = tuple(problems)
        super().__init__("invalid agent definition:\n" + "\n".join(f"  - {p}" for p in self.problems))


def validate_agent(definition: object) -> dict[str, Any]:
    """Return ``definition`` as a plain dict, or raise :class:`AgentValidationError`.

    Pure function; the input mapping is not modified. Every problem found is
    reported, not just the first, so one dry run lists everything to fix.
    """
    if not isinstance(definition, Mapping):
        raise AgentValidationError(
            [f"definition: expected a mapping, got {type(definition).__name__}"]
        )

    problems: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in definition:
            problems.append(f"{field}: required field is missing")

    _check_version(definition, problems)
    _check_non_empty_text(definition, "agent_id", problems)
    _check_runner(definition, problems)
    _check_non_empty_text(definition, "capability", problems)
    allowed = _check_allowed_capabilities(definition, problems)
    _check_input(definition, problems)

    capability = definition.get("capability")
    if (
        allowed is not None
        and isinstance(capability, str)
        and capability.strip()
        and capability not in allowed
    ):
        problems.append(f"capability: {capability!r} is not in allowed_capabilities")

    if problems:
        raise AgentValidationError(problems)

    return dict(definition)


def is_valid(definition: object) -> bool:
    """``True`` when :func:`validate_agent` accepts ``definition``."""
    try:
        validate_agent(definition)
    except AgentValidationError:
        return False
    return True


def _check_version(definition: Mapping[str, Any], problems: list[str]) -> None:
    if "version" not in definition:
        return
    value = definition["version"]
    if not isinstance(value, str):
        problems.append(f"version: expected a string, got {type(value).__name__}")
    elif value not in SUPPORTED_VERSIONS:
        problems.append(
            f"version: unsupported version {value!r}; expected one of {sorted(SUPPORTED_VERSIONS)}"
        )


def _check_non_empty_text(
    definition: Mapping[str, Any], field: str, problems: list[str]
) -> None:
    if field not in definition:
        return
    value = definition[field]
    if not isinstance(value, str):
        problems.append(f"{field}: expected a string, got {type(value).__name__}")
    elif not value.strip():
        problems.append(f"{field}: must be a non-empty string")


def _check_runner(definition: Mapping[str, Any], problems: list[str]) -> None:
    if "runner" not in definition:
        return
    value = definition["runner"]
    if not isinstance(value, str):
        problems.append(f"runner: expected a string, got {type(value).__name__}")
    elif value not in SUPPORTED_RUNNERS:
        problems.append(
            f"runner: unsupported runner {value!r}; expected one of {sorted(SUPPORTED_RUNNERS)}"
        )


def _check_allowed_capabilities(
    definition: Mapping[str, Any], problems: list[str]
) -> list[str] | None:
    """The allow-list as a plain list, or ``None`` when unusable."""
    if "allowed_capabilities" not in definition:
        return None
    value = definition["allowed_capabilities"]
    if not isinstance(value, list):
        problems.append(
            f"allowed_capabilities: expected a list of strings, got {type(value).__name__}"
        )
        return None
    bad = [(index, item) for index, item in enumerate(value) if not isinstance(item, str)]
    if bad:
        index, item = bad[0]
        problems.append(
            f"allowed_capabilities: entry {index} is not a string (got {type(item).__name__})"
        )
        return None
    return list(value)


def _check_input(definition: Mapping[str, Any], problems: list[str]) -> None:
    if "input" not in definition:
        return
    value = definition["input"]
    if not isinstance(value, str):
        problems.append(f"input: expected a string, got {type(value).__name__}")
