"""Files people upload, read into tables, with problems put in words they can act on."""

from collections.abc import Sequence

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
