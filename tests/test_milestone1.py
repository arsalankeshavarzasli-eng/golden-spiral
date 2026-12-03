"""Milestone 1 tests: validation, registry, runner, run engine, CLI.

Standard library only (``unittest``). Run from the project root::

    python -m unittest discover -s tests -v

The suite imports the project modules unchanged and reads the shipped example
definition; anything it needs to write lives in a ``TemporaryDirectory``.
"""

from __future__ import annotations

import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from golden_spiral.kernel.registry import (  # noqa: E402
    CapabilityRegistry,
    DuplicateCapabilityError,
    UnknownCapabilityError,
)
from golden_spiral.kernel.run_engine import (  # noqa: E402
    STATUS_SUCCESS,
    CapabilityExecutionError,
    run_agent,
)
from golden_spiral.kernel.validation import (  # noqa: E402
    REQUIRED_FIELDS,
    AgentValidationError,
    validate_agent,
)
from golden_spiral.plugins.fake_capability import CAPABILITY, CAPABILITY_ID  # noqa: E402
from golden_spiral.runners.deterministic import build_request  # noqa: E402

EXAMPLE = PROJECT_ROOT / "examples" / "validated_dry_run" / "agent.json"


def load_definition() -> dict:
    """A fresh copy of the shipped example definition."""
    with EXAMPLE.open(encoding="utf-8") as handle:
        return json.load(handle)


def registry_with(implementation) -> CapabilityRegistry:
    registry = CapabilityRegistry()
    registry.register(CAPABILITY_ID, implementation)
    return registry


class CountingCapability:
    """Records every invocation; returns a deterministic echo result."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __call__(self, text: str) -> dict:
        self.calls.append(text)
        return {"echo": text}


def failing_capability(text: str) -> None:
    raise RuntimeError(f"simulated failure for {text}")


class ValidationTests(unittest.TestCase):
    def test_valid_definition_passes(self) -> None:
        definition = load_definition()
        validated = validate_agent(definition)
        self.assertIsInstance(validated, dict)
        self.assertEqual(validated, definition)
        self.assertEqual(validated["capability"], CAPABILITY_ID)

    def test_missing_required_field_is_rejected(self) -> None:
        for field in REQUIRED_FIELDS:
            with self.subTest(field=field):
                definition = load_definition()
                del definition[field]
                with self.assertRaises(AgentValidationError) as caught:
                    validate_agent(definition)
                self.assertTrue(
                    any(field in problem for problem in caught.exception.problems),
                    f"no problem mentions {field!r}: {caught.exception.problems}",
                )

    def test_unsupported_version_is_rejected(self) -> None:
        definition = load_definition()
        definition["version"] = "9.9.9"
        with self.assertRaises(AgentValidationError) as caught:
            validate_agent(definition)
        self.assertEqual(len(caught.exception.problems), 1)
        self.assertIn("version", caught.exception.problems[0])
        self.assertIn("9.9.9", caught.exception.problems[0])

    def test_capability_not_in_allowed_capabilities_is_rejected(self) -> None:
        definition = load_definition()
        definition["allowed_capabilities"] = ["demo.other.v1"]
        with self.assertRaises(AgentValidationError) as caught:
            validate_agent(definition)
        self.assertIn("capability", caught.exception.problems[0])


class RegistryTests(unittest.TestCase):
    def test_register_and_resolve(self) -> None:
        registry = CapabilityRegistry()
        registry.register(CAPABILITY_ID, CAPABILITY)
        self.assertIn(CAPABILITY_ID, registry)
        self.assertIs(registry.resolve(CAPABILITY_ID), CAPABILITY)
        self.assertEqual(len(registry), 1)

    def test_duplicate_registration_is_rejected(self) -> None:
        registry = registry_with(CAPABILITY)
        with self.assertRaises(DuplicateCapabilityError):
            registry.register(CAPABILITY_ID, failing_capability)
        # the original binding survives the rejected attempt
        self.assertIs(registry.resolve(CAPABILITY_ID), CAPABILITY)
        self.assertEqual(len(registry), 1)

    def test_unknown_capability_resolution_is_rejected(self) -> None:
        registry = CapabilityRegistry()
        with self.assertRaises(UnknownCapabilityError) as caught:
            registry.resolve("demo.missing.v1")
        self.assertIn("demo.missing.v1", str(caught.exception))


class RunnerTests(unittest.TestCase):
    def test_builds_expected_request_without_executing(self) -> None:
        definition = load_definition()
        counter = CountingCapability()
        registry_with(counter)  # available, but the runner must not reach it

        request = build_request(definition)

        self.assertEqual(
            request,
            {"capability_id": CAPABILITY_ID, "input": definition["input"]},
        )
        self.assertEqual(set(request), {"capability_id", "input"})
        self.assertTrue(all(isinstance(value, str) for value in request.values()))
        self.assertEqual(counter.calls, [], "runner must not invoke a capability")


class RunEngineTests(unittest.TestCase):
    def test_successful_end_to_end_run(self) -> None:
        result = run_agent(load_definition(), registry_with(CAPABILITY))
        self.assertEqual(set(result), {"status", "capability_id", "output"})
        self.assertEqual(result["status"], STATUS_SUCCESS)
        self.assertEqual(result["capability_id"], CAPABILITY_ID)
        self.assertEqual(result["output"]["output"], "ping")

    def test_capability_not_permitted_is_rejected(self) -> None:
        definition = load_definition()
        definition["capability"] = "demo.other.v1"  # not in allowed_capabilities
        counter = CountingCapability()
        with self.assertRaises(AgentValidationError):
            run_agent(definition, registry_with(counter))
        self.assertEqual(counter.calls, [], "rejection must happen before execution")

    def test_unknown_registered_capability_is_rejected(self) -> None:
        with self.assertRaises(UnknownCapabilityError):
            run_agent(load_definition(), CapabilityRegistry())

    def test_execution_failure_is_not_reported_as_success(self) -> None:
        with self.assertRaises(CapabilityExecutionError) as caught:
            run_agent(load_definition(), registry_with(failing_capability))
        message = str(caught.exception)
        self.assertIn("failed", message)
        self.assertNotIn("run succeeded", message)
        self.assertIn(CAPABILITY_ID, message)
        self.assertIsInstance(caught.exception.__cause__, RuntimeError)

    def test_capability_invoked_exactly_once(self) -> None:
        counter = CountingCapability()
        run_agent(load_definition(), registry_with(counter))
        self.assertEqual(counter.calls, ["ping"])


class CliTests(unittest.TestCase):
    def test_cli_succeeds_with_example_definition(self) -> None:
        from golden_spiral.cli import main

        with tempfile.TemporaryDirectory() as tmp:
            copied = Path(tmp) / "agent.json"
            shutil.copyfile(EXAMPLE, copied)

            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = main([str(copied)])

            output = stdout.getvalue()
            self.assertEqual(code, 0, stderr.getvalue())
            self.assertIn("run succeeded", output)
            self.assertIn(CAPABILITY_ID, output)
            self.assertIn(STATUS_SUCCESS, output)


if __name__ == "__main__":
    unittest.main(verbosity=2)
