# Contributing to Blender Core

Thanks for contributing to Blender Core.

## Scope & Planning

- Open an issue before starting large structural changes.
- Keep pull requests small and focused on the supported workflows: `src/blender_core/`, `scripts/`, and tests. See [Supported Scope](docs/SCOPE.md) for details on supported paths vs. retained legacy tools.

## Local Setup

Prerequisites: Python 3.11+ and Node.js 22+ with npm.

```bash
python3 scripts/launch.py --setup
```

Or install Python dependencies directly for running tests:

```bash
python -m pip install -e ".[dev,mcp,dashboard]"
python -m pip install -r .agents/skills/blueprint-to-3d-model/requirements.txt
python -m pip install -e tools/model_qa
```

## Running Tests & Builds

### Supported Python regression suite

```bash
python -m pytest -q \
  tests/mcp/test_blender_bridge_protocol.py \
  tests/test_developer_web_api.py \
  tests/test_runtime_hardening.py \
  tests/test_task_runtime.py \
  tests/test_package_resources.py \
  tests/test_web_ui_security.py \
  tests/test_launcher.py \
  tests/test_evaluators.py \
  tests/test_benchmark_execution.py \
  tests/test_skill_workflow.py \
  tests/test_sessions.py \
  tests/test_optimizer_api.py \
  tests/test_smart_remesh.py \
  tests/test_lithophane_mesh.py \
  tests/test_lithophane_optical.py \
  tests/test_lithophane_quality.py \
  tests/test_lithophane_advanced_workflows.py \
  tests/test_lithophane_production_workflow.py \
  tests/test_print_assembly.py

python -m unittest discover tools/model_qa/tests -v
```

### Developer dashboard

```bash
cd frontend
npm ci
node --test tests/*.test.js
npm run build
```

### Blender smoke test (optional, requires Blender 4.2+)

```bash
BLENDER_BIN=/path/to/blender python -m unittest discover -s tests -p test_skill_workflow.py -v
```

## Pull Request Guidelines

- Do not commit secrets, API keys, local user paths, or generated binary artifacts (`.3mf`, `.stl`, `.blend`).
- Include tests for bug fixes and behavior changes; do not disable or weaken existing tests or security checks.
- Verify relevant CI checks pass locally before opening your PR.
- Note any assumptions, platform limits, or checks that could not be run in your PR description.

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
