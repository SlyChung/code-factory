"""v2.0.0 (part 3, K1): the witness of a run in an order's copy (bin/copies.py). First on such a run's path, so each Python of it loads this
as it starts. It writes down where each module of the space was loaded from: a line of COPY_WITNESS, "<module><tab><file>", or, for a package
with no __init__.py, "<module><tab><folder>" and a tab and a folder more for each further one it is made of, in the order they are searched.

It looks twice: as a module is found, which a process that is killed or leaves by os._exit has told by then too; and at the end, in what is
loaded, for a module that came in by a finder set before this one. It changes nothing of what is loaded, and never raises. Standard library
only; it runs on whatever Python 3 the space runs on. Then the environment's own sitecustomize, which this one hides, is run."""
import os
import sys


def _start():
    told, names = os.environ.get("COPY_WITNESS"), set(filter(None, os.environ.get("COPY_MODULES", "").split(",")))
    if not told:
        return
    try:
        open(told, "a").close()                      # that it was here at all
    except Exception:
        pass
    outcomes = bool(os.environ.get("KIT_OUTCOMES"))          # a run whose tests are written down one by one (testing/factory_outcomes.py)
    if not names and not outcomes:
        return
    said = set()

    def say(name, *at):
        if not all(at) or not at or (name, at) in said:
            return
        said.add((name, at))
        try:
            with open(told, "a") as h:
                h.write("%s\t%s\n" % (name, "\t".join(map(os.path.abspath, at))))
        except Exception:
            pass

    def place(spec):
        if spec is None:
            return []
        if spec.origin and spec.origin not in ("built-in", "frozen", "namespace"):
            return [spec.origin]
        return list(spec.submodule_search_locations or ())

    def one_by_one():
        """Pytest itself is loaded here: the kit's plugin beside whatever plugins the command names. It takes its name away again as it is
        loaded, as a pytest begun from here with a path of its own would not find it."""
        plugins = [p for p in os.environ.get("PYTEST_PLUGINS", "").split(",") if p]
        if "factory_outcomes" not in plugins:
            os.environ["PYTEST_PLUGINS"] = ",".join(["factory_outcomes"] + plugins)

    class Witness:
        @staticmethod
        def find_spec(name, path=None, target=None):
            if outcomes and name == "_pytest" and path is None and os.environ.get("KIT_OUTCOMES"):
                one_by_one()
            if name in names and path is None:
                for finder in list(sys.meta_path):
                    look = getattr(finder, "find_spec", None)
                    if finder is Witness or look is None:
                        continue
                    spec = look(name, path, target)
                    if spec is not None:
                        say(name, *place(spec))
                        return spec
            return None

    def at_the_end():
        for name in names:
            m = sys.modules.get(name)
            if m is None:
                continue
            try:
                say(name, *([m.__file__] if getattr(m, "__file__", None) else getattr(m, "__path__", ())))
            except Exception:
                pass

    import atexit
    atexit.register(at_the_end)
    sys.meta_path.insert(0, Witness)


def _the_hidden_one():
    here = os.path.dirname(os.path.abspath(__file__))
    for folder in sys.path:
        at = os.path.join(folder or ".", "sitecustomize.py")
        if os.path.abspath(folder or ".") != here and os.path.isfile(at):
            with open(at, "rb") as h:
                exec(compile(h.read(), at, "exec"), {"__name__": "sitecustomize", "__file__": at})
            return


try:
    _start()
except Exception:
    pass
_the_hidden_one()
