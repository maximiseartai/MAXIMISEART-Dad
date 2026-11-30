from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import time
from types import MappingProxyType
from typing import Final, assert_never

from rozliczenia.centrum.contract.quantity_rules import SentenceColumn, SentencePart, SentenceText
from rozliczenia.quantity_engine import (
    ActivitiesContain,
    Component,
    Condition,
    ContainsComponent,
    ContractFirstWord,
    DeviceGroup,
    DevicesText,
    Fill,
    HasGroup,
    LeaveEmpty,
    Multiplier,
    QuantityRule,
    StartedAt,
    TextMode,
    Write,
    WriteNothing,
)

_DAYS: Final = ("poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela")
_GROUPS: Final[Mapping[DeviceGroup, str]] = {DeviceGroup.ROUTER: "router", DeviceGroup.TV: "TV", DeviceGroup.EXTENDER: "extender"}
_NONE: Final[Mapping[str, str]] = MappingProxyType({})


def first_spellings(components: Iterable[Component]) -> Mapping[str, str]:
    return MappingProxyType({component.id: component.spellings[0] for component in components})


def rule_sentence(
    rule: QuantityRule, spellings: Mapping[str, str], names: Mapping[str, str], *, unlisted: Mapping[str, str] = _NONE
) -> list[SentencePart]:
    components = {**unlisted, **spellings}
    held = [_condition(condition, components) for condition in rule.conditions if not condition.negated]
    excepted = [_condition(condition, components) for condition in rule.conditions if condition.negated]
    action = _action(rule.action, components, names)
    exception = f"ale nie gdy {_joined(excepted, ' albo ')}" if excepted else ""
    if held:
        return _parts(f"Jeśli {_joined(held, ' i ')}{', ' + exception if exception else ''}, to ", *action, ".")
    first, *rest = action
    assert isinstance(first, str), "działanie zaczyna się od słowa"
    return _parts(first[:1].upper() + first[1:], *rest, f", {exception}." if exception else ".")


def component_sentence(component: Component) -> list[SentencePart]:
    others = ", ".join(f"„{spelling}”" for spelling in component.spellings[1:])
    also = f", też {others}" if others else ""
    group = "" if component.group is None else f", grupa {_GROUPS[component.group]}"
    return _parts(f"Składnik „{component.spellings[0]}”{also}{group}.")


def plain_sentence(parts: Sequence[SentencePart]) -> str:
    return "".join(
        part.text if isinstance(part, SentenceText) else part.letter if part.name is None else f"{part.name} ({part.letter})"
        for part in parts
    )


def _named(component: str, components: Mapping[str, str]) -> str:
    return components.get(component, component)


def _condition(condition: Condition, components: Mapping[str, str]) -> str:
    match condition:
        case ContainsComponent(component=component):
            return f"URZĄDZENIA zawierają „{_named(component, components)}”"
        case DevicesText(mode=mode, text=text):
            match mode:
                case TextMode.EMPTY:
                    return "URZĄDZENIA są puste"
                case TextMode.EXACTLY:
                    return f"URZĄDZENIA to dokładnie „{text}”"
                case TextMode.CONTAINS:
                    return f"URZĄDZENIA zawierają tekst „{text}”"
                case _:
                    assert_never(mode)
        case ActivitiesContain(text=text):
            return f"CZYNNOŚCI zawierają „{text}”"
        case ContractFirstWord(word=word):
            return f"UMOWA zaczyna się od słowa „{word}”"
        case StartedAt(days=days, since=since):
            return f"DATA to {_days(days)} od {_hour(since)}"
        case HasGroup(group=group):
            return f"zlecenie ma urządzenie z grupy {_GROUPS[group]}"
        case _:
            assert_never(condition)


def _action(
    action: Fill | WriteNothing | LeaveEmpty, components: Mapping[str, str], names: Mapping[str, str]
) -> list[str | SentenceColumn]:
    match action:
        case Fill(writes=writes):
            amounts: dict[str, list[str]] = {}
            for write in writes:
                amounts.setdefault(_amount(write, components), []).append(write.column)
            parts: list[str | SentenceColumn] = ["wpisz "]
            for index, (amount, columns) in enumerate(amounts.items()):
                parts += [" oraz " if index else "", f"{amount} w ", *_columns(columns, names)]
            return parts
        case WriteNothing():
            return ["nic nie wpisuj w tym zleceniu"]
        case LeaveEmpty(columns=columns):
            empty = "pustą" if len(columns) == 1 else "puste"
            return ["zostaw ", *_columns(columns, names), f" {empty} w Rozliczeniu pracownika"]
        case _:
            assert_never(action)


def _amount(write: Write, components: Mapping[str, str]) -> str:
    times = "" if write.value == 1 else f"{write.value} × "
    match write.multiplier:
        case Multiplier.ONCE:
            return str(write.value)
        case Multiplier.COMPONENT:
            return f"{times}liczbę „{_named(write.component or '', components)}”"
        case Multiplier.PIECES:
            return f"{times}„N szt” z CZYNNOŚCI za każde „{_named(write.component or '', components)}”"
        case _:
            assert_never(write.multiplier)


def _columns(letters: Sequence[str], names: Mapping[str, str]) -> list[str | SentenceColumn]:
    parts: list[str | SentenceColumn] = []
    for index, letter in enumerate(letters):
        if index:
            parts.append(" i " if index == len(letters) - 1 else ", ")
        parts.append(SentenceColumn(kind="column", letter=letter, name=names.get(letter) or None))
    return parts


def _days(days: frozenset[int]) -> str:
    runs: list[list[int]] = []
    for day in sorted(days):
        if runs and runs[-1][-1] == day - 1:
            runs[-1].append(day)
        else:
            runs.append([day])
    shown = [
        f"{_DAYS[run[0]]}–{_DAYS[run[-1]]}" if len(run) >= 3 else ", ".join(_DAYS[day] for day in run) for run in runs
    ]
    return ", ".join(shown)


def _hour(since: time) -> str:
    return f"{since.hour}:{since.minute:02d}"


def _joined(items: Sequence[str], last: str) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + last + items[-1]


def _parts(*items: str | SentenceColumn) -> list[SentencePart]:
    parts: list[SentencePart] = []
    for item in items:
        if isinstance(item, SentenceColumn):
            parts.append(item)
        elif item and parts and isinstance(parts[-1], SentenceText):
            parts[-1] = SentenceText(kind="text", text=parts[-1].text + item)
        elif item:
            parts.append(SentenceText(kind="text", text=item))
    return parts
