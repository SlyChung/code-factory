"""v2.0.0 (part 3, K1): the witness of a run in an order's copy (bin/copies.py). First on such a run's path, so each Python of it loads this
as it starts. It writes down where each module of the space was loaded from: a line of COPY_WITNESS, "<module><tab><file or folder>".

It looks twice: as a module is found, which a process that is killed or leaves by os._exit has told by then too; and at the end, in what is
loaded, for a module that came in by a finder set before this one. It changes nothing of what is loaded, and never raises. Standard library
only; it runs on whatever Python 3 the space runs on. Then the environment's own sitecustomize, which this one hides, is run."""
import os
import sys


def _start():
    told, names = os.environ.get("COPY_WITNESS"), set(filter(None, os.environ.get("COPY_MODULES", "").split(",")))
    if not told or not names:
        return
    said = set()

    def say(name, at):
        if not at or (name, at) in said:
            return
        said.add((name, at))
        try:
            with open(told, "a") as h:
                h.write("%s\t%s\n" % (name, os.path.abspath(at)))
        except Exception:
            pass

    def place(spec):
        if spec is None:
            return []
        if spec.origin and spec.origin not in ("built-in", "frozen", "namespace"):
            return [spec.origin]
        return list(spec.submodule_search_locations or ())

    class Witness:
        @staticmethod
        def find_spec(name, path=None, target=None):
            if name in names and path is None:
                for finder in list(sys.meta_path):
                    look = getattr(finder, "find_spec", None)
                    if finder is Witness or look is None:
                        continue
                    spec = look(name, path, target)
                    if spec is not None:
                        for at in place(spec):
                            say(name, at)
                        return spec
            return None

    def at_the_end():
        for name in names:
            m = sys.modules.get(name)
            if m is None:
                continue
            try:
                for at in [m.__file__] if getattr(m, "__file__", None) else list(getattr(m, "__path__", ())):
                    say(name, at)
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
