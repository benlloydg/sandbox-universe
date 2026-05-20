.PHONY: install test lint typecheck check repro clean

install:
	pip install -e ".[dev]"

test:
	PYTHONPATH=src:. python -m unittest discover -s tests -v

lint:
	ruff check src tests analysis benchmarks

typecheck:
	mypy src

check: lint typecheck test

# Reproduce the v0 sidecar isolation analysis from saved results.json.
# Needs nothing external — runs against committed evidence.
analysis:
	PYTHONPATH=. python -m analysis.sidecar_isolation \
		--results reports/v0/results.json \
		--output reports/v0/analysis/sidecar-isolation.md

# Full benchmark run. Requires installed lanes (e.g. pip install aeonik-ingrain)
# and any external services those lanes need (Hermes, Hindsight, OpenViking).
# Override LANE on the command line: `make run LANE=ingrain-sidecar`.
LANE ?= hermes-default
run:
	PYTHONPATH=src python -m sandbox_universe.cli run --lane $(LANE) --universes-version v0 --output-dir ./run-output

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache build dist *.egg-info
	find . -name __pycache__ -type d -exec rm -rf {} +
