"""Write and read the annotation workbooks (xlsx) of the manual checks."""

from collections.abc import Mapping, Sequence
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

HEADER = PatternFill("solid", fgColor="D9E1F2")
TO_FILL = PatternFill("solid", fgColor="FFF2CC")
MAX_HEIGHT = 400
"""Excel refuses rows above 409 points."""


def add_tab(
    book: Workbook,
    title: str,
    rows: Sequence[Mapping[str, str]],
    widths: Mapping[str, int],
    to_fill: Mapping[str, Sequence[str]],
    freeze: str = "A2",
    prompt: str = "",
) -> None:
    """Add one sheet: ``widths`` gives the columns, ``to_fill`` the yellow ones.

    A ``to_fill`` column with choices gets a dropdown, and ``prompt`` shows beside its
    selected cell. Columns named ``url`` are links.
    Rows above and columns left of the ``freeze`` cell stay visible.
    """
    sheet = book.create_sheet(title)
    for column, (name, width) in enumerate(widths.items(), start=1):
        letter = get_column_letter(column)
        sheet.column_dimensions[letter].width = width
        head = sheet.cell(1, column, name)
        head.font, head.fill = Font(bold=True), TO_FILL if name in to_fill else HEADER
        if to_fill.get(name) and rows:
            choices = DataValidation(
                "list", formula1=f'"{",".join(to_fill[name])}"', showErrorMessage=True
            )
            if prompt:
                choices.prompt, choices.showInputMessage = prompt, True
            sheet.add_data_validation(choices)
            choices.add(f"{letter}2:{letter}{len(rows) + 1}")
        for line, row in enumerate(rows, start=2):
            cell = sheet.cell(line, column)
            cell.value = ILLEGAL_CHARACTERS_RE.sub("", row.get(name, "")) or None
            if cell.value:
                cell.data_type = "s"  # a post that starts with "=" is no formula
            if name in to_fill:
                cell.fill = TO_FILL
                if not to_fill[name]:
                    cell.number_format = "@"  # keeps typed dates and times as written
            if name == "url" and cell.value:
                cell.hyperlink, cell.style = cell.value, "Hyperlink"
            cell.alignment = Alignment(wrap_text=name != "url", vertical="top")
    for line, row in enumerate(rows, start=2):
        lines = max(
            sum(len(part) // width + 1 for part in row.get(name, "").split("\n"))
            for name, width in widths.items()
            if name != "url"
        )
        sheet.row_dimensions[line].height = min(15 * lines + 5, MAX_HEIGHT)
    sheet.freeze_panes = freeze
    sheet.auto_filter.ref = sheet.dimensions


def save_new(book: Workbook, path: Path) -> None:
    """Save the added tabs; refuse to overwrite a workbook that may hold answers."""
    del book["Sheet"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        book.save(handle)


def read_tab(path: Path, title: str) -> list[dict[str, str]]:
    """Return the rows of a tab as text, with empty cells as ""."""
    header, *rows = load_workbook(path)[title].iter_rows(values_only=True)
    return [
        {
            str(k): "" if v is None else str(v).strip()
            for k, v in zip(header, r, strict=True)
        }
        for r in rows
    ]
