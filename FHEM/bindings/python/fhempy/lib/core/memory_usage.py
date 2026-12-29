"""Which module, device or library of this process holds the memory.

Python doesn't count memory per module. measure() follows all references of
each device first, then of the background tasks, then of the variables, classes
and functions of all imported modules. Every object counts once, for the first
one it's reached from. Objects of other devices and variables of other modules
aren't followed, they belong to their own device or module.

A big process has several million objects. The walk runs in the event loop in
slices of a few ms, so FHEM and all devices go on meanwhile. It isn't done in a
thread: dropping the last reference of an object there would run its cleanup in
the wrong thread. Everything else may change dicts between two slices, so the
walk loops over copies. Seen objects are bits by address instead of a set of ids, 400
MB of objects need about 3 MB for it instead of more than 100 MB.
"""

import asyncio
import ctypes
import gc
import heapq
import sys
import time
import types

from . import memory

# one slice blocks the event loop this long, the pause leaves most of the CPU
# to everything else (s)
SLICE = 0.008
PAUSE = 0.016
# objects between two looks at the clock
STEP = 200
# collections from this length on can be listed as the biggest ones
MIN_LENGTH = 1000
BIGGEST = 10
# a class or function is named when it holds this much (e.g. a cache)
NAMED_CODE = 256 * 1024
# the walk stops after finding this many times the memory of the process
LIMIT = 1.25
# up to this size Python has its own memory pools, malloc is used above
SMALL_OBJECT = 512

DEVICE, CORE, LIBRARY = "device", "core", "library"
CODE = "code"
LIB_PACKAGE = "fhempy.lib."

FUNCTIONS = (types.FunctionType, types.BuiltinFunctionType)
C_METHODS = (types.MethodDescriptorType, types.WrapperDescriptorType)
ATOMIC = frozenset((str, bytes, bytearray, int, float, complex, bool, type(None)))
SIZED = frozenset((dict, list, set, frozenset, tuple))


class Seen:
    """Addresses of objects as bits (objects are aligned to 16 bytes)."""

    def __init__(self):
        self._chunks = {}

    def add(self, obj):
        """False if the object was added before"""
        bit = id(obj) >> 4
        chunk = self._chunks.get(bit >> 16)
        if chunk is None:
            chunk = self._chunks[bit >> 16] = bytearray(8192)
        index, mask = (bit & 0xFFFF) >> 3, 1 << (bit & 7)
        if chunk[index] & mask:
            return False
        chunk[index] |= mask
        return True


def has_c_size(kind):
    """False if the class has an own __sizeof__ in Python. It's looked up in
    the dicts, getattr would already run code of some classes (e.g. mocks)."""
    for cls in type.__dict__["__mro__"].__get__(kind):
        method = cls.__dict__.get("__sizeof__")
        if method is not None:
            return type(method) in C_METHODS
    return False


def module_owner(name, packages=()):
    """(kind, name) of an imported module, packages: fhempy's module types"""
    name = name if isinstance(name, str) and name else "python"
    if name.startswith(LIB_PACKAGE):
        first = name[len(LIB_PACKAGE) :].split(".", 1)[0]
        if first in packages:
            return DEVICE, first
    if name == "fhempy" or name.startswith("fhempy."):
        return CORE, name.removeprefix(LIB_PACKAGE)
    return LIBRARY, name.split(".", 1)[0]


def module_packages():
    """module types of fhempy which are imported (all but the core)"""
    names = set()
    for name in sys.modules.copy():
        if name.startswith(LIB_PACKAGE) and name.count(".") > 2:
            names.add(name.split(".")[2])
    return names - {"core"}


def code_parts(code):
    return [
        code.co_consts,
        code.co_names,
        code.co_varnames,
        code.co_linetable,
        code.co_exceptiontable,
    ]


class Walk:
    """Sums up the sizes of all objects per owner and name."""

    def __init__(self, devices):
        # NAME -> instance
        self.devices = dict(devices)
        self.packages = module_packages()
        self.seen = Seen()
        # (owner, name) -> bytes
        self.sizes = {}
        self.objects = 0
        # bytes found
        self.found = 0
        # bytes of objects which don't fit into Python's own pools
        self.big_objects = 0
        # smallest first: (length, number, type name, owner, name)
        self.biggest = []
        self._classes = []
        self._queued = Seen()
        # class -> its __sizeof__ is written in C
        self._c_size = {}
        self._unit_size = 0
        self._tasks = []

    # --- one unit: all objects reached from root ------------------------------

    def _size(self, obj, kind):
        """Without running Python code of the class: it could create new
        objects with every call, the walk would never end."""
        c_size = self._c_size.get(kind)
        if c_size is None:
            c_size = self._c_size[kind] = has_c_size(kind)
        if not c_size:
            return object.__sizeof__(obj)
        try:
            return sys.getsizeof(obj, 0)
        except Exception:
            return 0

    def _count(self, obj, kind, unit):
        size = self._size(obj, kind)
        self.objects += 1
        self.found += size
        self._unit_size += size
        if size > SMALL_OBJECT:
            self.big_objects += size
        if kind in SIZED and len(obj) >= MIN_LENGTH:
            entry = (len(obj), self.objects, kind.__name__, *unit)
            add = heapq.heappush if len(self.biggest) < BIGGEST else heapq.heappushpop
            add(self.biggest, entry)

    def _queue(self, obj):
        """classes and functions are counted at the end, once"""
        if self._queued.add(obj):
            self._classes.append(obj)

    def _visit(self, obj, unit, stack, root=False):
        kind = type(obj)
        if kind is types.ModuleType or issubclass(kind, types.ModuleType):
            return
        if not root and (kind in FUNCTIONS or issubclass(kind, type)):
            # belongs to the module it's defined in
            self._queue(obj)
            return
        if not self.seen.add(obj) and not root:
            return
        self._count(obj, kind, unit)
        if kind in ATOMIC:
            return
        if kind is types.CodeType:
            stack.extend(code_parts(obj))
        else:
            stack.extend(gc.get_referents(obj))

    def _unit(self, root, owner, name):
        """generator, yields after every STEP objects"""
        unit = (owner, name)
        self._unit_size = 0
        stack = []
        # the walk may come across its own objects
        self.seen.add(stack)
        self._visit(root, unit, stack, root=True)
        steps = 0
        while stack:
            self._visit(stack.pop(), unit, stack)
            steps += 1
            if steps % STEP == 0:
                yield
        size = self._unit_size
        if name.startswith(CODE + " "):
            unit = unit if size >= NAMED_CODE else (owner, CODE)
        self.sizes[unit] = self.sizes.get(unit, 0) + size
        yield

    # --- all units -------------------------------------------------------------

    def _boundaries(self, loop):
        """objects which are only counted for their own device or module"""
        for own in (self, self.__dict__, self.seen, self.seen._chunks, sys.modules):
            self.seen.add(own)
        for own in self.__dict__.values():
            self.seen.add(own)
        self.seen.add(loop)
        for own in (*self.devices.values(), *self._tasks):
            self.seen.add(own)
        yield
        for module in sys.modules.copy().values():
            values = getattr(module, "__dict__", None)
            if type(values) is not dict:
                continue
            self.seen.add(values)
            for value in values.copy().values():
                if type(value) not in ATOMIC:
                    self.seen.add(value)
            yield

    def _walk_devices(self):
        for name, device in self.devices.items():
            kind = type(device).__module__
            owner = module_owner(kind, self.packages)
            for attribute, value in getattr(device, "__dict__", {}).copy().items():
                if value is not device and self._own(value):
                    yield from self._unit(value, owner, f"{name} {attribute}")

    def _own(self, value):
        """False for what the walk counts elsewhere: other devices, modules,
        the loop, small values; True once per object"""
        kind = type(value)
        if kind in FUNCTIONS or issubclass(kind, (type, types.ModuleType)):
            return False
        return self.seen.add(value)

    def _walk_tasks(self):
        for task in self._tasks:
            coro = task.get_coro()
            frame = getattr(coro, "cr_frame", None)
            module = frame.f_globals.get("__name__") if frame else "asyncio"
            name = getattr(coro, "__qualname__", "?")
            owner = module_owner(module, self.packages)
            yield from self._unit(task, owner, f"task {name}")

    def _walk_modules(self):
        order = {LIBRARY: 0, CORE: 1, DEVICE: 2}
        modules = [
            (module_owner(name, self.packages), module)
            for name, module in sys.modules.copy().items()
        ]
        # a module which imports something is listed before what it imports
        modules.sort(key=lambda entry: order[entry[0][0]])
        done = Seen()
        self.seen.add(done)
        # devices are counted already, sys.modules is counted by its modules
        for value in (sys.modules, *self.devices.values()):
            done.add(value)
        for owner, module in modules:
            values = getattr(module, "__dict__", None)
            if type(values) is not dict or not done.add(values):
                continue
            self.sizes[(owner, CODE)] = self.sizes.get(
                (owner, CODE), 0
            ) + sys.getsizeof(values)
            for name, value in values.copy().items():
                yield from self._variable(owner, name, value, done)

    def _variable(self, owner, name, value, done):
        kind = type(value)
        if kind in ATOMIC:
            if self.seen.add(value):
                yield from self._unit(value, owner, name)
        elif kind in FUNCTIONS or issubclass(kind, type):
            self._queue(value)
        elif not issubclass(kind, types.ModuleType) and done.add(value):
            yield from self._unit(value, owner, name)

    def _walk_classes(self):
        while self._classes:
            obj = self._classes.pop()
            try:
                module = obj.__module__
                name = obj.__qualname__
            except Exception:
                module, name = None, "?"
            owner = module_owner(module, self.packages)
            yield from self._unit(obj, owner, f"{CODE} {name}")

    def _walk_loop(self, loop):
        for name, value in getattr(loop, "__dict__", {}).copy().items():
            if self._own(value):
                yield from self._unit(value, (LIBRARY, "asyncio"), f"loop {name}")

    def _walk_rest(self):
        """Objects only C code or reference cycles hold. Those frozen by
        gc.freeze aren't listed by Python, they stay in "not found"."""
        for obj in gc.get_objects():
            kind = type(obj)
            if kind in FUNCTIONS or issubclass(kind, type):
                self._queue(obj)
            elif not issubclass(kind, types.ModuleType) and self.seen.add(obj):
                module = kind.__dict__.get("__module__")
                owner = module_owner(module, self.packages)
                yield from self._unit(obj, owner, f"unreferenced {kind.__name__}")

    def run(self, loop):
        """generator over the whole walk, may stop at every yield"""
        self._tasks = list(asyncio.all_tasks(loop))
        yield from self._boundaries(loop)
        yield from self._walk_devices()
        yield from self._walk_tasks()
        yield from self._walk_modules()
        yield from self._walk_loop(loop)
        yield from self._walk_classes()
        yield from self._walk_rest()
        yield from self._walk_classes()


# --- the process as a whole ------------------------------------------------


def smaps(pid="self"):
    """{"Rss": bytes, "Pss": ..., "Anonymous": ...} or {}"""
    result = {}
    try:
        with open(f"/proc/{pid}/smaps_rollup", encoding="ascii") as file:
            for line in file:
                parts = line.split()
                if len(parts) == 3 and parts[2] == "kB":
                    result[parts[0].rstrip(":")] = int(parts[1]) * 1024
    except (OSError, ValueError):
        return {}
    return result


class _Mallinfo(ctypes.Structure):
    _fields_ = [
        (name, ctypes.c_size_t)
        for name in (
            "arena",
            "ordblks",
            "smblks",
            "hblks",
            "hblkhd",
            "usmblks",
            "fsmblks",
            "uordblks",
            "fordblks",
            "keepcost",
        )
    ]


def malloc_used():
    """bytes in use by malloc, None if the C library doesn't tell"""
    try:
        mallinfo2 = ctypes.CDLL("libc.so.6").mallinfo2
    except (OSError, AttributeError):
        return None
    mallinfo2.restype = _Mallinfo
    info = mallinfo2()
    return info.uordblks + info.hblkhd


async def measure(devices):
    """{"time", "sizes": {(owner, name): bytes}, "objects", "biggest",
    "process", "python", "native", "program", "rest", "seconds"}

    python: objects found, native: used by C libraries, program: code of the
    program files, rest: gaps between objects and what nobody could tell"""
    start = time.monotonic()
    await asyncio.to_thread(memory.trim)
    process = await asyncio.to_thread(smaps)
    used = await asyncio.to_thread(malloc_used)
    walk = Walk(devices)
    # the walk stops there: if it ever followed objects which are created
    # meanwhile, it would fill the memory
    limit = LIMIT * (process.get("Rss", 0) + process.get("Swap", 0)) or float("inf")
    steps = walk.run(asyncio.get_running_loop())
    finished = False
    while not finished and walk.found <= limit:
        end = time.perf_counter() + SLICE
        while time.perf_counter() < end:
            if next(steps, walk) is walk:
                finished = True
                break
        await asyncio.sleep(PAUSE)
    python = sum(walk.sizes.values())
    native = max(0, used - walk.big_objects) if used is not None else 0
    anonymous = process.get("Anonymous", 0)
    return {
        "time": time.time(),
        "complete": finished,
        "seconds": time.monotonic() - start,
        "sizes": walk.sizes,
        "objects": walk.objects,
        "biggest": sorted(walk.biggest, reverse=True),
        "process": process.get("Rss", 0),
        "python": python,
        "native": native,
        "program": max(0, process.get("Rss", 0) - anonymous),
        "rest": max(0, anonymous - python - native),
    }
