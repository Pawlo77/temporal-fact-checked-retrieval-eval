"""Tests for the annotation workbooks."""

from pathlib import Path

import pytest
from openpyxl import Workbook

from scripts.workbook import add_tab, read_tab, save_new


def test_workbook_keeps_text_as_written_and_is_never_overwritten(
    tmp_path: Path,
) -> None:
    rows = [{"id": "007", "text": "=1+1 \x0bsum", "code": ""}]
    path = tmp_path / "sheet.xlsx"
    for attempt in range(2):
        book = Workbook()
        add_tab(book, "tab", rows, {"id": 5, "text": 20, "code": 9}, {"code": ("x",)})
        if attempt:
            with pytest.raises(FileExistsError):
                save_new(book, path)
        else:
            save_new(book, path)
    assert read_tab(path, "tab") == [{"id": "007", "text": "=1+1 sum", "code": ""}]
