.PHONY: install test lint quick run animation learning match clean

install:
	pip install -r requirements.txt -r requirements-dev.txt

test:
	pytest -q

lint:
	ruff check src tests

quick:
	python run_simulation.py --quick

run:
	python run_simulation.py

animation:
	python visualize_rally.py

learning:
	python visualize_learning.py

match:
	python run_match_simulation.py

clean:
	rm -rf .pytest_cache .ruff_cache
	python -c "import shutil; shutil.rmtree('results', ignore_errors=True)"
