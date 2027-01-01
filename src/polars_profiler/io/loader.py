"""Load CSV, XLSX and Parquet files without modifying their contents.

Everything that affects parsing is an explicit reader option. Unknown options,
ambiguous sheet choices and unreadable files raise instead of falling back.
"""
from __future__ import annotations

import inspect
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import polars as pl

from .._common import Frame, json_safe

try:
    import fastexcel

    _READ_ERRORS = (pl.exceptions.PolarsError, fastexcel.FastExcelError)
except ImportError:  # optional: only the "excel" extra installs it
    fastexcel = None
    _READ_ERRORS = (pl.exceptions.PolarsError,)

_EXTENSIONS = {".csv": "csv", ".xlsx": "xlsx", ".parquet": "parquet"}
SUPPORTED_FORMATS = tuple(_EXTENSIONS.values())

# Where the loader deliberately differs from Polars; load_dataset explains why.
_DEFAULTS = {
    "csv": {"glob": False},
    "parquet": {"glob": False},
    "xlsx": {"infer_schema_length": None, "drop_empty_rows": False, "drop_empty_cols": False},
}

_REDACTED = "<redacted>"
# Ignoring case covers camelCase; "[\W_]?" covers the separators of the other styles.
_SECRET_WORD = (
    r"(?:secret|token|passw|passphrase|pwd|key|auth|credential|signature|cookie|bearer|decrypt"
    r"|conn(?:ection)?[\W_]?str|shared[\W_]?access|(?<![a-z])sas|sas[\W_]?ur[il]"
    r"|(?<![a-z])sig(?![a-z]))"
)
_SECRET_NAME = re.compile(_SECRET_WORD, re.IGNORECASE)
# The rest of a text after "AccountKey=", "Authorization: " or "Bearer ".
_TEXT_SECRET = re.compile(
    rf"({_SECRET_WORD}[\w.-]*[\\\"']*\s*[=:]\s*|\bbearer\s+).+", re.IGNORECASE | re.DOTALL
)
# User info, query string and fragment: where a URL can hold a password or a token.
_URL_SECRET = re.compile(r"(?<=://)[^/?#\s]+(?=@)|(?<=[?#]).+", re.DOTALL)
# These reader options hold column names, and a column called "customer_key" is not a
# secret. The same names inside another option, such as storage_options, are not exempt.
_COLUMN_OPTIONS = {
    "columns", "new_columns", "schema", "schema_overrides", "dtypes", "hive_schema", "null_values"
}


class LoaderError(ValueError):
    """Base class for errors raised by the loader."""


class UnsupportedFormatError(LoaderError):
    """The file format is not one of the supported formats."""


class ReaderOptionError(LoaderError):
    """A reader option is unknown, invalid, or incompatible with the request."""


class DatasetReadError(LoaderError):
    """The file exists but could not be parsed with the given options."""


def load_dataset(
    path: str | Path,
    *,
    lazy: bool = False,
    file_format: str | None = None,
    **reader_options: Any,
) -> Frame:
    """Load one tabular file as a DataFrame, or as a LazyFrame when ``lazy=True``.

    ``file_format`` ("csv", "xlsx" or "parquet") overrides the file extension.
    It is needed for files such as ``adult.data``.

    ``reader_options`` go to the matching Polars reader: ``read_csv``/``scan_csv``,
    ``read_parquet``/``scan_parquet`` or ``read_excel``. Three defaults differ from
    Polars, and each can be overridden:

    - Excel types are inferred from every row (``infer_schema_length=None``).
      With partial inference, Polars turns later values that do not fit into nulls.
    - Excel empty rows and columns are kept (``drop_empty_rows/cols=False``).
    - Paths are literal, so ``[`` and ``*`` are not glob patterns (``glob=False``).

    A workbook with several sheets needs ``sheet_name``, ``sheet_id`` (1-based) or
    ``table_name``. Lazy Excel loading is not supported by Polars and raises.

    A lazy load reads only the header or metadata, so malformed rows further down
    raise a Polars error when the frame is collected.

    Raises FileNotFoundError, UnsupportedFormatError, ReaderOptionError or
    DatasetReadError.
    """
    path = _existing_file(path)
    fmt = _resolve_format(path, file_format)

    reader = _find_reader(fmt, lazy)
    options = _merge_options(reader, _DEFAULTS[fmt], reader_options)
    if fmt == "xlsx" and options.get("table_name") is None:
        options["sheet_name"] = _select_sheet(path, _sheet_names(path), options)
        options.pop("sheet_id", None)

    try:
        frame = reader(path, **options)
        if lazy:
            frame.collect_schema()  # surfaces header/metadata problems now
    except _READ_ERRORS as error:
        raise DatasetReadError(f"Could not read {path} as {fmt}: {error}") from error
    except KeyError as error:
        raise ReaderOptionError(
            f"An option for {reader.__name__} refers to a column that is not in "
            f"{path.name}: {error}"
        ) from error
    except (TypeError, ValueError) as error:
        raise ReaderOptionError(f"Invalid option for {reader.__name__}: {error}") from error
    return frame


def describe_source(
    path: str | Path,
    *,
    file_format: str | None = None,
    **reader_options: Any,
) -> dict[str, Any]:
    """Return JSON-safe metadata about a file and how it is to be read.

    ``load_dataset`` returns a bare frame, which has no place for the sheet name.
    Call this with the same options to record it. For a workbook with several
    sheets and no choice made, ``sheet_name`` is None and ``sheet_names`` lists
    the available sheets. ``reader_options`` repeats what the caller passed, with
    credentials replaced by ``"<redacted>"``; it is not checked against the reader.
    """
    path = _existing_file(path)
    fmt = _resolve_format(path, file_format)
    sheet_name, sheet_names = None, None
    if fmt == "xlsx":
        sheet_names = _sheet_names(path)
        chosen = any(reader_options.get(key) is not None for key in ("sheet_name", "sheet_id"))
        if reader_options.get("table_name") is None and (chosen or len(sheet_names) == 1):
            sheet_name = _select_sheet(path, sheet_names, reader_options)
    return {
        "path": str(path),
        "file_name": path.name,
        "file_format": fmt,
        "file_size_bytes": path.stat().st_size,
        "sheet_name": sheet_name,
        "sheet_names": sheet_names,
        "reader_options": {
            name: json_safe(value) if name in _COLUMN_OPTIONS else _without_secrets(value, name)
            for name, value in reader_options.items()
        },
    }


def _without_secrets(value: Any, name: str = "") -> Any:
    """Return a JSON-safe copy of the option value called ``name``, without credentials."""
    if _SECRET_NAME.search(name):
        return _REDACTED
    if isinstance(value, Mapping):
        return {str(key): _without_secrets(item, str(key)) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        if len(value) == 2 and isinstance(value[0], (str, bytes)):  # such as an HTTP header
            return [_without_secrets(value[0]), _without_secrets(value[1], str(value[0]))]
        return [_without_secrets(item) for item in value]
    value = json_safe(value)
    if not isinstance(value, str):
        return value
    if "://" in value:
        value = _URL_SECRET.sub(_REDACTED, value)
    return _TEXT_SECRET.sub(rf"\1{_REDACTED}", value)


def _existing_file(path: str | Path) -> Path:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")
    if not path.is_file():
        raise LoaderError(f"Expected a file but got a directory: {path}")
    return path


def _resolve_format(path: Path, file_format: str | None) -> str:
    if file_format is not None:
        if file_format not in SUPPORTED_FORMATS:
            raise UnsupportedFormatError(
                f"Unsupported file_format {file_format!r}. "
                f"Supported: {', '.join(SUPPORTED_FORMATS)}"
            )
        return file_format
    try:
        return _EXTENSIONS[path.suffix.lower()]
    except KeyError:
        raise UnsupportedFormatError(
            f"Unsupported extension {path.suffix!r} for {path.name}. "
            f"Supported: {', '.join(_EXTENSIONS)}. If the content is one of these "
            'formats, say so explicitly, for example file_format="csv".'
        ) from None


def _find_reader(fmt: str, lazy: bool) -> Callable[..., Frame]:
    if fmt == "csv":
        return pl.scan_csv if lazy else pl.read_csv
    if fmt == "parquet":
        return pl.scan_parquet if lazy else pl.read_parquet
    if lazy:
        raise ReaderOptionError(
            "Excel files cannot be loaded lazily: Polars has no lazy Excel reader. "
            "Use lazy=False, or convert the sheet to Parquet first."
        )
    return pl.read_excel


def _merge_options(
    reader: Callable[..., Frame], defaults: dict[str, Any], reader_options: dict[str, Any]
) -> dict[str, Any]:
    """Add the defaults to the caller's options, and reject options the reader lacks."""
    accepted = [
        name
        for name in inspect.signature(reader).parameters
        if name != "source" and not name.startswith("_")
    ]
    unknown = sorted(set(reader_options) - set(accepted))
    if unknown:
        raise ReaderOptionError(
            f"Unknown option(s) for {reader.__name__}: {', '.join(unknown)}. "
            f"Accepted: {', '.join(accepted)}"
        )
    # Older Polars versions lack some of the defaults.
    return {k: v for k, v in defaults.items() if k in accepted} | reader_options


def _sheet_names(path: Path) -> list[str]:
    if fastexcel is None:
        raise ImportError(
            "Excel files need fastexcel. Install it with: "
            'pip install "polars-data-quality-profiler[excel]"'
        )
    try:
        return list(fastexcel.read_excel(path).sheet_names)
    except fastexcel.FastExcelError as error:
        raise DatasetReadError(f"Could not open {path} as xlsx: {error}") from error


def _select_sheet(path: Path, names: list[str], options: dict[str, Any]) -> str:
    listing = ", ".join(repr(name) for name in names)
    name, number = options.get("sheet_name"), options.get("sheet_id")
    if name is not None and number is not None:
        raise ReaderOptionError("Pass either sheet_name or sheet_id, not both.")
    if name is not None:
        if not isinstance(name, str) or name not in names:
            raise ReaderOptionError(f"Sheet {name!r} not found. Available sheets: {listing}")
        return name
    if number is not None:
        if type(number) is not int or not 1 <= number <= len(names):
            raise ReaderOptionError(
                f"sheet_id must be one sheet number from 1 to {len(names)}, got {number!r}. "
                f"Available sheets: {listing}"
            )
        return names[number - 1]
    if len(names) != 1:
        raise ReaderOptionError(
            f"{path.name} has {len(names)} sheets; choose one with sheet_name or sheet_id. "
            f"Available sheets: {listing}"
        )
    return names[0]
