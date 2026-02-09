from __future__ import annotations

import os

import django


if not os.environ.get("DJANGO_SETTINGS_MODULE"):
    os.environ["DJANGO_SETTINGS_MODULE"] = "crm_backend.settings"

django.setup()

from .graph import run_bot  # noqa: E402

