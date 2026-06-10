PYTHON ?= python3

.PHONY: check-python install test lint typecheck check repro verify-reports validate-run clean

check-python:
	$(PYTHON) -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 'Python 3.10+ required; set PYTHON=/path/to/python3.10')"

install: check-python
	$(PYTHON) -m pip install -e ".[dev]"

test: check-python
	PYTHONPATH=src:. $(PYTHON) -m unittest discover -s tests -v

lint: check-python
	$(PYTHON) -m ruff check src tests analysis benchmarks examples

typecheck: check-python
	$(PYTHON) -m mypy src

check: lint typecheck test verify-reports

# Reproduce the v0 sidecar isolation analysis from saved results.json.
# Needs nothing external — runs against committed evidence.
analysis: check-python
	PYTHONPATH=. $(PYTHON) -m analysis.sidecar_isolation \
		--results reports/v0/results.json \
		--output reports/v0/analysis/sidecar-isolation.md

verify-reports: check-python
	PYTHONPATH=src:. $(PYTHON) -m sandbox_universe.cli verify-reports --reports-dir reports --readme README.md

validate-run: check-python
ifndef RUN
	$(error RUN is required, e.g. make validate-run RUN=reports/longmemeval-oracle-50-stratified/hermes-default)
endif
	PYTHONPATH=src:. $(PYTHON) -m sandbox_universe.cli validate-run $(RUN)

# Full benchmark run. Requires installed lanes (e.g. pip install aeonik-ingrain)
# and any external services those lanes need (Hermes, Hindsight, OpenViking).
# Override LANE on the command line: `make run LANE=ingrain-sidecar`.
LANE ?= hermes-default
run: check-python
	PYTHONPATH=src $(PYTHON) -m sandbox_universe.cli run --lane $(LANE) --universes-version v0 --output-dir ./run-output

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache build dist *.egg-info
	find . -name __pycache__ -type d -exec rm -rf {} +
