# Local development for The Public Ledger.
# See README.md → Local development.

.PHONY: setup dev stop reset seed migrate

setup:
	./scripts/dev.sh setup

dev:
	./scripts/dev.sh start

stop:
	./scripts/dev.sh stop

reset:
	./scripts/dev.sh reset

seed:
	./scripts/dev.sh seed

migrate:
	./scripts/dev.sh migrate
