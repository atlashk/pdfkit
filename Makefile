# PDF Kit — developer Makefile
#
# Targets are grouped into install (dependency setup) and run (local dev
# processes). The backend runs from its own virtualenv; the frontend from npm.
# On Windows, single-service targets work from any shell; the combined
# `make run` (both servers via trap/wait) still requires a POSIX shell
# such as Git Bash.
#
# Usage:
#   make install            # install backend + frontend
#   make install backend    # install backend only
#   make install frontend   # install frontend only
#   make run                # run backend + frontend together
#   make run backend        # run backend only
#   make run frontend       # run frontend only

BACKEND  := backend
FRONTEND := frontend

# venv layout differs by platform (Windows: Scripts, POSIX: bin).
# Paths are kept forward-slash and quoted at use sites: cmd.exe splits an
# unquoted `foo/bar` command at the slash, but accepts it quoted.
ifeq ($(OS),Windows_NT)
  VENV_BIN := .venv/Scripts
else
  VENV_BIN := .venv/bin
endif

PYTHON := $(BACKEND)/$(VENV_BIN)/python

# The service name is passed as an extra goal (e.g. `make run backend`), so
# pull it out of the goals list. Empty means "act on both services".
ARGS := $(filter $(BACKEND) $(FRONTEND),$(MAKECMDGOALS))

.PHONY: install run $(BACKEND) $(FRONTEND)

## install: install dependencies — all, or `make install backend|frontend`
install:
ifeq ($(strip $(ARGS)),)
	@$(MAKE) --no-print-directory install $(BACKEND)
	@$(MAKE) --no-print-directory install $(FRONTEND)
else ifeq ($(strip $(ARGS)),$(BACKEND))
	cd $(BACKEND) && python -m venv .venv
	"$(PYTHON)" -m pip install --upgrade pip
	"$(PYTHON)" -m pip install -r $(BACKEND)/requirements-dev.txt
else ifeq ($(strip $(ARGS)),$(FRONTEND))
	cd $(FRONTEND) && npm install
endif

## run: start dev servers — both, or `make run backend|frontend`
run:
ifeq ($(strip $(ARGS)),)
	@echo "Starting API + frontend (Ctrl-C to stop all)..."
	@trap 'kill 0' INT TERM; \
	$(MAKE) --no-print-directory run $(BACKEND) & \
	$(MAKE) --no-print-directory run $(FRONTEND) & \
	wait
else ifeq ($(strip $(ARGS)),$(BACKEND))
	cd $(BACKEND) && "$(VENV_BIN)/python" -m uvicorn app.main:app --reload --port 8000
else ifeq ($(strip $(ARGS)),$(FRONTEND))
	cd $(FRONTEND) && npm run dev
endif

# `backend` / `frontend` are only arguments to install/run, never built on
# their own — this no-op rule stops make from erroring on them as goals.
$(BACKEND) $(FRONTEND):
	@:
