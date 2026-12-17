import csv

from django.http import StreamingHttpResponse


class CsvBuffer:
    def write(self, value):
        return value


def spreadsheet_cell(value):
    if isinstance(value, str) and (
        value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")) or value.startswith(("\t", "\r", "\n"))
    ):
        return f"'{value}"
    return value


def csv_download(filename, headers, rows):
    def content():
        writer = csv.writer(CsvBuffer())
        yield "\ufeff"
        yield writer.writerow(headers)
        for row in rows:
            yield writer.writerow([spreadsheet_cell(value) for value in row])

    response = StreamingHttpResponse(content(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "private, no-store"
    return response
