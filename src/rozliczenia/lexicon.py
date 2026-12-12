from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from functools import cache, lru_cache
from itertools import product
import lzma
from pathlib import Path
import re
import threading
from typing import Final, final

_FOLDER: Final = Path(__file__).with_name("slownik")
_PLAIN: Final = str.maketrans("ąćęłńóśźż", "acelnoszz")
_PLAIN_LETTERS: Final = {"a": "aą", "c": "cć", "e": "eę", "l": "lł", "n": "nń", "o": "oó", "s": "sś", "z": "zźż"}
_MAX_PLAIN_LETTERS: Final = 8
_STREET_ENDINGS: Final = (("iej", "ia"), ("ej", "a"), ("ą", "a"), ("ego", "y"), ("ego", "i"), ("ym", "y"), ("im", "i"))
_SHORTEST_STREET_WORD: Final = 3
_WORD_CACHE: Final = 1 << 17


@dataclass(frozen=True, slots=True)
class _Affix:
    flag: str
    strip: str
    add: str
    cross: bool
    condition: re.Pattern[str]


@final
class _Lexicon:
    def __init__(self, folder: Path) -> None:
        self.stems: dict[str, str] = {}
        flag_sets: dict[str, str] = {}
        for line in _lines(folder / "sjp-tematy.xz"):
            stem, _, flags = line.partition("/")
            self.stems[stem] = flag_sets.setdefault(flags, flags)
        self.prefixes, self.suffixes = _affixes(_lines(folder / "sjp-afiksy.xz"))
        self.first_names = frozenset(_lines(folder / "pesel-imiona.xz"))
        self.plain_streets = frozenset(word.translate(_PLAIN) for word in _lines(folder / "teryt-ulice.xz"))
        self.jargon = frozenset((folder / "zargon.txt").read_text(encoding="utf-8").split())

    def stems_of(self, word: str) -> Iterator[str]:
        if word in self.stems:
            yield word
        yield from self._suffixed(word, ())
        for add, prefixes in self.prefixes.items():
            if not word.startswith(add) or len(word) == len(add):
                continue
            for prefix in prefixes:
                rest = prefix.strip + word[len(add) :]
                if not prefix.condition.match(rest):
                    continue
                if prefix.flag in self.stems.get(rest, ""):
                    yield rest
                if prefix.cross:
                    yield from self._suffixed(rest, (prefix.flag,))

    def forms(self, stem: str) -> Iterator[str]:
        flags = self.stems.get(stem)
        if flags is None:
            return
        yield stem
        suffixed = [stem]
        for suffix in (suffix for suffixes in self.suffixes.values() for suffix in suffixes if suffix.flag in flags):
            if stem.endswith(suffix.strip) and suffix.condition.search(stem):
                form = stem[: len(stem) - len(suffix.strip)] + suffix.add
                suffixed.append(form)
                yield form
        for prefix in (prefix for prefixes in self.prefixes.values() for prefix in prefixes if prefix.flag in flags):
            for form in suffixed:
                if form.startswith(prefix.strip) and prefix.condition.match(form):
                    yield prefix.add + form[len(prefix.strip) :]

    def _suffixed(self, word: str, prefix_flags: Sequence[str]) -> Iterator[str]:
        for length in range(len(word)):
            for suffix in self.suffixes.get(word[len(word) - length :] if length else "", ()):
                if prefix_flags and not suffix.cross:
                    continue
                stem = word[: len(word) - length] + suffix.strip
                flags = self.stems.get(stem)
                if (
                    flags is not None
                    and suffix.flag in flags
                    and all(flag in flags for flag in prefix_flags)
                    and suffix.condition.search(stem)
                ):
                    yield stem


@lru_cache(maxsize=_WORD_CACHE)
def known(word: str) -> bool:
    words = _lexicon()
    return word in words.jargon or next(words.stems_of(word), None) is not None


@lru_cache(maxsize=_WORD_CACHE)
def known_without_polish_letters(word: str) -> bool:
    positions = [index for index, letter in enumerate(word) if letter in _PLAIN_LETTERS]
    if word != word.translate(_PLAIN) or len(positions) > _MAX_PLAIN_LETTERS:
        return False
    for letters in product(*(_PLAIN_LETTERS[word[index]] for index in positions)):
        spelled = list(word)
        for index, letter in zip(positions, letters, strict=True):
            spelled[index] = letter
        candidate = "".join(spelled)
        if candidate != word and known(candidate):
            return True
    return False


def plain(word: str) -> str:
    return word.translate(_PLAIN)


@cache
def declined(stems: frozenset[str]) -> frozenset[str]:
    words = _lexicon()
    return frozenset(form for stem in stems for form in words.forms(stem))


@lru_cache(maxsize=_WORD_CACHE)
def first_name(word: str) -> bool:
    capitalized = word[:1].upper() + word[1:].casefold()
    words = _lexicon()
    stems = {capitalized, *words.stems_of(capitalized), *words.stems_of(capitalized.lower())}
    return any(stem.casefold() in words.first_names for stem in stems)


@lru_cache(maxsize=_WORD_CACHE)
def street_word(word: str) -> bool:
    plain = word.casefold().translate(_PLAIN)
    forms = {plain, *(plain[: -len(ending)] + base for ending, base in _STREET_ENDINGS if plain.endswith(ending))}
    streets = _lexicon().plain_streets
    return len(plain) >= _SHORTEST_STREET_WORD and any(form in streets for form in forms)


def _lines(path: Path) -> Iterator[str]:
    with lzma.open(path, "rt", encoding="utf-8", newline="\n") as text:
        for line in text:
            yield line.removesuffix("\n")


def _affixes(lines: Iterable[str]) -> tuple[dict[str, list[_Affix]], dict[str, list[_Affix]]]:
    prefixes: dict[str, list[_Affix]] = {}
    suffixes: dict[str, list[_Affix]] = {}
    cross: dict[tuple[str, str], bool] = {}
    for line in lines:
        kind, flag, *rest = line.split()
        if len(rest) == 2:
            cross[kind, flag] = rest[0] == "Y"
            continue
        strip, add, condition = rest
        strip, add = ("" if strip == "0" else strip), ("" if add == "0" else add)
        if kind == "PFX":
            prefixes.setdefault(add, []).append(_Affix(flag, strip, add, cross[kind, flag], re.compile(f"(?:{condition})")))
        else:
            suffixes.setdefault(add, []).append(_Affix(flag, strip, add, cross[kind, flag], re.compile(f"(?:{condition})\\Z")))
    return prefixes, suffixes


_LOADING: Final = threading.Lock()


def _lexicon() -> _Lexicon:
    with _LOADING:
        return _loaded()


@cache
def _loaded() -> _Lexicon:
    return _Lexicon(_FOLDER)
