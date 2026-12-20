# AGENTS.md

## Product

enecoQ Data Fetcher is a CLI that fetches power usage, cost, and CO2 emissions from enecoQ, the power data service inside Family Net Japan's CYBERHOME. enecoQ has no public API, so the tool scrapes it with Playwright.

The JSON output keys are a contract: users parse them from cron jobs and Home Assistant sensors, so do not rename or remove them.

Everything written to stdout, JSON, or unit attributes of the data models is English (`JPY`, not `円`), because Japanese text in these outputs gets garbled on some terminals and consumers. Credentials must never reach logs.

## Scraping

Selectors and element IDs must come from the live enecoQ pages, not from guesses: inspect the actual HTML with a browser automation tool before writing or changing a selector. When a page needs a login, ask for the enecoQ credentials in the chat; they are not stored in the repository.

## Development

Use uv, not pip. Tests do not use pytest: run all of them with `./tests/run_tests.sh`, or one file with `PYTHONPATH=src uv run python tests/test_fetcher.py`. Each test file must run its own tests from an `if __name__ == "__main__":` block, because that is how `run_tests.sh` invokes it.

`make release-patch`, `make release-minor`, and `make release-major` run `scripts/bump_version.sh` with `--push`: they require a clean `main` in sync with origin, compute the next version from the latest `vX.Y.Z` tag on origin (a tag with leading zeros does not count), refuse a `HEAD` that origin already released, tag `HEAD`, and push only the tag, and CI then publishes to PyPI, so run them only when asked. No release commit exists: `__version__` in `src/enecoq_data_fetcher/__init__.py` stays at the placeholder `0.0.0`, and `release.yml` runs `scripts/set_version.sh` to write the tag's version before building and checks that the wheel carries it. PyPI Trusted Publishing is bound to `.github/workflows/release.yml` and the `release` environment, so do not rename either.

Follow the Google Python Style Guide, including its rule to import modules rather than individual classes or functions (`from enecoq_data_fetcher import fetcher`, then `fetcher.fetch_data()`).

## Dependencies and security

A new dependency or version must be actively maintained and free of known vulnerabilities. Aikido Safe Chain cannot enforce a minimum package age for Python, so `[tool.uv] exclude-newer = "4 days"` in `pyproject.toml` applies the cooldown to every uv resolution; keep it. `uv.lock` does not cover the isolated `hatchling` build environment that `uv build` creates, so `release.yml` builds with `--build-constraints build-requirements.txt --require-hashes`. `build-requirements.txt` is compiled from `build-requirements.in` with the command in its header, and the `uv` entry in `.github/dependabot.yml` keeps it current; run that command with an empty user-level uv configuration after changing `[build-system] requires`. Every workflow that installs packages, `release.yml` included, sets up Safe Chain first. Before committing a dependency change, run `osv-scanner --lockfile=uv.lock` and the tests. Keep the Safe Chain and OSV-Scanner jobs in `.github/workflows/dependency-scan.yml` intact.

Report vulnerabilities in this project through a GitHub Security Advisory, not a public issue.

## Commits

Include a body that explains what changed and why. Use the module name (`authenticator`, `cli`, `config`, `controller`, `exceptions`, `exporter`, `fetcher`, `logger`, `models`) as the Conventional Commits scope.

## Validation

Before pushing, run `uvx pre-commit run --all-files` and, after `uv sync --extra test`, `./tests/run_tests.sh`, and commit any files the hooks reformat. Stage new files first, because `--all-files` skips untracked files. CI runs the same hooks, and `core.hooksPath` points at git-defender, so `pre-commit install` cannot run them at commit time.
