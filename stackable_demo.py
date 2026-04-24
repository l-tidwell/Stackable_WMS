"""Backward-compatible imports for older code paths.

Prefer importing from wms_app.services.warehouse.
"""

from wms_app.services.warehouse import *  # noqa: F401,F403
