.PHONY: install run test migrate

VENV = venv/bin/activate

install:
	python -m venv venv
	bash -c "source $(VENV) && pip install -r requirements/dev.txt"

run:
	bash -c "source $(VENV) && uvicorn src.main:app --reload --host 0.0.0.0 --port 8000"

test:
	bash -c "source $(VENV) && pytest"

migrate:
	bash -c "source $(VENV) && alembic upgrade head"