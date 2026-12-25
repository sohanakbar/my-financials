"""AES-256-GCM from Windows itself (bcrypt.dll), so the app needs no extra packages."""
import ctypes, os
from ctypes import wintypes as w

_b = ctypes.WinDLL("bcrypt")
_P = ctypes.c_void_p


class _Info(ctypes.Structure):
    _fields_ = [("cbSize", w.ULONG), ("dwInfoVersion", w.ULONG),
                ("pbNonce", _P), ("cbNonce", w.ULONG), ("pbAuthData", _P), ("cbAuthData", w.ULONG),
                ("pbTag", _P), ("cbTag", w.ULONG), ("pbMacContext", _P), ("cbMacContext", w.ULONG),
                ("cbAAD", w.ULONG), ("cbData", ctypes.c_ulonglong), ("dwFlags", w.ULONG)]


_b.BCryptOpenAlgorithmProvider.argtypes = [ctypes.POINTER(_P), w.LPCWSTR, w.LPCWSTR, w.ULONG]
_b.BCryptSetProperty.argtypes = [_P, w.LPCWSTR, _P, w.ULONG, w.ULONG]
_b.BCryptGenerateSymmetricKey.argtypes = [_P, ctypes.POINTER(_P), _P, w.ULONG, _P, w.ULONG, w.ULONG]
_b.BCryptDestroyKey.argtypes = [_P]
for _f in (_b.BCryptEncrypt, _b.BCryptDecrypt):
    _f.argtypes = [_P, _P, w.ULONG, _P, _P, w.ULONG, _P, w.ULONG, ctypes.POINTER(w.ULONG), w.ULONG]


class BadKey(Exception):
    """Wrong key, or the data was changed."""


def _ok(status):
    if status:
        raise OSError("Windows encryption error 0x%08x" % (status & 0xFFFFFFFF))


_alg = _P()
_ok(_b.BCryptOpenAlgorithmProvider(ctypes.byref(_alg), "AES", None, 0))
_mode = ctypes.create_unicode_buffer("ChainingModeGCM")
_ok(_b.BCryptSetProperty(_alg, "ChainingMode", _mode, ctypes.sizeof(_mode), 0))


def _run(fn, key, nonce, data, aad, tag):
    h = _P()
    kb = ctypes.create_string_buffer(key, len(key))
    _ok(_b.BCryptGenerateSymmetricKey(_alg, ctypes.byref(h), None, 0, kb, len(key), 0))
    try:
        nb = ctypes.create_string_buffer(nonce, len(nonce))
        ab = ctypes.create_string_buffer(aad, len(aad)) if aad else None
        tb = ctypes.create_string_buffer(tag, 16)
        i = _Info(cbSize=ctypes.sizeof(_Info), dwInfoVersion=1, pbNonce=ctypes.addressof(nb), cbNonce=len(nonce),
                  pbAuthData=ctypes.addressof(ab) if ab else None, cbAuthData=len(aad),
                  pbTag=ctypes.addressof(tb), cbTag=16)
        src = ctypes.create_string_buffer(data, len(data)) if data else None
        out = ctypes.create_string_buffer(max(1, len(data)))
        n = w.ULONG()
        st = fn(h, src, len(data), ctypes.byref(i), None, 0, out, len(data), ctypes.byref(n), 0)
        if (st & 0xFFFFFFFF) == 0xC000A002:
            raise BadKey()
        _ok(st)
        return out.raw[:n.value], tb.raw
    finally:
        _b.BCryptDestroyKey(h)
        ctypes.memset(kb, 0, len(key))


def seal(key, data, aad, nonce=None):
    nonce = nonce or os.urandom(12)
    ct, tag = _run(_b.BCryptEncrypt, key, nonce, data, aad, b"\0" * 16)
    return nonce + tag + ct


def unseal(key, blob, aad):
    if len(blob) < 28:
        raise BadKey()
    return _run(_b.BCryptDecrypt, key, blob[:12], blob[28:], aad, blob[12:28])[0]
