#!/usr/bin/env python3
from __future__ import annotations

from wms_app.web.core import app

# Import feature modules so route decorators are registered on `app`.
from . import auth  # noqa: F401
from . import dashboard  # noqa: F401
from . import inventory  # noqa: F401
from . import movements  # noqa: F401
from . import purchase_orders  # noqa: F401
from . import shipments  # noqa: F401
from . import debug  # noqa: F401


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
