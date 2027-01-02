#!/usr/bin/env python3
"""v22.1 (K4): a test's starting shape is built once in a process and copied for every test after.

Many tests begin from a whole factory: the kit copied, repositories made and committed to, a release installed. The first
test of a process that asks for a shape builds it as ever, and a copy of the finished folder is kept beside it, closed to
the tests; each later test gets that copy put back at the same path. The path is the same because the files hold it (the
settings, the hooks' commands, git's own records), so a copy is the folder that was built, not one like it. A copy keeps
every file's time and mode, and nothing a test does to its own reaches the kept one.

    @shapes.built_once("tmp")            # the attribute that holds the folder the setUp makes
    def setUp(self): ...

Two classes share a shape when everything the setUp's own class defines is the same in both; one that says another
release, or replaces a method, gets its own. A setUp that does more than make a folder and set plain values (it changes the
environment, or leaves something else to clean up) is not shared: it runs each time. KIT_FRESH_SHAPES in the environment
builds every shape afresh.
"""
import atexit
import functools
import inspect
import os
import shutil
import subprocess
import tempfile
import types
import unittest

_kept = {}                 # key -> {"path", "copy", "values"}, or None for a setUp that cannot be shared
_building = []             # the setUps under way: a shape built inside another is part of it
_OF_UNITTEST = set(vars(unittest.TestCase("run")))
_store = []                # the folder the kept copies are in, once there is one


def _same(value):
    return repr(value) if isinstance(value, (str, int, float, bool, bytes, tuple, list, dict, set, type(None))) else id(
        value)


def _key(test, setup, owner):
    """What the setUp can depend on: every name its own class and that one's parents define, as this test has it; every
    value a class below them adds, since a method it overrides can read one; what the test was given before it; and
    the environment."""
    names = {n for c in owner.__mro__ if c.__module__ != "unittest.case" and c is not object for n in vars(c)}
    names |= {n for c in type(test).__mro__ if c.__module__ != "unittest.case" and c is not object
              for n, v in vars(c).items() if not callable(v) and not isinstance(v, (property, staticmethod, classmethod))}
    given = tuple((n, _same(v)) for n, v in sorted(vars(test).items()) if n not in _OF_UNITTEST)
    return (id(setup), given, repr(sorted(os.environ.items()))) + tuple((n, _same(inspect.getattr_static(type(test), n))) for n in sorted(names)
                                if not n.startswith(("test", "__")) and n not in ("runTest", "setUp"))


def _plain(value):
    """A copy of a value a setUp left on the test, or TypeError for one that cannot be given to another test."""
    if isinstance(value, types.ModuleType):
        return value
    if isinstance(value, (str, int, float, bool, bytes, type(None))):
        return value
    if isinstance(value, dict):
        return {_plain(k): _plain(v) for k, v in value.items()}
    if type(value) in (list, tuple, set):
        return type(value)(_plain(v) for v in value)
    raise TypeError(type(value))


def _copy(src, dest):
    # cp -a keeps times, modes and links; nothing in a shape is owned by anyone else. What is in it is copied, not the folder: where a
    # process the test before left behind made the folder again meanwhile, cp would put the folder inside it
    for last in (False, True):
        try:
            return subprocess.run(["cp", "-a", src + "/.", dest], check=True, stdin=subprocess.DEVNULL)
        except subprocess.CalledProcessError:
            if last:
                raise
            shutil.rmtree(dest, ignore_errors=True)        # a process the test before left behind wrote there as it was copied


def _forget():
    if _store and _store[0][1] == os.getpid():
        shutil.rmtree(_store[0][0], ignore_errors=True)


def _keep(path, values):
    if not _store:
        _store.append((tempfile.mkdtemp(prefix="shapes-"), os.getpid()))
        atexit.register(_forget)
    kept = os.path.join(_store[0][0], str(len(_kept)))
    _copy(path, kept)
    return {"path": path, "copy": kept, "values": values}


def built_once(folder):
    def wrap(setup):
        @functools.wraps(setup)
        def setUp(self):
            owner = next(c for c in type(self).__mro__ if vars(c).get("setUp") is setUp)
            key = _key(self, setup, owner)
            shape = _kept.get(key)
            if shape and not os.path.lexists(shape["path"]):
                _copy(shape["copy"], shape["path"])
                self.__dict__.update({k: _plain(v) for k, v in shape["values"].items()})
                self.addCleanup(shutil.rmtree, shape["path"], ignore_errors=True)
                return
            before, env, cleanups = dict(self.__dict__), dict(os.environ), len(self._cleanups)
            _building.append(setup)
            try:
                setup(self)
            finally:
                _building.pop()
            if _building or key in _kept or os.environ.get("KIT_FRESH_SHAPES"):
                return
            _kept[key] = None
            values = {k: v for k, v in self.__dict__.items() if k not in before}
            if dict(os.environ) == env and len(self._cleanups) == cleanups + 1:
                try:
                    values = {k: _plain(v) for k, v in values.items()}
                except TypeError:
                    return
                _kept[key] = _keep(getattr(self, folder), values)
        return setUp
    return wrap
