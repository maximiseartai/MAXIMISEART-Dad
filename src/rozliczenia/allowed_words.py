from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from enum import Enum
import re
from typing import Final, final

from . import register_columns
from .activity_legend import ActivityLegend
from .lexicon import first_name, known, known_without_polish_letters, street_word
from .client_data import MASKS, WORD_MASK, ForbiddenValues, WithoutSubclasses, forbidden_spans, free_text, remembered
from .message import Cited, Message, quoted
from .order_kind import OrderKind
from .quantity_engine import QuantityRules, device_words
from .raw_orders import OPERATOR_TEXTS, known_operator
from .text import normalize_text
from .worker_list import WorkerList

_ALLOWED: Final = object()
_NO_SUBCLASSES: Final = "Tekst komórki po liście dozwolonych słów nie ma podklas."


@final
class AllowedCell(str, metaclass=WithoutSubclasses, refusal=_NO_SUBCLASSES):
    __slots__ = ()

    def __new__(cls, text: str, proof: object) -> AllowedCell:
        if proof is not _ALLOWED:
            raise TypeError("Tekst komórki do wysyłki daje tylko rozliczenia.allowed_words.allowed_cell.")
        return super().__new__(cls, text)

    def __init_subclass__(cls, **kwargs: object) -> None:
        raise TypeError(_NO_SUBCLASSES)


class CellKind(Enum):
    CLOSED = "zamknięta"
    DEVICES = "urządzenia"
    ACTIVITIES = "czynności"
    TEXT = "tekst"


def _headers(*columns: register_columns.Column) -> frozenset[str]:
    return frozenset(normalize_text(header) for column in columns for header in (column.target_header, *column.register_headers))


_KINDS_BY_HEADER: Final = {
    **dict.fromkeys(
        _headers(register_columns.DATE, register_columns.CITY, register_columns.ORDER_NUMBER, register_columns.WORKER),
        CellKind.CLOSED,
    ),
    **dict.fromkeys(_headers(register_columns.DEVICES), CellKind.DEVICES),
    **dict.fromkeys(_headers(register_columns.ACTIVITIES), CellKind.ACTIVITIES),
}
WORKER_HEADERS: Final = _headers(register_columns.WORKER)


def cell_kind(header: object) -> CellKind:
    return _KINDS_BY_HEADER.get(normalize_text(header), CellKind.TEXT)


_WORD: Final = re.compile(r"(?:[^\W_]|/)+")
_TOKEN: Final = re.compile("|".join((*(re.escape(mask) for mask in MASKS), _WORD.pattern)))
_NUMBER: Final = re.compile(r"\d+(?:/\d+)*(?:m|mb|cm|szt|x|gb|mb/s|mbps|zł|h|min)?", re.IGNORECASE)
_HOUSE: Final = re.compile(r"\d{1,4}[^\W\d_]?(?:/\d{1,4}[^\W\d_]?)?")
_HOUSE_GAP: Final = re.compile(r"[ \t]{1,2}")
_LOCAL_AFTER_M: Final = re.compile(r"\.[ \t]*\d")
_UNITS: Final = frozenset(
    {"m", "mb", "metr", "metry", "metrów", "szt", "sztuk", "sztuki", "x", "zł", "h", "min", "cm", "razy", "km"}
)
_LOCATIVE: Final = frozenset(
    {
        "na", "przy", "przed", "za", "obok", "od", "do", "naprzeciw", "naprzeciwko", "adres", "adresie", "adresu",
        "ulicy", "ulica", "ulice", "posesji", "budynku", "bloku", "domu", "pod", "nad", "koło", "kolo", "z", "ze", "w",
    }
)
_TRIGGERS: Final = frozenset(
    {
        "zgłaszający", "zgłaszająca", "zgłaszającego", "zgłaszającej", "zglaszajacy", "zglaszajaca", "pan", "pani",
        "pana", "panu", "panem", "panią", "panie", "p",
    }
)
_TRIGGER_GAP: Final = re.compile(r"[ \t]*[.:]?[ \t]*")
_GROUP_BREAK: Final = re.compile(r"[\n.!?:]")
_AFTER_INITIAL: Final = re.compile(r"\.[^\n.!?:]*")
_SENTENCE_GAP: Final = re.compile(r"[.!?\n:;]")
_SENTENCE_WORDS: Final = frozenset({"opis", "uwagi"})
_QUOTES: Final = "„”"
@dataclass(frozen=True)
class _Token:
    text: str
    start: int
    end: int
    mask: bool

    @property
    def folded(self) -> str:
        return self.text.casefold()

    @property
    def capital(self) -> bool:
        return self.text.lstrip("/")[:1].isupper()


def _tokens(text: str) -> list[_Token]:
    return [_Token(found.group(), found.start(), found.end(), found.group() in MASKS) for found in _TOKEN.finditer(text)]


@final
@dataclass(frozen=True, eq=False)
class CellVocabulary:
    rules: QuantityRules | None
    legends: tuple[ActivityLegend, ...]
    words: frozenset[str]
    people: tuple[frozenset[str], ...]
    forbidden: ForbiddenValues | None
    _people_words: frozenset[str] = field(init=False, repr=False)
    _decided: dict[tuple[CellKind, str, int], str] = field(init=False, repr=False, default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_people_words", frozenset(word for person in self.people for word in person))

    def reads(self, token: _Token) -> bool:
        return (
            token.folded in self.words
            or any(legend.spells(token.text) for legend in self.legends)
            or _NUMBER.fullmatch(token.text) is not None
        )

    def person_word(self, token: _Token) -> bool:
        return token.folded in self._people_words

    def one_person(self, words: Iterable[str]) -> bool:
        folded = {word.casefold() for word in words}
        return any(folded <= person for person in self.people)

    def kept_whole(self, text: str, kind: CellKind) -> bool:
        match kind:
            case CellKind.CLOSED:
                return True
            case CellKind.ACTIVITIES:
                return known_operator(text)
            case CellKind.DEVICES | CellKind.TEXT:
                return False

    def read_spans(self, text: str, kind: CellKind) -> list[tuple[int, int]]:
        match kind:
            case CellKind.DEVICES:
                read = [] if self.rules is None else list(self.rules.devices.read_spans(text))
                words = device_words(text)
                unread = [(token.start, token.end) for token in _tokens(text) if not any(_overlap(token, (word.start, word.end)) for word in words)]
                return [*read, *unread]
            case CellKind.ACTIVITIES | CellKind.CLOSED | CellKind.TEXT:
                return []

    def values(self, text: str) -> tuple[tuple[int, int], ...]:
        return () if self.forbidden is None else forbidden_spans(self.forbidden, text)

    def decided(self, text: str, kind: CellKind) -> str:
        key = (kind, text, 0 if self.forbidden is None else remembered(self.forbidden))
        found = self._decided.get(key)
        if found is None:
            found = text if self.kept_whole(text, kind) else _masked(self, text, kind, full=True)
            self._decided[key] = found
        return found


def _overlap(token: _Token, span: tuple[int, int]) -> bool:
    return token.start < span[1] and span[0] < token.end


def _words_of(texts: Iterable[object]) -> frozenset[str]:
    return frozenset(word.casefold() for text in texts for word in _WORD.findall(str(text)))


_KIND_WORDS: Final = tuple(kind.value for kind in OrderKind if kind is not OrderKind.OTHER)


def vocabulary(
    rules: QuantityRules | None,
    legend: ActivityLegend | None,
    people: Iterable[Iterable[object]],
    forbidden: ForbiddenValues | None,
) -> CellVocabulary:
    written = (*(() if rules is None else rules.read_texts()), *OPERATOR_TEXTS, *_KIND_WORDS)
    legends = () if legend is None else (legend,)
    return CellVocabulary(rules, legends, _words_of(written), _people(people), forbidden)


def _people(people: Iterable[Iterable[object]]) -> tuple[frozenset[str], ...]:
    return tuple(dict.fromkeys(person for person in (_words_of(texts) for texts in people) if person))


BASE_VOCABULARY: Final = vocabulary(None, None, (), None)


def allowed_cell(vocabulary: CellVocabulary, text: str, kind: CellKind) -> AllowedCell:
    return AllowedCell(vocabulary.decided(str.__str__(text), kind), _ALLOWED)


def logged(text: str) -> AllowedCell:
    return text if isinstance(text, AllowedCell) else AllowedCell(str.__str__(text), _ALLOWED)


def listed_people(workers: WorkerList) -> tuple[tuple[str, ...], ...]:
    return tuple((worker.name, *worker.logins) for worker in workers.workers)


def names_and_streets(text: str, people: Iterable[Iterable[object]], forbidden: ForbiddenValues | None) -> str:
    names = CellVocabulary(None, (), frozenset(), _people(people), forbidden)
    return _masked(names, text, CellKind.TEXT, full=False)


def outgoing_where(message: Message, forbidden: ForbiddenValues | None) -> str:
    cells = vocabulary(None, None, (), forbidden)
    parts = (message.where,) if isinstance(message.where, str) else message.where
    return "".join(_outgoing_part(cells, part) for part in parts)


def _outgoing_part(cells: CellVocabulary, part: str | Cited) -> str:
    match part:
        case Cited():
            return quoted(allowed_cell(cells, part.text, CellKind.TEXT))
        case str() if any(mark in part for mark in _QUOTES):
            return allowed_cell(cells, part, CellKind.TEXT)
        case str():
            return part


def _outside_values(text: str, values: Sequence[tuple[int, int]]) -> tuple[str, list[tuple[int, int]]]:
    rewritten = ""
    kept: list[tuple[int, int]] = []
    position = 0
    for start, end in values:
        rewritten += free_text(text[position:start])
        kept.append((len(rewritten), len(rewritten) + end - start))
        rewritten += text[start:end]
        position = end
    return rewritten + free_text(text[position:]), kept


def _masked(vocabulary: CellVocabulary, raw: str, kind: CellKind, *, full: bool) -> str:
    text, values = _outside_values(raw, vocabulary.values(raw))
    tokens = _tokens(text)
    spans = [*values, *(vocabulary.read_spans(text, kind) if full else ())]
    domain = [
        token.mask or not token.text.strip("/") or any(_overlap(token, span) for span in spans) or (full and vocabulary.reads(token)) for token in tokens
    ]
    person = [not token.mask and vocabulary.person_word(token) for token in tokens]
    runs = _capital_groups(text, tokens)
    _drop_partial_people(vocabulary, text, tokens, runs, domain, person, full=full)
    named = {
        index
        for run in runs
        if any(not (domain[index] or person[index]) and _name_like(text, tokens[index], full=full) for index in run)
        for index in run
    }
    masked = [False] * len(tokens)
    for index, token in enumerate(tokens):
        if not (domain[index] or person[index]):
            in_name = index in named or _compound_name(text, token, full=full)
            in_name = in_name and (token.folded not in _TRIGGERS or _initial(text, token))
            masked[index] = in_name or _masks(text, tokens, masked, index, full=full)
    return _rebuilt(text, tokens, masked)


def _capital_groups(text: str, tokens: Sequence[_Token]) -> list[range]:
    groups: list[range] = []
    start = 0
    while start < len(tokens):
        end = start
        if tokens[start].capital and not tokens[start].mask:
            following = _next_word(tokens, end)
            while (
                following is not None
                and tokens[following].capital
                and not tokens[following].mask
                and _in_one_sentence(text, tokens[end], tokens[following])
            ):
                end = following
                following = _next_word(tokens, end)
        if end > start:
            groups.append(range(start, end + 1))
        start = end + 1
    return groups


def _next_word(tokens: Sequence[_Token], index: int) -> int | None:
    following = index + 1
    while following < len(tokens) and not tokens[following].text.strip("/"):
        following += 1
    return following if following < len(tokens) else None


def _in_one_sentence(text: str, first: _Token, second: _Token) -> bool:
    gap = text[first.end : second.start]
    return _GROUP_BREAK.search(gap) is None or (_initial(text, first) and _AFTER_INITIAL.fullmatch(gap) is not None)


def _initial(text: str, token: _Token) -> bool:
    return len(token.text.strip("/")) == 1 and token.capital and text.startswith(".", token.end)


def _drop_partial_people(
    vocabulary: CellVocabulary,
    text: str,
    tokens: Sequence[_Token],
    runs: Sequence[range],
    domain: Sequence[bool],
    person: list[bool],
    *,
    full: bool,
) -> None:
    for run in runs:
        if any(person[index] for index in run):
            named = [tokens[index].text for index in run if person[index]]
            strangers = any(
                not person[index] and not domain[index] and _name_like(text, tokens[index], full=full) for index in run
            )
            if strangers or not vocabulary.one_person(named):
                for index in run:
                    person[index] = False


def _compound_name(text: str, token: _Token, *, full: bool) -> bool:
    parts = [_Token(part, token.start, token.end, False) for part in token.text.split("/") if part]
    return len(parts) > 1 and any(part.capital for part in parts) and any(_name_like(text, part, full=full) for part in parts)


def _name_like(text: str, token: _Token, *, full: bool) -> bool:
    return first_name(token.text.strip("/")) or _initial(text, token) or (full and not known(token.folded))


def _masks(text: str, tokens: Sequence[_Token], masked: Sequence[bool], index: int, *, full: bool) -> bool:
    token = tokens[index]
    if full:
        if token.capital and first_name(token.text):
            return True
        if not known(token.folded) and (token.capital or not known_without_polish_letters(token.folded)):
            return True
        if token.capital and not _sentence_start(text, tokens, index):
            return True
    elif token.capital and first_name(token.text) and _followed_by_capital(text, tokens, index):
        return True
    if token.capital and index > 0 and _after_person_mark(text, tokens, masked, index):
        return True
    return _house_after(text, tokens, index) and token.folded not in _LOCATIVE and street_word(token.folded)


def _followed_by_capital(text: str, tokens: Sequence[_Token], index: int) -> bool:
    following = index + 1
    return following < len(tokens) and tokens[following].capital and _adjacent(text, tokens[index], tokens[following])


def _after_person_mark(text: str, tokens: Sequence[_Token], masked: Sequence[bool], index: int) -> bool:
    before = tokens[index - 1]
    if (masked[index - 1] or before.mask) and _adjacent(text, before, tokens[index]):
        return True
    gap = text[before.end : tokens[index].start]
    return before.folded in _TRIGGERS and len(gap) <= len(" : ") and _TRIGGER_GAP.fullmatch(gap) is not None


def _adjacent(text: str, first: _Token, second: _Token) -> bool:
    gap = text[first.end : second.start]
    return len(gap) <= len(" - ") and not any(mark in gap for mark in "\n,;:")


def _sentence_start(text: str, tokens: Sequence[_Token], index: int) -> bool:
    if index == 0:
        return True
    before = tokens[index - 1]
    return _SENTENCE_GAP.search(text, before.end, tokens[index].start) is not None or before.folded in _SENTENCE_WORDS


def _house_after(text: str, tokens: Sequence[_Token], index: int) -> bool:
    if index + 1 >= len(tokens):
        return False
    number = tokens[index + 1]
    if number.mask or not _HOUSE_GAP.fullmatch(text, tokens[index].end, number.start) or not _HOUSE.fullmatch(number.text):
        return False
    if index + 2 < len(tokens):
        after = tokens[index + 2]
        if not after.mask and not text[number.end : after.start].strip() and after.folded in _UNITS:
            return after.folded == "m" and _LOCAL_AFTER_M.match(text, after.end) is not None
    return True


def _rebuilt(text: str, tokens: Sequence[_Token], masked: Sequence[bool]) -> str:
    pieces: list[str] = []
    position = 0
    for token, hidden in zip(tokens, masked, strict=True):
        if hidden:
            pieces += [text[position : token.start], WORD_MASK]
            position = token.end
    pieces.append(text[position:])
    return "".join(pieces)
