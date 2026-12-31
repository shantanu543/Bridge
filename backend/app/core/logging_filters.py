"""Redact OAuth callback query strings from Uvicorn access logs."""

import logging


class OAuthCallbackFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) >= 3:
            arguments = list(record.args)
            path = arguments[2]
            if isinstance(path, str) and "/auth/github/callback" in path:
                arguments[2] = path.split("?", 1)[0]
                record.args = tuple(arguments)
        return True
