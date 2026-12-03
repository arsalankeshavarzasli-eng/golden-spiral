"""Command-line entry point for the validated dry run.

One positional argument, one known capability, one run. The CLI does no thinking
of its own: it parses the path, loads JSON, builds a registry with the fake
capability registered by hand, and hands the pair to
:func:`golden_spiral.kernel.run_engine.run_agent`. Every decision - validation,
permissions, resolution, execution - belongs to the kernel.

Exit codes are distinct so a script can tell the failure apart without parsing
stderr:

    0  run succeeded
    1  unexpected error
    2  definition file unreadable, or not valid JSON (also: bad usage)
    3  definition is a valid JSON document but not a valid agent definition
    4  registry problem - the capability is not registered
    5  the capability was resolved but failed while executing

Usage::

    python -m golden_spiral.cli examples/validated_dry_run/agent.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from .kernel.registry import CapabilityRegistry, DuplicateCapabilityError, UnknownCapabilityError
from .kernel.run_engine import (
    CapabilityExecutionError,
    RunEngineError,
    UnsupportedRunnerError,
    run_agent,
)
from .kernel.validation import AgentValidationError
from .plugins.fake_capability import CAPABILITY, CAPABILITY_ID

EXIT_OK = 0
EXIT_UNEXPECTED = 1
EXIT_DEFINITION = 2
EXIT_INVALID_AGENT = 3
EXIT_REGISTRY = 4
EXIT_EXECUTION = 5


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="golden-spiral",
        description="Validate an agent definition and run its single capability once.",
    )
    parser.add_argument(
        "definition",
        help="path to the agent definition JSON file",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run one definition. Returns a process exit code."""
    args = build_parser().parse_args(argv)
    path = Path(args.definition)

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(
            f"error: cannot read agent definition '{path}': {exc.strerror or exc}",
            file=sys.stderr,
        )
        return EXIT_DEFINITION

    try:
        definition: Any = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(
            f"error: '{path}' is not valid JSON: line {exc.lineno}, "
            f"column {exc.colno}: {exc.msg}",
            file=sys.stderr,
        )
        return EXIT_DEFINITION

    registry = CapabilityRegistry()
    try:
        registry.register(CAPABILITY_ID, CAPABILITY)
    except DuplicateCapabilityError as exc:  # fixed wiring; defensive only
        print(f"registry error: {exc}", file=sys.stderr)
        return EXIT_REGISTRY

    try:
        result = run_agent(definition, registry)
    except AgentValidationError as exc:
        print("agent definition is invalid:", file=sys.stderr)
        for problem in exc.problems:
            print(f"  - {problem}", file=sys.stderr)
        return EXIT_INVALID_AGENT
    except UnsupportedRunnerError as exc:
        print(f"agent definition is invalid: {exc}", file=sys.stderr)
        return EXIT_INVALID_AGENT
    except UnknownCapabilityError as exc:
        print(f"registry error: {exc}", file=sys.stderr)
        return EXIT_REGISTRY
    except CapabilityExecutionError as exc:
        print(f"capability error: {exc}", file=sys.stderr)
        return EXIT_EXECUTION
    except RunEngineError as exc:
        print(f"run error: {exc}", file=sys.stderr)
        return EXIT_EXECUTION
    except Exception as exc:  # noqa: BLE001 - last resort, never claim success
        print(f"unexpected error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_UNEXPECTED

    print(f"run succeeded: {result['capability_id']} (status: {result['status']})")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
