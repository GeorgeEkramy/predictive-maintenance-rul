"""Files people upload, read into tables, with problems put in words they can act on."""

from collections.abc import Sequence

import numpy as np
import pandas as pd
from fastapi import UploadFile

from ..core.errors import InvalidInputError


def read_table(
    upload: UploadFile,
    required: Sequence[str],
    max_rows: int,
    numbers: Sequence[str] = (),
    times: Sequence[str] = (),
) -> pd.DataFrame:
    """A CSV file with at least the ``required`` columns; ``numbers`` and ``times`` must read as such.

    The body size is already limited, so the file is small enough to parse in memory.
    """
    name = (upload.filename or "file")[:80]
    try:
        frame = pd.read_csv(upload.file, nrows=max_rows + 1, encoding="utf-8-sig", skipinitialspace=True)
    except (ValueError, UnicodeDecodeError, OverflowError) as error:  # pandas' parse errors are ValueErrors
        raise InvalidInputError("{file} could not be read as a CSV file.", file=name) from error
    frame.columns = [str(c).strip() for c in frame.columns]
    if missing := [c for c in required if c not in frame.columns]:
        raise InvalidInputError(
            "{file} is missing these columns: {columns}.", file=name, columns=", ".join(missing)
        )
    if len(frame) > max_rows:
        raise InvalidInputError("{file} has too many rows. The most is {limit}.", file=name, limit=max_rows)
    if frame.empty:
        raise InvalidInputError("{file} has no rows.", file=name)
    for column in numbers:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
        if frame[column].isna().all():
            raise InvalidInputError(
                "The column {column} of {file} holds no numbers.", column=column, file=name
            )
    for column in times:
        frame[column] = pd.to_datetime(frame[column], errors="coerce", format="mixed")
        if frame[column].isna().any():
            raise InvalidInputError(
                "The column {column} of {file} has a date and time that cannot be read.",
                column=column,
                file=name,
            )
    return frame


def read_signal(upload: UploadFile, max_samples: int) -> np.ndarray:
    """A recording as text: one value per line, or columns separated by commas, semicolons or spaces.

    With several columns, a first column that only rises is taken to be the time and the second is used.
    """
    name = (upload.filename or "file")[:80]
    try:
        first = upload.file.readline(10_000).decode("utf-8-sig")
        upload.file.seek(0)
        separator = next((c for c in ",;" if c in first), r"\s+")
        frame = pd.read_csv(
            upload.file, header=None, sep=separator, nrows=max_samples + 2, encoding="utf-8-sig"
        )
    except (ValueError, UnicodeDecodeError, OverflowError) as error:
        raise InvalidInputError("{file} could not be read as a list of numbers.", file=name) from error
    values = frame.apply(pd.to_numeric, errors="coerce")
    values = values[values.notna().any(axis=1)]  # drops heading lines
    if len(values) > max_samples:
        raise InvalidInputError(
            "{file} has too many rows. The most is {limit}.", file=name, limit=max_samples
        )
    column = 0
    if values.shape[1] > 1 and values.iloc[:, 0].is_monotonic_increasing and values.iloc[:, 0].is_unique:
        column = 1
    signal = values.iloc[:, column].to_numpy("float64") if len(values) else np.empty(0)
    signal = signal[np.isfinite(signal)]
    if len(signal) < 0.99 * len(values) or not len(signal):
        raise InvalidInputError("{file} could not be read as a list of numbers.", file=name)
    return signal


def read_columns(upload: UploadFile, columns: Sequence[str], max_rows: int) -> pd.DataFrame:
    """A table of numbers, separated by commas or spaces. With a heading line the columns are found by
    name; without one they must be ``columns`` in that order.
    """
    name = (upload.filename or "file")[:80]
    first = upload.file.readline(10_000).decode("utf-8-sig", errors="replace")
    upload.file.seek(0)
    words = first.replace(",", " ").split()
    try:
        headed = bool(words) and not np.isfinite(float(words[0]))
    except ValueError:
        headed = True
    try:
        frame = pd.read_csv(
            upload.file,
            sep="," if "," in first else r"\s+",
            header=0 if headed else None,
            nrows=max_rows + 1,
            encoding="utf-8-sig",
            skipinitialspace=True,
        )
    except (ValueError, UnicodeDecodeError, OverflowError) as error:
        raise InvalidInputError("{file} could not be read as a CSV file.", file=name) from error
    if headed:
        frame.columns = [str(c).strip().lower() for c in frame.columns]
        if missing := [c for c in columns if c not in frame.columns]:
            raise InvalidInputError(
                "{file} is missing these columns: {columns}.", file=name, columns=", ".join(missing)
            )
    elif frame.shape[1] == len(columns):
        frame.columns = list(columns)
    else:
        raise InvalidInputError(
            "{file} needs {count} columns in this order: {columns}.",
            file=name,
            count=len(columns),
            columns=", ".join(columns),
        )
    if len(frame) > max_rows:
        raise InvalidInputError("{file} has too many rows. The most is {limit}.", file=name, limit=max_rows)
    if frame.empty:
        raise InvalidInputError("{file} has no rows.", file=name)
    frame = frame[list(columns)].apply(pd.to_numeric, errors="coerce")
    if not np.isfinite(frame.to_numpy(float)).all():
        raise InvalidInputError("{file} has an empty value or one that is not a number.", file=name)
    return frame
