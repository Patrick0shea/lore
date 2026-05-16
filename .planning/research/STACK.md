# Stack Research

**Domain:** LLM-powered knowledge extraction CLI / process mining from Slack exports
**Researched:** 2026-05-16
**Confidence:** HIGH (all versions verified against official PyPI/GitHub releases as of research date)

---

## Verdict on Chosen Stack

The pre-specified stack (Python 3.11+, Anthropic SDK, Pydantic, Rich, pytest, plain JSON/Markdown) is **fully sound** for this use case. No changes recommended. The gaps below are additions, not corrections.

---

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| Python | 3.11+ (use 3.12 for new env) | Runtime | 3.11 is the floor; 3.12 has measurably faster interpreter, same compatibility surface for all listed deps |
| anthropic | `>=0.102.0` | Claude API client + structured output | v0.102.0 is current (2026-05-13); provides `client.messages.parse()` with native Pydantic integration, and `client.messages.count_tokens()` — both needed for this pipeline |
| pydantic | `>=2.13.4` | Data validation, schema definition, structured output target | v2.13.4 is current (2026-05-06); v2 required for `client.messages.parse(output_format=YourModel)` — the SDK transforms your Pydantic model to JSON schema automatically |
| typer | `>=0.25.1` | CLI framework | v0.25.1 current (2026-04-30); type-hint-driven, auto-generates help text, integrates cleanly with Rich for styled output. Preferred over Click for greenfield in 2026 because it eliminates decorator boilerplate |
| rich | `>=15.0.0` | Terminal output styling | v15.0.0 current (2026-04-12); already specified; pairs with Typer natively via `typer.echo()` + `rich.console.Console` for progress bars, conflict report tables, panels |
| pytest | `>=9.0.2` | Test runner | v9.0.2 current (2026-04-07); already specified |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| python-dotenv | `>=1.2.2` | `ANTHROPIC_API_KEY` management from `.env` | Always — keeps credentials out of code; load at CLI entrypoint before any SDK calls |
| pytest-asyncio | `>=1.3.0` | Async test support | Use if any pipeline stages call `client.messages.create()` via the async SDK (`AsyncAnthropic`); Phase 1 can be sync only but flag for later |
| ruff | `>=0.15.13` | Linting + formatting (replaces black + flake8 + isort) | Dev-only; single Rust binary, no config sprawl; configure in `pyproject.toml` under `[tool.ruff]` |
| uv | `>=0.11.14` | Package manager + virtualenv (replaces pip + venv + pyenv) | Dev toolchain; `uv sync`, `uv run pytest`; lock file at `uv.lock`; 10-100x faster than pip |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| uv | Dependency management, venv, Python version pinning | Single binary. Use `uv init`, `uv add anthropic pydantic typer rich python-dotenv`, `uv add --dev pytest ruff pytest-asyncio`. Generates `pyproject.toml` and `uv.lock` |
| ruff | Lint + format in one pass | `ruff check .` and `ruff format .`; configure `select = ["E", "F", "I", "UP"]` minimum |
| pyproject.toml | Single config file | All tool config (ruff, pytest, mypy if added) lives here; no `setup.cfg`, no `requirements.txt` |

---

## Installation

```bash
# Bootstrap project with uv (replaces pip install + venv)
uv init company-brain
cd company-brain
uv python pin 3.12

# Core runtime dependencies
uv add anthropic>=0.102.0 pydantic>=2.13.4 typer>=0.25.1 rich>=15.0.0 python-dotenv>=1.2.2

# Dev dependencies
uv add --dev pytest>=9.0.2 pytest-asyncio>=1.3.0 ruff>=0.15.13

# Run tests
uv run pytest

# Run CLI
uv run python -m noledge ingest ./slack-export/
```

### pyproject.toml skeleton

```toml
[project]
name = "noledge"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "anthropic>=0.102.0",
    "pydantic>=2.13.4",
    "typer>=0.25.1",
    "rich>=15.0.0",
    "python-dotenv>=1.2.2",
]

[project.scripts]
noledge = "noledge.cli:app"

[dependency-groups]
dev = [
    "pytest>=9.0.2",
    "pytest-asyncio>=1.3.0",
    "ruff>=0.15.13",
]

[tool.ruff]
target-version = "py311"
select = ["E", "F", "I", "UP", "B"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

---

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| typer | click | If you need advanced plugin systems or the team is already deep in Click decorators — neither case applies here |
| typer | argparse | Only for stdlib-only constraints (e.g., distributing without pip); never for a full CLI project |
| uv | poetry | Poetry has broader adoption but slower resolution and no built-in Python version management; uv is now the 2026 default for greenfield |
| uv | pip + venv | Legacy; no lockfile, slower, no Python pinning — avoid for new projects |
| ruff | black + flake8 + isort | Only if existing codebase already has black config checked in; for greenfield, ruff does all three jobs faster |
| native Pydantic + `messages.parse()` | instructor library | Use instructor if you need automatic retry-on-validation-failure with multi-provider support; for a single-provider Anthropic-only tool with Phase 1 scope, native SDK is sufficient and has fewer moving parts |
| plain JSON + Markdown files | SQLite | SQLite is better at query time for large volumes; at Phase 1 scale (hundreds of messages, dozens of rules), file-based is correct — simpler, zero infra, auditable |
| `client.messages.count_tokens()` | tiktoken | tiktoken is OpenAI's tokenizer; Claude uses its own tokenizer. The Anthropic SDK token counting API is free, accurate, and model-specific — always prefer it over third-party approximations for Claude |

---

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| LangChain | Adds heavy abstraction over a 3-function pipeline (ingest → extract → output); the indirection is not worth it when you control the full pipeline; versioning and breaking changes are frequent | Direct Anthropic SDK |
| tiktoken | OpenAI tokenizer; gives wrong counts for Claude models | `client.messages.count_tokens()` |
| instructor library (Phase 1) | Adds a dependency and retry logic you don't need until Phase 2 when extraction reliability is being stress-tested | `client.messages.parse(output_format=YourModel)` |
| requirements.txt workflow | No lockfile semantics, no Python version pinning, slow | uv + `uv.lock` |
| black + isort + flake8 separately | Three tools doing what ruff does in one sub-second pass | ruff |
| httpx directly | The Anthropic SDK already wraps httpx; don't call the API directly | anthropic SDK |
| openai package | Wrong provider; the SDK is not compatible with Anthropic's API despite surface similarity | anthropic SDK |

---

## Stack Patterns by Variant

**For structured rule extraction (primary use case):**
- Use `client.messages.parse(output_format=RuleSet)` with a Pydantic model as the return type
- The SDK auto-converts the Pydantic schema to Claude's JSON format and validates the response
- Set `model_config = ConfigDict(extra='forbid')` on Pydantic models to ensure clean schema generation

**For conflict detection (keyword grouping, Phase 1):**
- Pure Python `collections.defaultdict` grouping by keyword — no extra libraries needed
- Only add embeddings (e.g., sentence-transformers) in Phase 2 if keyword matching proves insufficient

**For CLI command structure:**
- Typer app with subcommands: `noledge ingest`, `noledge conflicts`, `noledge lint`, `noledge query`
- Rich console for conflict report tables and progress; Typer handles argument parsing

**For token budget management:**
- Call `client.messages.count_tokens()` before each LLM call when context window risk exists
- At Phase 1 scale (hundreds of messages) this is optional — flag for Phase 2 when processing larger exports

---

## Version Compatibility

| Package | Compatible With | Notes |
|---------|-----------------|-------|
| anthropic>=0.102.0 | pydantic>=2.x | SDK's `messages.parse()` requires Pydantic v2; v1 not supported |
| typer>=0.25.1 | rich>=15.0.0 | Typer uses Rich internally for its help output; versions are compatible |
| pytest>=9.0.2 | pytest-asyncio>=1.3.0 | pytest-asyncio 1.x requires pytest >=7.0; 9.x is compatible |
| python-dotenv>=1.2.2 | Python 3.11, 3.12 | 1.2.2 added Python 3.14 support and dropped 3.9; 3.11/3.12 fully supported |
| ruff>=0.15.13 | Python 3.11+ target | Set `target-version = "py311"` in pyproject.toml |

---

## Gaps in Specified Stack Worth Flagging

These are not blocking issues — they are deliberate omissions that will surface in Phase 2.

1. **No CLI framework specified** — Typer fills this gap. The original spec lists Anthropic SDK, Pydantic, Rich, pytest but no CLI parsing library. Typer is the natural choice given Rich is already chosen (they integrate).

2. **No toolchain specified** — uv + ruff are the 2026 standard for greenfield Python; add them as dev tooling from day one to avoid retrofitting later.

3. **No `.env` handling** — python-dotenv needed for `ANTHROPIC_API_KEY` management; trivially small dependency but must be explicit.

4. **Model pin is slightly stale** — `claude-sonnet-4-20250514` is the specified model. The Anthropic SDK now supports `claude-sonnet-4-5` and newer variants. The explicit pin is fine for Phase 1 stability; just note it will need updating. The SDK's `messages.parse()` structured output was verified to work with Sonnet 4.x models.

5. **No async strategy** — Phase 1 sync-only is correct for the described scale. Add `AsyncAnthropic` client and `pytest-asyncio` in Phase 2 when batch processing larger exports.

---

## Sources

- **PyPI: anthropic** — v0.102.0 verified via https://github.com/anthropics/anthropic-sdk-python/releases (2026-05-13)
- **PyPI: pydantic** — v2.13.4 verified via https://pypi.org/project/pydantic/ (2026-05-06)
- **PyPI: typer** — v0.25.1 verified via https://pypi.org/project/typer/ (2026-04-30)
- **PyPI: rich** — v15.0.0 verified via https://pypi.org/project/rich/ (2026-04-12)
- **PyPI: pytest** — v9.0.2 confirmed via web search cross-referencing PyPI (2026-04-07)
- **PyPI: pytest-asyncio** — v1.3.0 confirmed via PyPI search result (2025-11-10)
- **PyPI: python-dotenv** — v1.2.2 confirmed via web search cross-referencing PyPI (2026-03-01)
- **PyPI: uv** — v0.11.14 verified via https://github.com/astral-sh/uv/releases (2026-05-12)
- **PyPI: ruff** — v0.15.13 verified via https://pypi.org/project/ruff/ (2026-05-14)
- **Anthropic Structured Outputs** — https://platform.claude.com/docs/en/build-with-claude/structured-outputs — `messages.parse()` + Pydantic integration confirmed (HIGH confidence)
- **Anthropic Token Counting** — https://platform.claude.com/docs/en/build-with-claude/token-counting — `client.messages.count_tokens()` confirmed free and model-accurate (HIGH confidence)
- **Typer vs Click 2026** — https://www.pyinns.com/tools/click-vs-typer + https://dasroot.net/posts/2025/12/building-cli-tools-python-click-typer-argparse/ (MEDIUM confidence, multiple sources agree)
- **uv + ruff toolchain** — https://python.plainenglish.io/level-up-your-toolchain-uv-ruff-pyproject-toml-10-faster-python-dx + https://www.kdnuggets.com/python-project-setup-2026-uv-ruff-ty-polars (MEDIUM confidence, multiple 2025/2026 sources agree)

---

*Stack research for: Company Brain — LLM knowledge extraction CLI from Slack exports*
*Researched: 2026-05-16*
