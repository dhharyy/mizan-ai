"""Logging setup (replaces the original Rich-based utils/logging_utils.py).

A filter masks anything that looks like a Google API key so secrets never reach the logs
(important because the terminal is visible in the demo recording).
"""

from __future__ import annotations

import logging
import re

_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")


class _RedactSecrets(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _KEY_PATTERN.sub("[REDACTED]", record.msg)
        return True


def setup_logging(name: str = "mizan") -> logging.Logger:
    root = logging.getLogger()
    if not getattr(root, "_mizan_configured", False):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s | %(message)s", "%H:%M:%S"))
        handler.addFilter(_RedactSecrets())
        root.addHandler(handler)
        root.setLevel(logging.INFO)
        # The Google client libraries are very chatty at INFO.
        for noisy in ("googleapiclient.discovery_cache", "google_genai", "httpx"):
            logging.getLogger(noisy).setLevel(logging.WARNING)
        root._mizan_configured = True  # type: ignore[attr-defined]
    return logging.getLogger(name)
