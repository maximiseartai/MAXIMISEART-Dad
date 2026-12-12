from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

from fastapi import APIRouter

from rozliczenia.allowed_words import names_and_streets
from rozliczenia.client_data import ForbiddenValues, Outgoing, guarded, tool
from rozliczenia.centrum.contract import common as common_contract
from rozliczenia.centrum.contract import dad_notes as dad_notes_contract
from rozliczenia.centrum.contract import metrics as metrics_contract
from rozliczenia.centrum.contract import runs as runs_contract
from rozliczenia.centrum import refusal
from rozliczenia.centrum.box_prefix import titled
from rozliczenia.centrum.case_delivery import logs_line, note_post, shown_logs_line
from rozliczenia.centrum.dad_cases import NOTE, Case, DadCases
from rozliczenia.centrum.keyed_box import KeyedBox
from rozliczenia.centrum.outbox import DELIVERY_WAIT_S, Outbox
from rozliczenia.centrum.scope import BoxPrefix
from rozliczenia.centrum.tool_freshness import CommitSource
from rozliczenia.centrum.version import version_label
from rozliczenia.centrum.work import CentrumWork
from rozliczenia.wall_clock import utc_now

RECENT_RUNS: Final = 6

History = Callable[[], list[metrics_contract.ProcessRun]]
LogsAddress = Callable[[str], str | None]
People = Callable[[], Sequence[Sequence[str]]]


@dataclass(frozen=True)
class PinnedRun:
    run: dad_notes_contract.PinnableRun
    logs: str | None


@dataclass(frozen=True)
class NoteIssue:
    title: Outgoing
    body: Outgoing
    shown_body: str


def note_issue(
    title: str,
    body: str,
    commit: str | None,
    pinned: PinnedRun | None,
    forbidden: ForbiddenValues,
    people: Sequence[Sequence[str]],
) -> NoteIssue:
    version = f"wersja narzędzia {version_label(commit)}"
    title_guarded = guarded(forbidden, names_and_streets(title, people, forbidden), "tytuł Uwagi taty")
    body_guarded = guarded(forbidden, names_and_streets(body, people, forbidden), "treść Uwagi taty")
    notes = "".join(f"\n{note}" for note in (*title_guarded.notes, *body_guarded.notes))
    text = f"{body_guarded.text}{notes}".strip("\n")

    def with_footer(logs: Callable[[str, str | None], str]) -> str:
        footer = f"Uwaga ogólna · {version}" if pinned is None else _pinned_footer(pinned, version, logs)
        return f"{text}\n\n{footer}" if text else footer

    return NoteIssue(title_guarded.text, tool(with_footer(logs_line)), with_footer(shown_logs_line))


def _pinned_footer(pinned: PinnedRun, version: str, logs: Callable[[str, str | None], str]) -> str:
    run = pinned.run
    started = run.started_at.astimezone()
    facts = (run.process_label, run.period, run.mode.word, runs_contract.result_word(run.tone), f"{started:%d.%m.%Y, %H:%M}")
    return f"Uruchomienie: {' · '.join((*facts, version))}\n{logs(run.run_id, pinned.logs)}"


def _pinnable(history: History) -> list[dad_notes_contract.PinnableRun]:
    try:
        runs = history()
    except OSError:
        raise refusal.history_unreadable() from None
    return [dad_notes_contract.PinnableRun.model_validate(run, from_attributes=True) for run in runs if run.run_id is not None]


def _pickable(own: list[dad_notes_contract.PinnableRun], selected: str | None) -> list[dad_notes_contract.PinnableRun]:
    return own[:RECENT_RUNS] + [run for run in own[RECENT_RUNS:] if run.run_id == selected]


def _pinned(run_id: str | None, history: History, logs: LogsAddress) -> PinnedRun | None:
    if run_id is None:
        return None
    run = next((run for run in _pinnable(history) if run.run_id == run_id), None)
    if run is None:
        raise refusal.run_not_in_history()
    return PinnedRun(run, logs(run_id))


def send(
    request: dad_notes_contract.DadNoteRequest,
    cases: DadCases,
    outbox: Outbox,
    box: KeyedBox,
    commit: str | None,
    pinned: PinnedRun | None,
    forbidden: ForbiddenValues,
    prefix: BoxPrefix | None,
    people: Sequence[Sequence[str]],
) -> common_contract.SendState:
    issue = note_issue(request.title, request.body, commit, pinned, forbidden, people)
    run_id = None if pinned is None else pinned.run.run_id
    note = Case(NOTE, uuid.uuid4().hex, issue.title, commit, utc_now(), number=None, run_id=run_id)
    cases.add(note)
    logs_on_the_way = pinned is not None and pinned.logs is None
    queued = outbox.post(note_post(note.id, titled(prefix, issue.title), issue.body, logs_on_the_way=logs_on_the_way))
    if not queued:
        cases.forget(NOTE, note.id)
        raise refusal.note_not_queued()
    if outbox.wait_delivered(note.id, NOTE.label, timeout_s=DELIVERY_WAIT_S):
        return common_contract.Sent(state="sent")
    return cases.queued(note.id, box)


def dad_notes_router(
    work: CentrumWork,
    cases: DadCases,
    outbox: Outbox,
    box: KeyedBox,
    commit: CommitSource,
    history: History,
    logs: LogsAddress,
    people: People,
) -> APIRouter:
    forbidden = work.forbidden
    router = APIRouter(prefix="/api/dad-notes", tags=["uwagi-taty"])
    refusals: dict[int | str, dict[str, object]] = {status: {"model": common_contract.Problem} for status in (404, 500)}

    @router.get("/runs", operation_id="getDadNoteRuns", responses={500: {"model": common_contract.Problem}})
    def runs(selected: str | None = None) -> list[dad_notes_contract.PinnableRun]:
        return _pickable(_pinnable(history), selected)

    @router.post("/draft", operation_id="draftDadNote", responses=refusals)
    def draft(text: dad_notes_contract.DadNoteText) -> dad_notes_contract.DadNoteDraft:
        issue = note_issue(text.title, text.body, commit(), _pinned(text.run_id, history, logs), forbidden, people())
        return dad_notes_contract.DadNoteDraft.model_validate(issue, from_attributes=True)

    @router.post("", operation_id="sendDadNote", responses=refusals)
    def send_note(request: dad_notes_contract.DadNoteRequest) -> common_contract.SendState:
        pinned = _pinned(request.run_id, history, logs)
        return send(request, cases, outbox, box, commit(), pinned, forbidden, work.box_prefix, people())

    return router
