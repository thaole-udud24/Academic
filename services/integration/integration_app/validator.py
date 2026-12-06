"""Kiểm tra hợp đồng dữ liệu bằng JSON Schema draft 2020-12 theo type và version (PR-03, IR-02, DQ-01, DQ-02)."""
import os
import pathlib
from functools import lru_cache

from jsonschema import Draft202012Validator

SCHEMA_DIR = pathlib.Path(
    os.environ["SCHEMA_DIR"] if "SCHEMA_DIR" in os.environ else pathlib.Path(__file__).resolve().parents[3] / "schemas")


class SchemaError(Exception):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code, self.detail = code, detail


@lru_cache(maxsize=None)
def _validator(name: str) -> Draft202012Validator | None:
    path = SCHEMA_DIR / f"{name}.json"
    if not path.exists():
        return None
    import json
    return Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))


def validate_event(envelope) -> None:
    """Ném SchemaError(SCHEMA_INVALID | UNSUPPORTED_VERSION) nếu sai hợp đồng. Không đưa giá trị dữ liệu vào lỗi (SR-03)."""
    if not isinstance(envelope, dict):
        raise SchemaError("SCHEMA_INVALID", "envelope không phải object")
    generic = _validator("envelope-1.0")
    problems = sorted(generic.iter_errors(envelope), key=lambda e: list(e.path))
    if problems:
        raise SchemaError("SCHEMA_INVALID", _describe(problems[0]))
    schema = _validator(f"{envelope['type']}-{envelope['version']}")
    if schema is None:
        raise SchemaError("UNSUPPORTED_VERSION", f"{envelope['type']} {envelope['version']}")
    problems = sorted(schema.iter_errors(envelope), key=lambda e: list(e.path))
    if problems:
        raise SchemaError("SCHEMA_INVALID", _describe(problems[0]))


def _describe(error) -> str:
    where = "/".join(str(p) for p in error.absolute_path) or "(root)"
    return f"{where}: {error.validator}"  # chỉ nêu vị trí và loại ràng buộc, không nêu giá trị
