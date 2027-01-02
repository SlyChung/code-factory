# testing

Tools that run inside a project's repositories, in the agents' environments (Python 3.10, pytest).

| File | What it is |
| --- | --- |
| `factory_req.py` | the pytest plugin for requirement-tagged tests and the pending list. Load it with `PYTHONPATH=<kit>/testing:$PYTHONPATH python -m pytest -p factory_req`; in `spaces.<name>.test`, `python -m pytest -p factory_req` is enough, as the kit puts this folder on the path of the runs it makes; `--run-owner` also runs the tests marked `run="owner"`; `--req-partial`, for a quick run of part of the suite, makes a pending ID with no collected test a note instead of an error. Its docstring has the rules; `method/testing.md` says why |
| `factory_outcomes.py` | the pytest plugin that writes down how each test of a run ended, with its tags. The kit loads it itself, where it runs a space's suite once (`bin/takein.py`) |

Its tests are the kit's `tests/test_factory_req.py`: real pytest sessions on throwaway repositories, on this
interpreter or the one `FACTORY_PYTEST_PYTHON` names.
