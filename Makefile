.PHONY: install lint test run image scan

install:
	pip install -r requirements-dev.txt

lint:
	ruff check . && ruff format --check . && mypy app

test:
	pytest

run:
	uvicorn app.main:app --reload

image:
	docker build -t orders-api:local .

scan: image
	trivy image --severity HIGH,CRITICAL orders-api:local
