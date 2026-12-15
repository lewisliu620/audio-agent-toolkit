PYTHON ?= python3
SRC := src

.PHONY: all test demo capture samples clean

all: test

samples:
	$(PYTHON) examples/generate_examples.py

test:
	PYTHONPATH=$(SRC) $(PYTHON) -m pytest tests/ -q

demo:
	bash scripts/demo.sh

capture:
	$(PYTHON) scripts/capture_ui.py

clean:
	rm -rf .pytest_cache $(SRC)/*.egg-info examples/samples
	find . -type d -name __pycache__ -exec rm -rf {} +
