# Contributing to NEXUS

## Development setup

1. Use Python 3.11 or newer.
2. Install development dependencies:

   python -m pip install -e ".[dev]"

3. Run unit tests:

   python -m pytest -q

4. Run lint checks:

   python -m ruff check .

5. Verify formatting:

   python -m ruff format --check .

## Branching policy

- main: stable integration baseline.
- develop: integration branch for active development.
- feature/<name>: new capabilities.
- bugfix/<name>: bug corrections.

## Commit convention

Use descriptive conventional commit prefixes:

- feat: new functionality
- fix: bug correction
- docs: documentation
- test: testing
- refactor: internal code improvement
- perf: performance improvement
- chore: maintenance
- ci: automation changes

## Pull requests

- Explain the purpose of the change.
- Include relevant tests.
- Ensure CI passes.
- Avoid committing datasets, model checkpoints,
  credentials, generated artifacts, or temporary files.

## Security

Never commit passwords, API keys, private tokens,
or confidential datasets.
