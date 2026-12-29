"""Freeze a frame across a UI refresh without losing geometric references."""
from __future__ import annotations

import inspect


def freeze_frame(screen, *, geometry_references, **frame):
    parameters = inspect.signature(screen.freeze).parameters.values()
    if any(p.name == 'geometry_references' or p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters):
        return screen.freeze(geometry_references=geometry_references, **frame)
    # A running pre-upgrade session can outlive the refreshed panel. Keep the
    # frame on that very same instance, including all numbered mark references.
    result = screen.freeze(**frame)
    screen.shown['geometry_references'] = list(geometry_references or [])
    screen._write()
    return dict(screen.shown) if isinstance(result, dict) else result
