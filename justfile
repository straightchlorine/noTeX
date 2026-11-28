default:
    @just --list

# Format the code and the YAML, apply safe lint fixes
fmt:
    uv run ruff format .
    uv run ruff check --fix .
    yamlfmt -gitignore_excludes .

# Format, lint, types, YAML, tests (CI also builds and checks the wheel)
check:
    uv run ruff format --check .
    uv run ruff check .
    uv run mypy
    uv run yamllint --strict .
    uv run pytest
