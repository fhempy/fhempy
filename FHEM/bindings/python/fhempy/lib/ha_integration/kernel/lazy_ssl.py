"""Saves the memory of certificates nobody uses.

Home Assistant's helper util/ssl.py prepares 24 SSL contexts when it is imported,
every second one with its own copy of all certificates: 15 MB. An integration
uses one or two of them. Here the helper stays as it is, only its cache starts
empty: it creates each context when it is needed, and keeps it.
"""

import functools
import sys
from importlib.machinery import PathFinder, SourceFileLoader

HELPER = "homeassistant.util.ssl"


class _Loader(SourceFileLoader):
    def exec_module(self, module):
        cached = {}

        def cache(func):
            """for the import: remembers the function, but doesn't call it"""
            if func.__module__ != HELPER:
                # another thread imports something at the same time
                return original(func)
            cached[func.__name__] = original(func)
            return lambda *_: None

        original, functools.cache = functools.cache, cache
        try:
            super().exec_module(module)
        finally:
            functools.cache = original
        vars(module).update(cached)


class _Finder:
    @staticmethod
    def find_spec(name, path=None, target=None):
        if name != HELPER:
            return None
        spec = PathFinder.find_spec(name, path, target)
        if spec is not None:
            spec.loader = _Loader(name, spec.origin)
        return spec


def install():
    sys.meta_path.insert(0, _Finder)
