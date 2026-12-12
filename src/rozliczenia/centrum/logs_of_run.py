from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from rozliczenia.centrum.catalog import declaration_of
from rozliczenia.centrum.dad_actions import DadActions
from rozliczenia.centrum.diagnosis import Diagnosis
from rozliczenia.centrum.logged_input_copy import LoggedInputFile
from rozliczenia.centrum.run_logs import (
    SCHEMA_VERSION,
    CentrumLogLines,
    Environment,
    Explanation,
    LoggedCheck,
    LoggedDiagnosis,
    LoggedMessage,
    LoggedPhase,
    LoggedTemplate,
    RunLog,
    StartFacts,
    Tool,
)
from rozliczenia.allowed_words import WORKER_HEADERS, CellVocabulary, listed_people, outgoing_where, vocabulary
from rozliczenia.centrum.runs import EndedRun
from rozliczenia.centrum.settings.files import Unreadable
from rozliczenia.client_data import ForbiddenValues
from rozliczenia.input_copy import CopiedFile
from rozliczenia.text import normalize_text
from rozliczenia.worker_list import WorkerList


def logs_of(
    run: EndedRun,
    *,
    tool: Tool,
    environment: Environment,
    dad_actions: DadActions,
    centrum_log: CentrumLogLines | None = None,
) -> RunLog:
    info, stopped, snapshot = run.info, run.stopped, run.snapshot
    copied = None if run.input_copy is None else run.input_copy.files()
    words = run_vocabulary(run, copied or ())
    process_logs = declaration_of(info.process).logs(
        None if run.shown is None else run.shown.engine_summary, None if stopped is None else stopped.stop.facts, words
    )
    return RunLog(
        **dict(StartFacts.of_run(info, run.started_at)),
        schema_version=SCHEMA_VERSION,
        ended_at=run.ended_at,
        duration_ms=run.duration_ms,
        tool=tool,
        result=run.result,
        ending=run.ending,
        stop_kind=None if stopped is None else stopped.kind,
        issue_count=None if snapshot is None else snapshot.issue_count,
        messages=[LoggedMessage.of("stop", stop, run.forbidden) for stop in run.stops]
        + [LoggedMessage.of("warning", warning, run.forbidden, at_start=True) for warning in run.settings.warnings]
        + [LoggedMessage.of("warning", warning, run.forbidden) for warning in run.result_warnings],
        technical_notes=list(run.technical_notes),
        summary=None if run.shown is None else run.shown.summary,
        phases=LoggedPhase.all_of(run.progress.phases, snapshot),
        templates=[]
        if snapshot is None
        else [
            LoggedTemplate(
                wykonawca=template.worker_name,
                outcome=template.outcome,
                rows=template.rows,
                duration_ms=template.duration_ms,
                started_at=template.started_at,
                ended_at=template.ended_at,
            )
            for template in snapshot.templates
        ],
        **dict(process_logs),
        environment=environment,
        trace=None if stopped is None else stopped.stop.trace,
        diagnosis=None,
        dad_actions=dad_actions,
        centrum_log=centrum_log,
        input_copy=None if copied is None else [LoggedInputFile.of(file, words) for file in copied],
        input_copy_notes=[] if copied is None else _domain_fact_notes(copied),
        **run.settings.logged(),
    )


def run_vocabulary(run: EndedRun, copied: Sequence[CopiedFile]) -> CellVocabulary:
    settings = run.settings
    snapshot = settings.snapshot
    rules = settings.quantity_rules
    legend = settings.activity_legend
    workers = settings.workers
    if snapshot is not None:
        read_rules, read_legend = snapshot.quantity_rules_or_unreadable, snapshot.activity_legend_or_unreadable
        rules = rules or (None if isinstance(read_rules, Unreadable) else read_rules)
        legend = legend or (None if isinstance(read_legend, Unreadable) else read_legend)
        listed = snapshot.workers.counted_or_unreadable()
        workers = workers or (listed if isinstance(listed, WorkerList) else None)
    people = () if workers is None else listed_people(workers)
    workers_in_files = ([value] for value in _column_values(copied, WORKER_HEADERS))
    return vocabulary(rules, legend, [*people, *workers_in_files], run.forbidden)


def _column_values(files: Sequence[CopiedFile], headers: frozenset[str]) -> list[str]:
    return list(
        dict.fromkeys(
            value
            for file in files
            for sheet in file.sheets
            for letter in (letter for letter, header in sheet.columns.items() if normalize_text(header) in headers)
            for row in sheet.rows
            if isinstance(value := row.cells.get(letter), str)
        )
    )


def logged_diagnosis(diagnosis: Diagnosis, *, diagnosed_at: datetime, forbidden: ForbiddenValues) -> LoggedDiagnosis:
    explanation = diagnosis.explanation
    return LoggedDiagnosis(
        diagnosed_at=diagnosed_at,
        explanation=Explanation(
            code=explanation.code, what=explanation.what, where=outgoing_where(explanation, forbidden), action=explanation.action
        ),
        next_action=diagnosis.next_action,
        checks=[
            LoggedCheck(
                label=check.label,
                state=check.state,
                detail=check.detail,
                code=None if check.message is None else check.message.code,
            )
            for check in diagnosis.checks
        ],
    )


def _domain_fact_notes(files: Sequence[CopiedFile]) -> list[str]:
    return [
        f"Fakt domeny złamany: wiersz {row} arkusza {sheet.name} w {file.name} ma datę z godziną dwie kolumny na lewo od "
        "DATA GODZ. POCZ., a nie jest pierwszym wierszem bloku wklejenia; pamięć reguły danych zna go w obu położeniach "
        "(ADR 0025)."
        for file in files
        for sheet in file.sheets
        for row in sheet.paste.traced_rows
    ]
