# List targets
help:
	@just --list --unsorted

# Remove build output and virtualenv
clean:
	rm -rf _output .venv

# Sync dependencies into the local virtualenv
sync:
	uv sync

# Run linting, formatting, and type checks
check:
	uv run ruff check .
	uv run ruff format --check .
	uv run ty check .

# Build a local copy of the blog
build:
	uv run python generate.py

# Serve the blog locally and rebuild on source file changes
serve:
	uv run python generate.py --serve --open

alias server := serve
