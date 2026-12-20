"""Export filtered records with string cells preserved literally."""

import io

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE


def export(records) -> bytes:
    fields = (
        "id", "desc", "location", "occurred", "origin", "form",
        "kind", "subtype", "metric", "received", "ext",
    )
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("灾情记录")
    sheet.append(fields)
    for record in records:
        cells = []
        for field in fields:
            value = record[field]
            if isinstance(value, str):
                cell = WriteOnlyCell(sheet, value=ILLEGAL_CHARACTERS_RE.sub("\ufffd", value))
                cell.data_type = "s"
                cells.append(cell)
            else:
                cells.append(value)
        sheet.append(cells)
    stream = io.BytesIO()
    workbook.save(stream)
    return stream.getvalue()
