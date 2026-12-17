"""Port of backend/apps/core/csv_export.py's spreadsheet_cell/csv_download —
CSV-injection protection (a cell starting with =/+/-/@ could execute a formula
when the file is opened in Excel/Sheets) plus the streaming CSV response shape."""
import csv
import io

from fastapi.responses import StreamingResponse


def spreadsheet_cell(value):
    if isinstance(value, str) and (
        value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
        or value.startswith(("\t", "\r", "\n"))
    ):
        return f"'{value}"
    return value


def csv_download(filename: str, headers: list[str], rows) -> StreamingResponse:
    def content():
        yield "﻿"
        for row in [headers, *rows]:
            buffer = io.StringIO()
            csv.writer(buffer).writerow([spreadsheet_cell(value) for value in row])
            yield buffer.getvalue()

    return StreamingResponse(
        content(), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "private, no-store"},
    )
