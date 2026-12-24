# NEXUS Git Workflow

## Branch model

main:
Stable project history.

develop:
Integration branch for ongoing development.

feature/<name>:
Individual feature development.

bugfix/<name>:
Bug correction work.

## Standard development cycle

1. Start from develop.
2. Create a feature or bugfix branch.
3. Implement changes and tests.
4. Run the local quality gate.
5. Commit using conventional commit messages.
6. Open a pull request into develop.
7. Merge only after review and successful CI.

## Protection rules

The main branch should eventually require:
- Pull requests.
- Successful CI checks.
- No direct force pushes.
- Review before production releases.

## Repository policy

Git tracks source code, configuration templates,
tests and documentation.

Datasets, generated checkpoints, logs, and
sensitive credentials belong outside Git.
