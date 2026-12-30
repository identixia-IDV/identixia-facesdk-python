"""Identixia FaceSDK Python binding. Loads the native library and calls the platform ABI."""
from __future__ import annotations

import ctypes
import json
from pathlib import Path


class _Bytes(ctypes.Structure):
    _fields_ = [("ptr", ctypes.POINTER(ctypes.c_uint8)), ("len", ctypes.c_size_t)]


class _Part(ctypes.Structure):
    _fields_ = [("name", _Bytes), ("data", _Bytes)]


class _Request(ctypes.Structure):
    _fields_ = [
        ("struct_size", ctypes.c_uint32),
        ("json", _Bytes),
        ("parts", ctypes.POINTER(_Part)),
        ("part_count", ctypes.c_size_t),
    ]


def library_for(root: str | Path) -> Path:
    root = Path(root)
    import platform
    system = platform.system()
    machine = platform.machine().lower()
    if system == "Darwin":
        folder, name = ("macos-arm64" if machine in {"arm64", "aarch64"} else "macos-x86_64"), "libidentixia_face.dylib"
    elif system == "Linux":
        folder, name = ("linux-aarch64" if machine in {"arm64", "aarch64"} else "linux-x86_64"), "libidentixia_face.so"
    elif system == "Windows":
        folder, name = ("windows-arm64" if machine in {"arm64", "aarch64"} else "windows-x64"), "identixia_face.dll"
    else:
        raise RuntimeError("unsupported host")
    return root / "lib" / folder / name


def _prepare(library: Path) -> None:
    """Load dependency libraries from sdk/deps before the Identixia library."""
    import os
    import sys
    folder = library.parent.name
    sdk = library.parent.parent.parent
    deps = sdk / "deps" / folder
    search = [library.parent]
    if deps.is_dir():
        search.insert(0, deps)
    if sys.platform == "win32" and hasattr(os, "add_dll_directory"):
        for item in search:
            os.add_dll_directory(str(item))
    if not deps.is_dir():
        return
    mode = getattr(ctypes, "RTLD_GLOBAL", 0)
    for item in sorted(deps.iterdir()):
        name = item.name
        if item.is_file() and (name.endswith((".dll", ".dylib", ".so")) or ".so." in name):
            ctypes.CDLL(str(item), mode=mode)


class FaceSDK:
    def __init__(self, library: str | Path):
        library = Path(library)
        _prepare(library)
        self.lib = ctypes.CDLL(str(library))
        self.lib.ix_face_abi_version.restype = ctypes.c_uint32
        self.lib.ix_face_create.argtypes = [ctypes.POINTER(_Request), ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p)]
        self.lib.ix_face_create.restype = ctypes.c_int32
        self.lib.ix_face_execute.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Request), ctypes.POINTER(ctypes.c_void_p)]
        self.lib.ix_face_execute.restype = ctypes.c_int32
        self.lib.ix_face_session_push.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Request), ctypes.POINTER(ctypes.c_void_p)]
        self.lib.ix_face_session_push.restype = ctypes.c_int32
        self.lib.ix_face_session_poll.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Request), ctypes.POINTER(ctypes.c_void_p)]
        self.lib.ix_face_session_poll.restype = ctypes.c_int32
        self.lib.ix_face_result_json.argtypes = [ctypes.c_void_p]
        self.lib.ix_face_result_json.restype = _Bytes
        self.lib.ix_face_result_release.argtypes = [ctypes.c_void_p]
        self.lib.ix_face_destroy.argtypes = [ctypes.c_void_p]
        self.lib.ix_face_activate.argtypes = [ctypes.c_char_p]
        self.lib.ix_face_activate.restype = ctypes.c_int
        if self.lib.ix_face_abi_version() >> 16 != 1:
            raise RuntimeError("ABI major is not 1")

    def activate(self, license_text: str) -> None:
        if self.lib.ix_face_activate(license_text.encode()) != 0:
            raise RuntimeError("license was not accepted")

    def _request(self, payload: dict, parts: dict[str, bytes] | None):
        raw = json.dumps(payload, separators=(",", ":")).encode()
        holders = [raw]
        req = _Request()
        req.struct_size = ctypes.sizeof(_Request)
        req.json = _Bytes(ctypes.cast(ctypes.create_string_buffer(raw), ctypes.POINTER(ctypes.c_uint8)), len(raw))
        array = None
        if parts:
            array = (_Part * len(parts))()
            for i, (name, data) in enumerate(parts.items()):
                name_b, data_b = name.encode(), data
                holders.extend([name_b, data_b])
                array[i].name = _Bytes(ctypes.cast(ctypes.create_string_buffer(name_b), ctypes.POINTER(ctypes.c_uint8)), len(name_b))
                array[i].data = _Bytes(ctypes.cast(ctypes.create_string_buffer(data_b), ctypes.POINTER(ctypes.c_uint8)), len(data_b))
            req.parts = array
            req.part_count = len(parts)
        return req, holders, array

    def _read(self, result) -> dict:
        blob = self.lib.ix_face_result_json(result)
        text = ctypes.string_at(blob.ptr, blob.len).decode()
        self.lib.ix_face_result_release(result)
        return json.loads(text)

    def open(self, config: dict):
        req, holders, array = self._request(config, None)
        ctx = ctypes.c_void_p()
        out = ctypes.c_void_p()
        status = self.lib.ix_face_create(ctypes.byref(req), ctypes.byref(ctx), ctypes.byref(out))
        reply = self._read(out) if out else {}
        if status != 0 or not ctx:
            error = reply.get("error") or {}
            detail = error.get("message") or error.get("code") if isinstance(error, dict) else str(error)
            raise RuntimeError(f"open failed (status {status})" + (f": {detail}" if detail else ""))
        return ctx

    def execute(self, ctx, request: dict, parts: dict[str, bytes] | None = None) -> dict:
        req, holders, array = self._request(request, parts)
        out = ctypes.c_void_p()
        self.lib.ix_face_execute(ctx, ctypes.byref(req), ctypes.byref(out))
        return self._read(out)

    def close(self, ctx) -> None:
        self.lib.ix_face_destroy(ctx)
