"""Tiny table store on top of an .xlsx workbook.

Each sheet is a table: row 1 holds the column names, every following row is a record.
All access goes through `transaction()`, which holds a per-file lock, loads the workbook,
and saves it atomically (temp file + os.replace) only if something changed.
"""

import os
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

from app.errors import StoreUnavailableError

Row = dict[str, Any]

_locks: dict[str, threading.RLock] = {}
_locks_guard = threading.Lock()


def _lock_for(path: Path) -> threading.RLock:
    key = str(path.resolve()).lower()
    with _locks_guard:
        return _locks.setdefault(key, threading.RLock())


def _normalize(value: Any) -> Any:
    # Cells edited by hand in Excel may come back as datetimes; the API speaks ISO strings.
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str) and value == "":
        return None
    return value


def _add_sheet(wb: Workbook, name: str, headers: list[str]) -> Worksheet:
    ws = wb.create_sheet(name)
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.freeze_panes = "A2"
    for i, h in enumerate(headers):
        ws.column_dimensions[ws.cell(row=1, column=i + 1).column_letter].width = max(12, len(h) + 4)
    return ws


class Table:
    """Operations on one sheet inside an open transaction."""

    def __init__(self, ws: Worksheet, tx: "Transaction"):
        self._ws = ws
        self._tx = tx

    @property
    def headers(self) -> list[str]:
        return [c.value for c in self._ws[1] if c.value is not None]

    def _iter(self) -> Iterator[tuple[int, tuple, Row]]:
        headers = self.headers
        for idx, cells in enumerate(self._ws.iter_rows(min_row=2), start=2):
            values = {h: _normalize(c.value) for h, c in zip(headers, cells, strict=False)}  # a row may have fewer cells
            if all(v is None for v in values.values()):
                continue
            yield idx, cells, values

    @staticmethod
    def _matches(row: Row, match: Row) -> bool:
        return all(row.get(k) == v for k, v in match.items())

    def all(self) -> list[Row]:
        return [values for _, _, values in self._iter()]

    def find(self, **match: Any) -> list[Row]:
        return [r for r in self.all() if self._matches(r, match)]

    def first(self, **match: Any) -> Row | None:
        return next(iter(self.find(**match)), None)

    def append(self, row: Row) -> None:
        self._ws.append([row.get(h) for h in self.headers])
        self._tx.dirty = True

    def update(self, match: Row, changes: Row) -> int:
        headers = self.headers
        count = 0
        for _, cells, values in self._iter():
            if not self._matches(values, match):
                continue
            for key, value in changes.items():
                if key in headers:
                    cells[headers.index(key)].value = value
            count += 1
        if count:
            self._tx.dirty = True
        return count

    def delete(self, match: Row) -> int:
        doomed = [idx for idx, _, values in self._iter() if self._matches(values, match)]
        for idx in reversed(doomed):
            self._ws.delete_rows(idx)
        if doomed:
            self._tx.dirty = True
        return len(doomed)


class Transaction:
    def __init__(self, wb: Workbook):
        self._wb = wb
        self.dirty = False

    def table(self, name: str) -> Table:
        return Table(self._wb[name], self)


class XlsxStore:
    def __init__(self, path: Path, schema: dict[str, list[str]]):
        self.path = Path(path)
        self.schema = schema
        self._lock = _lock_for(self.path)

    def exists(self) -> bool:
        return self.path.exists()

    def create(self, seed: dict[str, list[Row]] | None = None) -> None:
        """(Re)create the workbook with every sheet's header row, plus optional seed rows."""
        with self._lock:
            wb = Workbook()
            wb.remove(wb.active)
            for name, headers in self.schema.items():
                ws = _add_sheet(wb, name, headers)
                for row in (seed or {}).get(name, []):
                    ws.append([row.get(h) for h in headers])
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._save(wb)

    @contextmanager
    def transaction(self) -> Iterator[Transaction]:
        with self._lock:
            if not self.exists():
                self.create()
            wb = self._load()
            tx = Transaction(wb)
            for name, headers in self.schema.items():  # tolerate a workbook missing a sheet
                if name not in wb.sheetnames:
                    _add_sheet(wb, name, headers)
                    tx.dirty = True
                    continue
                ws = wb[name]
                present = [c.value for c in ws[1] if c.value is not None]
                for h in headers:  # tolerate a workbook from an older schema: add new columns at the end
                    if h not in present:
                        cell = ws.cell(row=1, column=len(present) + 1, value=h)
                        cell.font = Font(bold=True)
                        present.append(h)
                        tx.dirty = True
            yield tx
            if tx.dirty:
                self._save(wb)

    def _load(self) -> Workbook:
        try:
            return load_workbook(self.path)
        except PermissionError as e:
            raise StoreUnavailableError(f"{self.path.name} cannot be read. Is it open in Excel? Close it and retry.") from e

    def _save(self, wb: Workbook) -> None:
        tmp = self.path.with_name(f".{self.path.stem}.{uuid.uuid4().hex[:8]}.tmp.xlsx")
        try:
            wb.save(tmp)
            os.replace(tmp, self.path)
        except PermissionError as e:
            tmp.unlink(missing_ok=True)
            raise StoreUnavailableError(f"{self.path.name} is locked. Is it open in Excel? Close it and retry.") from e
