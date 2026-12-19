# SunShare : raccourcis pour Linux et macOS (sous Windows, make.bat joue le même rôle).
PY := $(shell [ -x .venv/bin/python ] && echo .venv/bin/python || echo python3)
TASKS := setup demo run test train experiments report replay spade data build captures

.PHONY: help $(TASKS)
help:
	@$(PY) tools/tasks.py
$(TASKS):
	@$(PY) tools/tasks.py $@
