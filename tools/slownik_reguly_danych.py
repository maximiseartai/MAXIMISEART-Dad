from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import hashlib
import io
import lzma
from pathlib import Path
import re
import sys
import unicodedata

import openpyxl

OPIS = """Buduje słownik listy dozwolonych słów Reguły danych z przypiętych źródeł publicznych; użyj, gdy zmieniasz źródło albo jego wersję.

Użycie (z katalogu repozytorium):

    python tools/slownik_reguly_danych.py --sjp FOLDER --pesel FOLDER --teryt PLIK

Źródła, każde przypięte skrótem SHA-256 w ``ZRODLA``:

- ``--sjp``: folder z ``pl_PL.dic`` i ``pl_PL.aff`` słownika sjp.pl z repozytorium LibreOffice dictionaries;
- ``--pesel``: folder z ``imiona-m.xlsx`` i ``imiona-k.xlsx``, listami imion pierwszych z rejestru PESEL (dane.gov.pl);
- ``--teryt``: plik ``ULIC_Urzedowy_<data>.csv`` katalogu ULIC rejestru TERYT GUS (eTERYT, pliki pełne).

Narzędzie zapisuje w ``src/rozliczenia/slownik`` pliki, które czyta ``rozliczenia.lexicon``, i ``ZRODLA.md`` z adresem,
datą, licencją i zmianą każdego źródła oraz skrótem każdego pliku. Ze słownika sjp.pl zostają wpisy pisane małą
literą i wpisy imion z PESEL (formy imion w odmianie), z pliku afiksów tylko reguły PFX i SFX, bo lista pyta słownik
tylko o słowo pisane małą literą i o temat imienia. Pliki są w UTF-8 i skompresowane xz, a te same źródła dają te same
bajty. Źródło o innym skrócie to odmowa: nową wersję przypnij w ``ZRODLA`` i zbuduj słownik od nowa.
"""

TARGET = Path(__file__).resolve().parents[1] / "src/rozliczenia/slownik"
WORD = re.compile(r"(?:[^\W_]|/)+")
FIRST_NAME_PEOPLE = 50
SHORTEST_NAME = 3
SHORTEST_STREET_WORD = 3


@dataclass(frozen=True)
class Source:
    name: str
    sha256: str
    address: str
    state: str
    licence: str
    change: str


CC_BY = "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)"
SJP_COMMIT = "c78220a23be17268eb08040fdeb5f817776d520c"
SJP_CHANGE = "wpisy pisane małą literą i wpisy imion z PESEL, z afiksów tylko PFX i SFX, UTF-8, xz"
PESEL_CHANGE = f"imiona pierwsze męskie i żeńskie razem, co najmniej {FIRST_NAME_PEOPLE} osób i {SHORTEST_NAME} litery"
ZRODLA = (
    Source(
        "pl_PL.dic",
        "c0848440599eb88e5aca500418d5f389e562ec2c157b63dbe39d354658ffba49",
        f"https://raw.githubusercontent.com/LibreOffice/dictionaries/{SJP_COMMIT}/pl_PL/pl_PL.dic",
        "słownik sjp.pl z 2026-05-11",
        f"{CC_BY} (sjp.pl udostępnia go też na GPL 2, LGPL 2.1, MPL 1.1 i Apache 2.0)",
        SJP_CHANGE,
    ),
    Source(
        "pl_PL.aff",
        "82973651651aa930335c865b339b98db376ca3dbf3a661b70b9eeb71fdf41dca",
        f"https://raw.githubusercontent.com/LibreOffice/dictionaries/{SJP_COMMIT}/pl_PL/pl_PL.aff",
        "słownik sjp.pl z 2026-05-11",
        f"{CC_BY} (sjp.pl udostępnia go też na GPL 2, LGPL 2.1, MPL 1.1 i Apache 2.0)",
        SJP_CHANGE,
    ),
    Source(
        "imiona-m.xlsx",
        "b9faca8309390781d61475f868dbfe2e5afe6a15a1f15cec529c911a855a58b4",
        "https://api.dane.gov.pl/resources/1159669,lista-imion-meskich-w-rejestrze-pesel-stan-na-20012026-imie-pierwsze/file",
        "rejestr PESEL, stan na 2026-01-20",
        "CC0 1.0",
        PESEL_CHANGE,
    ),
    Source(
        "imiona-k.xlsx",
        "00a7b8f202ea8af7684aff21da1ff47c7a2e935fd12df3b99583303b7d441eea",
        "https://api.dane.gov.pl/resources/1159670,lista-imion-zenskich-w-rejestrze-pesel-stan-na-20012026-imie-pierwsze/file",
        "rejestr PESEL, stan na 2026-01-20",
        "CC0 1.0",
        PESEL_CHANGE,
    ),
    Source(
        "ULIC_Urzedowy_2026-12-09.csv",
        "2d2caee9c534120fa3932373baf0b5ffa80d37fa4680f4d13d9bc4b172481643",
        "https://eteryt.stat.gov.pl/eTeryt/rejestr_teryt/udostepnianie_danych/baza_teryt/uzytkownicy_indywidualni/pobieranie/pliki_pelne.aspx",
        "katalog ULIC (urzędowy) rejestru TERYT GUS, stan na 2026-12-09",
        f"{CC_BY} (dane.gov.pl, zbiór 747); źródło: Główny Urząd Statystyczny",
        f"słowa nazw ulic (NAZWA_1 i NAZWA_2), co najmniej {SHORTEST_STREET_WORD} znaki, bez samych cyfr, małą literą, xz",
    ),
)
SOURCES = {source.name: source for source in ZRODLA}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=OPIS, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sjp", type=Path, required=True, help="Folder z pl_PL.dic i pl_PL.aff słownika sjp.pl.")
    parser.add_argument("--pesel", type=Path, required=True, help="Folder z imiona-m.xlsx i imiona-k.xlsx z PESEL.")
    parser.add_argument("--teryt", type=Path, required=True, help="Plik ULIC_Urzedowy_<data>.csv katalogu ULIC TERYT.")
    return parser


def _pinned(path: Path) -> bytes:
    source = SOURCES.get(path.name)
    if source is None:
        raise SystemExit(f"{path.name} nie jest przypiętym źródłem; przypięte: {', '.join(SOURCES)}.")
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != source.sha256:
        raise SystemExit(f"{path.name} ma skrót {digest}, a przypięty to {source.sha256}: przypnij nową wersję w ZRODLA.")
    return data


def first_names(*workbooks: bytes) -> list[str]:
    people: dict[str, int] = {}
    for data in workbooks:
        sheet = openpyxl.load_workbook(io.BytesIO(data), read_only=True).worksheets[0]
        for index, row in enumerate(sheet.iter_rows(values_only=True)):
            if index == 0 or not row or row[0] is None:
                continue
            name = unicodedata.normalize("NFC", str(row[0]).strip()).casefold()
            people[name] = people.get(name, 0) + (row[-1] if isinstance(row[-1], int) else 0)
    return sorted(
        name
        for name, count in people.items()
        if count >= FIRST_NAME_PEOPLE and len(name) >= SHORTEST_NAME and WORD.fullmatch(name)
    )


def street_words(data: bytes) -> list[str]:
    words: set[str] = set()
    for row in csv.DictReader(data.decode("utf-8-sig").splitlines(), delimiter=";"):
        for part in (row["NAZWA_1"], row["NAZWA_2"]):
            words.update(
                word.casefold()
                for word in WORD.findall(unicodedata.normalize("NFC", part or ""))
                if len(word) >= SHORTEST_STREET_WORD and not word.isdigit()
            )
    return sorted(words)


def stems(dic: bytes, names: frozenset[str]) -> list[str]:
    kept: dict[str, None] = {}
    for line in dic.decode("iso8859-2").splitlines()[1:]:
        stem = line.split("/", 1)[0]
        if stem and (stem == stem.lower() or stem.casefold() in names):
            kept[line] = None
    return list(kept)


def affixes(aff: bytes) -> list[str]:
    return [" ".join(line.split()) for line in aff.decode("iso8859-2").splitlines() if line.startswith(("PFX ", "SFX "))]


def _xz(lines: list[str]) -> bytes:
    return lzma.compress("".join(f"{line}\n" for line in lines).encode("utf-8"), preset=9 | lzma.PRESET_EXTREME)


def _sources_text(outputs: dict[str, bytes]) -> str:
    rows = "".join(
        f"| `{source.name}` | {source.state} | {source.address} | {source.licence} | {source.change} | `{source.sha256}` |\n"
        for source in ZRODLA
    )
    files = "".join(f"| `{name}` | {len(data)} | `{hashlib.sha256(data).hexdigest()}` |\n" for name, data in outputs.items())
    return (
        "# Źródła słownika listy dozwolonych słów\n\n"
        "Pliki tego folderu zapisuje `tools/slownik_reguly_danych.py` ze źródeł publicznych poniżej, a czyta je\n"
        "`rozliczenia.lexicon` (ADR 0025). Nie zmieniaj ich ręcznie. Wyjątek to `zargon.txt`: słowa żargonu z plików\n"
        "taty, które przeszły filtr imion, nazwisk, ulic, miejscowości i Wykonawców i które przejrzał koordynator na\n"
        "zgodę Maksa (12.12.2026).\n\n"
        "| Źródło | Stan | Adres | Licencja | Zmiana | SHA-256 źródła |\n|---|---|---|---|---|---|\n"
        f"{rows}\n"
        "| Plik | Bajty | SHA-256 |\n|---|---|---|\n"
        f"{files}"
    )


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    names = first_names(_pinned(args.pesel / "imiona-m.xlsx"), _pinned(args.pesel / "imiona-k.xlsx"))
    outputs = {
        "sjp-tematy.xz": _xz(stems(_pinned(args.sjp / "pl_PL.dic"), frozenset(names))),
        "sjp-afiksy.xz": _xz(affixes(_pinned(args.sjp / "pl_PL.aff"))),
        "pesel-imiona.xz": _xz(names),
        "teryt-ulice.xz": _xz(street_words(_pinned(args.teryt))),
    }
    TARGET.mkdir(parents=True, exist_ok=True)
    for name, data in outputs.items():
        (TARGET / name).write_bytes(data)
    (TARGET / "ZRODLA.md").write_bytes(_sources_text(outputs).encode("utf-8"))
    for name, data in outputs.items():
        print(f"{name}: {len(data)} B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
