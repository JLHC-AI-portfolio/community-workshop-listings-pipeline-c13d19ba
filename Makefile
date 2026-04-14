PYTHON ?= python3.11
VENV ?= .venv
BROWSER_MODE ?= auto
PIP := $(VENV)/bin/pip
PYTHON_BIN := $(VENV)/bin/python
PLAYWRIGHT := $(VENV)/bin/playwright

.PHONY: install install-browser run test serve-fixtures clean

install:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	$(PIP) install -e .

install-browser:
	$(PLAYWRIGHT) install chromium

run:
	$(PYTHON_BIN) -m community_workshop_pipeline.cli run --browser-mode $(BROWSER_MODE)

test:
	$(PYTHON_BIN) -m pytest

serve-fixtures:
	$(PYTHON_BIN) -m community_workshop_pipeline.cli serve-fixtures

clean:
	rm -rf tmp/*
	rm -f artifacts/latest/workshop_catalog.csv artifacts/latest/workshop_catalog.json artifacts/latest/run_report.html
