from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, GetCoreSchemaHandler
from pydantic_core import CoreSchema, core_schema

from rozliczenia.allowed_words import AllowedCell, CellKind, CellVocabulary, allowed_cell, cell_kind, logged
from rozliczenia.client_data import READ_VALUES
from rozliczenia.input_copy import CellValue, CopiedFile, CopiedSheet, Typed, TypedKind


class _Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class _ReadBack:
    @classmethod
    def __get_pydantic_core_schema__(cls, source: object, handler: GetCoreSchemaHandler) -> CoreSchema:
        return core_schema.no_info_after_validator_function(logged, core_schema.str_schema())


LoggedText = Annotated[AllowedCell, _ReadBack]


class LoggedTyped(_Record):
    type: TypedKind
    text: str


LoggedCell = bool | int | float | LoggedText | LoggedTyped


def _cell(value: CellValue, kind: CellKind, vocabulary: CellVocabulary) -> LoggedCell:
    match value:
        case Typed():
            return LoggedTyped(type=value.kind, text=value.text)
        case str():
            return allowed_cell(vocabulary, value, kind)
        case _:
            return value


class LoggedRow(_Record):
    row: int
    cells: Annotated[dict[str, LoggedCell], READ_VALUES]


class LoggedSheet(_Record):
    sheet: str
    header_row: int
    columns: dict[str, str]
    rows: list[LoggedRow]
    empty_rows: list[int]
    shifted_row: int | None = None
    uncertain_rows: list[int] = []
    last_ordered_row: int | None = None
    yellow_row: int | None = None

    @classmethod
    def of(cls, sheet: CopiedSheet, vocabulary: CellVocabulary) -> LoggedSheet:
        paste = sheet.paste
        kinds = {letter: cell_kind(header) for letter, header in sheet.columns.items()}
        return cls(
            sheet=sheet.name,
            header_row=sheet.header_row,
            columns=dict(sheet.columns),
            rows=[
                LoggedRow(
                    row=row.number,
                    cells={
                        letter: _cell(value, kinds.get(letter, CellKind.TEXT), vocabulary)
                        for letter, value in row.cells.items()
                    },
                )
                for row in sheet.rows
            ],
            empty_rows=list(sheet.empty_rows),
            shifted_row=paste.shifted_row,
            uncertain_rows=list(paste.uncertain_rows),
            last_ordered_row=paste.last_ordered_row,
            yellow_row=paste.yellow_row,
        )


class LoggedFingerprint(_Record):
    size: int
    modified_at: datetime | None
    sha256: str


class LoggedInputFile(_Record):
    name: str
    fingerprint: LoggedFingerprint
    sheets: list[LoggedSheet]
    folders: list[str] = []

    @classmethod
    def of(cls, copied: CopiedFile, vocabulary: CellVocabulary) -> LoggedInputFile:
        fingerprint = copied.fingerprint
        return cls(
            name=copied.name,
            fingerprint=LoggedFingerprint(
                size=fingerprint.size, modified_at=fingerprint.modified_at, sha256=fingerprint.sha256
            ),
            sheets=[LoggedSheet.of(sheet, vocabulary) for sheet in copied.sheets],
            folders=list(copied.folders),
        )
