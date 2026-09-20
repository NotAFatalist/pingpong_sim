.PHONY: install test lint quick run animation learning match full-match derive history adversarial video clean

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

video:
	python render_match_video.py --strategy thompson --seed 19

match:
	python run_match_simulation.py

full-match:
	python run_full_match.py --strategy thompson --difficulty hard

derive:
	python derive_matrix.py --rallies-per-cell 400

history:
	python history.py --stats

adversarial:
	python run_simulation.py --matrix rally --adversarial --adversarial-rallies 100000

clean:
	rm -rf .pytest_cache .ruff_cache
	python -c "import shutil; shutil.rmtree('results', ignore_errors=True)"
