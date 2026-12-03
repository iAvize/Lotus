"""Touch ID for the desktop PIN lock (macOS only).

Uses Apple's LocalAuthentication framework through PyObjC. It is an extra
way to unlock on top of the PIN, never a replacement: the PIN (and its
recovery code) always still works. On Windows, on Macs without Touch ID, or
when PyObjC is missing, available() is False and nothing changes.
"""
from __future__ import annotations

import sys
from typing import Callable

_pending: list = []   # keeps the LAContext alive until its reply arrives


def _framework():
    if sys.platform != "darwin":
        return None
    try:
        import LocalAuthentication  # type: ignore[import-not-found]
        return LocalAuthentication
    except Exception:
        return None


def available() -> bool:
    """True when this Mac has Touch ID set up and Lotus can use it."""
    la = _framework()
    if la is None:
        return False
    try:
        ctx = la.LAContext.alloc().init()
        ok, _err = ctx.canEvaluatePolicy_error_(la.LAPolicyDeviceOwnerAuthenticationWithBiometrics, None)
        return bool(ok)
    except Exception:
        return False


def authenticate(reason: str, done: Callable[[bool], None]) -> None:
    """Show the Touch ID prompt. `done(ok)` is called once, from a
    background thread: hop to the UI thread (a Qt signal) before touching
    widgets. Choosing "Use PIN" or cancelling counts as not ok."""
    la = _framework()
    if la is None:
        done(False)
        return
    try:
        ctx = la.LAContext.alloc().init()
        ctx.setLocalizedFallbackTitle_("Use PIN")
        _pending.append(ctx)

        def reply(success, _error):
            try:
                _pending.remove(ctx)
            except ValueError:
                pass
            done(bool(success))

        ctx.evaluatePolicy_localizedReason_reply_(
            la.LAPolicyDeviceOwnerAuthenticationWithBiometrics, reason, reply)
    except Exception:
        done(False)
