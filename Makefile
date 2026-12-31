.PHONY: install lint test check playground sample hosts profile

install:            ## venv + deps
	uv sync --extra dev -p 3.12

lint:
	uv run ruff check src tests playground

test:               ## offline tests (fake backend, sample carts)
	uv run pytest -q

check: lint test

playground:         ## http://<laptop-ip>:8795, open it on your phone (same Wi-Fi)
	uv run gainkart playground

profile:            ## copy the samples to data/profiles/me/ (git-ignored) for your real details
	uv run gainkart init-profile

sample:             ## run the whole agent on the sample carts, in the terminal
	uv run gainkart run --sample

hosts:              ## is the model host reachable?
	uv run gainkart hosts
