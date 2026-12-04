"""structlog JSON một dòng, loại trường nhạy cảm trước khi ghi (SR-03, BL-11)."""
import logging
import os
import sys

import structlog

SENSITIVE_KEYS = {"fullName", "email", "phone", "content", "password", "token", "subject", "body"}


def drop_sensitive(_logger, _method, event_dict):
    for key in list(event_dict):
        if key in SENSITIVE_KEYS:
            event_dict[key] = "[REDACTED]"
    return event_dict


def configure() -> None:
    logging.basicConfig(stream=sys.stdout, level=os.environ.get("LOG_LEVEL", "INFO"), format="%(message)s")
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            drop_sensitive,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )


def get_logger(name: str):
    return structlog.get_logger(name)
