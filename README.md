# Golden Spiral — Milestone 1

**Status: experimental foundation. Not a secure, general-purpose agent host.**

Milestone 1 is a small, working end-to-end path: load one agent definition, validate
it, turn it into one capability request, check that request against the definition's
allow-list, resolve the capability from a registry, execute it once, report the
result. It exists to prove that the seams between those parts are in the right
places before any real capability is written.

It is deliberately narrow, and it is three things:

- **Model-free.** No AI model is loaded, called, or bundled.
- **Offline.** Nothing is downloaded, uploaded, or sent over a network.
- **Free of real side effects.** It reads one local JSON file and writes nothing;
  no external system is touched.

## The agent definition

`examples/validated_dry_run/agent.json` is the only definition in this milestone.
It has exactly six fields:

| Field | Meaning | Value in the example |
| --- | --- | --- |
| `version` | version of the definition format | `0.0.1` |
| `agent_id` | stable identifier of the agent | `demo.small_agent.v1` |
| `runner` | how the agent is driven | `deterministic` |
| `capability` | the capability the agent invokes | `demo.fake_success.v1` |
| `allowed_capabilities` | capabilities the agent may use | `demo.fake_success.v1` |
| `input` | one short test message | `ping` |

Unknown fields are ignored, not rejected. The definition is data: it grants no
behaviour of its own.

## Execution flow

Each step is one module, and the order is the contract:

1. **CLI** (`golden_spiral/cli.py`) reads the definition path, parses the JSON, and
   builds a `CapabilityRegistry` with the fake capability registered by hand.
2. **Validator** (`golden_spiral/kernel/validation.py`) checks the six fields, their
   types, `version == "0.0.1"`, `runner == "deterministic"`, and that `capability`
   appears in `allowed_capabilities`.
3. **Deterministic runner** (`golden_spiral/runners/deterministic.py`) turns the
   validated definition into exactly one request: `{"capability_id": ..., "input": ...}`.
   It holds no capability and calls nothing.
4. **RunEngine** (`golden_spiral/kernel/run_engine.py`) checks the request's
   `capability_id` against the declared `allowed_capabilities` — it does not trust
   the runner to have chosen a permitted capability.
5. **CapabilityRegistry** (`golden_spiral/kernel/registry.py`) resolves that exact ID
   to a callable, or raises for an unknown ID. The engine never imports a plugin
   directly.
6. **The capability executes once** with the request input, and the engine returns
   `{"status": "success", "capability_id": ..., "output": ...}`.

Any failure raises instead of returning a result, so a failed run cannot look like
a successful one.

## Running the example

From the project root:

```powershell
python -m golden_spiral.cli examples/validated_dry_run/agent.json
```

Expected output (exit code `0`):

```text
run succeeded: demo.fake_success.v1 (status: success)
{
  "status": "success",
  "capability_id": "demo.fake_success.v1",
  "output": {
    "status": "success",
    "capability": "demo.fake_success.v1",
    "output": "ping"
  }
}
```

If you see `ModuleNotFoundError: No module named 'golden_spiral'`, your interpreter
starts isolated (embedded distributions, e.g. some IDE-bundled Pythons, do not put
the working directory on `sys.path`). Add the project root explicitly:

```powershell
python -c "import sys; sys.path.insert(0, '.'); from golden_spiral.cli import main; raise SystemExit(main(['examples/validated_dry_run/agent.json']))"
```

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | run succeeded |
| `1` | unexpected error (never reported as success) |
| `2` | definition file missing or unreadable, not valid JSON, or bad usage (missing argument) |
| `3` | valid JSON, but not a valid agent definition (bad field, version, runner, or allow-list) |
| `4` | registry problem — the capability is not registered |
| `5` | the capability was resolved but failed while executing |

## Tests

```powershell
python -m unittest discover -s tests -v
```

14 tests, standard-library `unittest`, no fixtures left behind. They cover
validation, registry, the request-only runner, the run engine (success, missing
permission, unknown capability, execution failure, invoked-exactly-once) and one
CLI success run. CLI failure exit codes are not yet covered by the suite.

## Dependencies

Python 3.11 or newer, standard library only: `argparse`, `json`, `pathlib`, `sys`,
`typing`. No third-party packages, no AI model, no API key, no network connection,
no paid service.

## Security limitations

Read this before pointing the project at anything you care about. These are known
limits of the current code, not a roadmap.

- **The allow-list is self-declared, so it is not a trust boundary.** The same
  definition that names the capability also lists it as allowed; a definition can
  authorise itself. What actually blocks an unknown capability today is the
  registry, not the permission check.
- **Capabilities execute in-process and are not sandboxed.** A capability is an
  ordinary Python callable running with the interpreter's full privileges. There is
  no subprocess, no container, no memory or CPU isolation.
- **There is no execution timeout.** A capability that blocks will block the run
  indefinitely; the engine cannot interrupt or cancel it.
- **Deterministic execution is not technically enforced.** `"runner": "deterministic"`
  is a declaration, not a guarantee. The engine runs the capability once and does
  not verify that repeated runs agree, so a stateful or random capability can
  succeed and still produce different results each time.
- **Input size is not bounded.** Neither `input` nor the definition file has a size
  limit, so a large document can consume memory or time.

The project does **not** currently provide plugin isolation, user approval prompts,
sandboxing, auditing, or production-grade permission enforcement. Nothing in this
milestone should be read as claiming otherwise.

## Out of scope for Milestone 1

File writing and persistence, networking, databases, plugin discovery, AI models,
approval workflows, and sandboxing are not implemented and not exercised here.
