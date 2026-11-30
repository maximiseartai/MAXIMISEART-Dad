"""Treści werdyktów pod dwiema pierwszymi liniami i ich HTML z renderera GitHuba dla testów szablonu werdyktu (ADR 0031).

``PRZECHODZA`` to treści w szablonie, ``ODMOWY`` treści poza nim z liczbami z linii ``Znaleziska:`` i fragmentem
przyczyny odmowy, ``PRZED_MECHANIZMEM`` i ``ODMOWY_PRZED_MECHANIZMEM`` to samo w wątku, w którym pole Mechanizm nie
obowiązuje, ``PRZED_RODZAJEM`` i ``ODMOWY_PRZED_RODZAJEM`` w wątku, w którym nie obowiązuje pole Rodzaj Drobnego
(``rodzaj_drobnego.applies``: Drobne bez pola przechodzi, a pole spoza listy nie), ``DEFEKT_RZADKIEGO_WEJSCIA`` to
wymyślone Drobne, które nazywa defekt na HEAD i obniża go rzadkością wejścia, ``WERDYKTY`` treści testów przepływu ``tools/scal_pr.py``, a ``PONOWNE`` treści werdyktu ponownego
przeglądu z punktem ``Ponowny przegląd:`` i bez niego. Wymagania bierzemy z docstringu
``szablon_werdyktu`` i ze skilla ``przeglad``: pola liczą się tylko poza blokami kodu, które wyznacza GitHub
(ogrodzone ``` i ~~~ oraz wcięte o cztery spacje), Dowód ma najwyżej 5 linii po najwyżej 300 znaków.

``werdykty_szablonu.json`` trzyma HTML każdej treści z ``gh api markdown`` (``mode=gfm``, ``context`` to ``REPO``),
a testy podają go zamiast GitHuba, więc biegną bez sieci. Po zmianie treści w tym pliku albo renderera GitHuba
odśwież plik (jedno wywołanie ``gh`` na treść, po kolei):

    .venv/bin/python tests/fixtures/werdykty_szablonu.py
"""

from __future__ import annotations

import functools
import json
from pathlib import Path
import subprocess

REPO = "maximiseartai/MAXIMISEART-Dad"
RENDERED = Path(__file__).with_name("werdykty_szablonu.json")
LINES = (
    "### W1. Odmowa gubi przyczynę.",
    "Gdzie: tools/scal_pr.py:149",
    "Dowód: tools/mutacje.py --plik tools/scal_pr.py: NIEWYKRYTA",
    "Korzeń: R-BEZ-TESTU - nowa gałąź bez testu zachowania.",
    "Szczebel: (c) - test zachowania łapie klasę.",
    "Mechanizm: test",
    "### D1. Nieaktualne zdanie.",
    "Gdzie: AGENTS.md:60",
    "Rodzaj: proza",
    "## Sprawdzone",
    "- szybko: SZYBKO OK",
)
HEADING, WHERE, EVIDENCE, ROOT, RUNG, MECHANISM, MINOR, MINOR_WHERE, MINOR_KIND, CHECKED, POINT = LINES
MAJOR_LINES = LINES[: LINES.index(MINOR)]
NEW_ROOT = "Korzeń: NOWY R-NOWY-KOD - opis kodu, którego nie ma na liście."
MINOR_LINES = (MINOR, MINOR_WHERE, MINOR_KIND)
END_LINES = (CHECKED, POINT)
QUOTE = "cytat z polem albo nagłówkiem w Dowodzie ujmij w blok kodu ```"


def _text(*lines: str) -> str:
    return "\n".join(lines)


def _replaced(old: str, *new: str) -> str:
    index = LINES.index(old)
    return _text(*LINES[:index], *new, *LINES[index + 1 :])


TEMPLATE = _text(*LINES)
MUTATION = '[{"nazwa": "odmowa bez przyczyny", "zmiany": [["tools/scal_pr.py", "    return reasons\\n", "    return []\\n"]]}]'


def _mutation(text: str = MUTATION, fence: str = "```", label: str = "W1 r1") -> tuple[str, ...]:
    return (f"### Mutacja {label}", fence, text, "```")


def _with_mutation(*block: str) -> str:
    return _replaced(CHECKED, *block, CHECKED)


MECHANIZMY = ("architektura", "refaktor", "lint", "test", "weryfikacja")
RODZAJE = ("mutacja", "proza", "koszt", "standard", "sprzed")
DEFEKT_RZADKIEGO_WEJSCIA = (
    "### D1. Zły port w adresie przekierowania kończy wysyłkę wyjątkiem zamiast braku odpowiedzi, a usługa takiego adresu nie wysyła.",
    "Gdzie: kod/przekierowanie.py:12",
)
IDIOMY = {
    "drugie-wystapienie": "Idiom: komentarz-w-src jak #1553 W1 r2",
    "ucieczka-reguly": "Idiom: os.name",
    "bez-reguly": "Idiom: bez reguły stan-kroku jak #1553 W2 r1",
    "bez-reguly-typ": "Idiom: bez reguły typ jak #1904 W1 r1",
    "bez-reguly-test-klasy": "Idiom: bez reguły test-klasy jak #1909 W2 r1",
}
PRZECHODZA = {
    "szablon": TEMPLATE,
    "nowy-kod-spoza-listy": _replaced(ROOT, NEW_ROOT),
    "szczebel-e": _replaced(RUNG, "Szczebel: (e) - punkt w „Co jest porażką”, bo (a)–(d) nie działają."),
    "dowod-5-linii": _replaced(EVIDENCE, "Dowód: tools/mutacje.py", *(f"linia {number}" for number in range(2, 6))),
    "dowod-pod-polem": _replaced(EVIDENCE, "Dowód:", "polecenie", "wynik"),
    "5-punktow-sprawdzone": _text(*LINES, *(f"- punkt {number}" for number in range(2, 6))),
    "punkty-gwiazdka-i-luzna-lista": _replaced(POINT, "* szybko: SZYBKO OK", "", "* diff przeczytany", "", "* sondy"),
    "cytat-pola-i-naglowka-w-bloku-kodu": _replaced(EVIDENCE, "Dowód: odmowa --werdykt:", "```", "    Korzeń: R-NIE-MA - cytat", "### W9. cytat", "```"),
    "cytat-pola-w-bloku-tyld": _replaced(EVIDENCE, "Dowód: grep:", "~~~text", "Gdzie: tools/x.py:3", "Szczebel: (a) - cytat", "~~~"),
    "cytat-pola-we-wcietym-bloku-kodu": _replaced(EVIDENCE, "Dowód: grep:", "", "    Gdzie: tools/x.py:3", "    Korzeń: R-NIE-MA - cytat", ""),
    "linia-dowodu-300-znakow-w-bloku-kodu": _replaced(EVIDENCE, "Dowód:", "```", "x" * 300, "```"),
    **{f"mechanizm-{name}": _replaced(MECHANISM, f"Mechanizm: {name}") for name in MECHANIZMY},
    **{f"rodzaj-{name}": _replaced(MINOR_KIND, f"Rodzaj: {name}") for name in RODZAJE},
    "mutacja-recenzenta": _with_mutation(*_mutation()),
    "rozstrzygniecie-szczebla": _text(*LINES, "- Mechanizm W1 r1: test - reguła ast-grep alarmuje w ponad 10% PR-ów."),
    "mutacja-recenzenta-dwoch-waznych-z-roznych-rund": _with_mutation(*_mutation(), *_mutation(label="W2 r1"), *_mutation(label="W1 r2")),
}
ODMOWY: dict[str, tuple[str, tuple[int, int], str]] = {
    "brak-pola-gdzie": (_replaced(WHERE), (1, 1), "W1: pola w kolejności Gdzie, Dowód, Korzeń, Szczebel, Mechanizm, a po nagłówku"),
    "puste-pole-gdzie": (_replaced(WHERE, "Gdzie:"), (1, 1), "W1: puste pole Gdzie"),
    "puste-pole-dowod": (_replaced(EVIDENCE, "Dowód:"), (1, 1), "W1: puste pole Dowód"),
    "drobne-z-pustym-gdzie": (_replaced(MINOR_WHERE, "Gdzie:"), (1, 1), "D1: puste pole Gdzie"),
    "dowod-przed-gdzie": (_text(HEADING, EVIDENCE, WHERE, *LINES[3:]), (1, 1), "W1: pola w kolejności Gdzie, Dowód, Korzeń, Szczebel, Mechanizm, a po nagłówku"),
    "szczebel-przed-korzeniem": (_text(*LINES[:3], RUNG, ROOT, *LINES[5:]), (1, 1), f"a po Dowodzie jest linia „{RUNG}” ({QUOTE})"),
    "wazne-bez-korzenia": (_replaced(ROOT), (1, 1), f"a po Dowodzie jest linia „{RUNG}”"),
    "wazne-bez-szczebla": (_replaced(RUNG), (1, 1), f"W1: linia „{MECHANISM}” to nie „Szczebel: (a) - zdanie”"),
    "wazne-bez-szczebla-i-mechanizmu": (_text(*LINES[:4], *MINOR_LINES, *END_LINES), (1, 1), "W1: pola w kolejności Gdzie, Dowód, Korzeń, Szczebel, Mechanizm, a po Korzeniu jest koniec"),
    "wazne-bez-mechanizmu": (_replaced(MECHANISM), (1, 1), "W1: pola w kolejności Gdzie, Dowód, Korzeń, Szczebel, Mechanizm, a po Szczeblu jest koniec"),
    "mechanizm-spoza-piramidy": (_replaced(MECHANISM, "Mechanizm: typ"), (1, 1), "W1: „Mechanizm: typ” to nie „Mechanizm: <architektura|refaktor|lint|test|weryfikacja>”"),
    "puste-pole-mechanizm": (_replaced(MECHANISM, "Mechanizm:"), (1, 1), "W1: „Mechanizm:” to nie „Mechanizm: <"),
    "mechanizm-ze-zdaniem": (_replaced(MECHANISM, "Mechanizm: lint - reguła ast-grep"), (1, 1), "W1: „Mechanizm: lint - reguła ast-grep” to nie"),
    "mechanizm-wielka-litera": (_replaced(MECHANISM, "Mechanizm: Lint"), (1, 1), "W1: „Mechanizm: Lint” to nie"),
    "dwa-mechanizmy": (_replaced(MECHANISM, "Mechanizm: lint", "Mechanizm: test"), (1, 1), "W1: po Mechanizmie nic, a jest linia „Mechanizm: test”"),
    "mechanizm-przed-szczeblem": (_text(*LINES[:4], MECHANISM, RUNG, *MINOR_LINES, *END_LINES), (1, 1), f"W1: linia „{MECHANISM}” to nie „Szczebel:"),
    "mechanizm-w-dowodzie": (_replaced(EVIDENCE, EVIDENCE, "Mechanizm: lint"), (1, 1), f"a po Dowodzie jest linia „Mechanizm: lint” ({QUOTE})"),
    "idiom-zamiast-mechanizmu": (_replaced(MECHANISM, "Idiom: os.name"), (1, 1), "W1: pole Idiom: zniknęło z szablonu, a po Szczeblu stoi „Mechanizm: <"),
    "idiom-po-mechanizmie": (_replaced(MECHANISM, MECHANISM, "Idiom: os.name"), (1, 1), "W1: po Mechanizmie nic, a jest linia „Idiom: os.name”"),
    "kod-spoza-listy": (_replaced(ROOT, "Korzeń: R-NIE-MA - kod spoza listy."), (1, 1), "W1: kod R-NIE-MA spoza listy"),
    "nowy-kod-z-listy": (_replaced(ROOT, "Korzeń: NOWY R-BEZ-TESTU - kod, który już jest."), (1, 1), "W1: NOWY R-BEZ-TESTU: ten kod jest już na liście"),
    "nowy-bez-opisu": (_replaced(ROOT, "Korzeń: NOWY R-NOWY-KOD -"), (1, 1), "W1: „Korzeń: NOWY R-NOWY-KOD -” to nie"),
    "nowy-bez-myslnika-i-opisu": (_replaced(ROOT, "Korzeń: NOWY R-NOWY-KOD"), (1, 1), "W1: „Korzeń: NOWY R-NOWY-KOD” to nie"),
    "nowy-kod-malymi-literami": (_replaced(ROOT, "Korzeń: NOWY r-nowy-kod - kod małymi literami."), (1, 1), "W1: „Korzeń: NOWY r-nowy-kod"),
    "nowy-kod-bez-r": (_replaced(ROOT, "Korzeń: NOWY NOWY-KOD - kod bez R-."), (1, 1), "W1: „Korzeń: NOWY NOWY-KOD"),
    "nowy-kod-z-podkresleniem": (_replaced(ROOT, "Korzeń: NOWY R-NOWY_KOD - kod z podkreśleniem."), (1, 1), "W1: „Korzeń: NOWY R-NOWY_KOD"),
    "korzen-bez-zdania": (_replaced(ROOT, "Korzeń: R-BEZ-TESTU"), (1, 1), "W1: „Korzeń: R-BEZ-TESTU”"),
    "szczebel-spoza-drabiny": (_replaced(RUNG, "Szczebel: (f) - poza drabiną."), (1, 1), "W1: linia „Szczebel: (f)"),
    "dowod-6-linii": (_replaced(EVIDENCE, "Dowód: tools/mutacje.py", *(f"linia {number}" for number in range(2, 7))), (1, 1), "W1: Dowód ma 6 linii"),
    "dowod-6-linii-z-blokiem-kodu": (_replaced(EVIDENCE, "Dowód: wynik:", "```", *(f"linia {number}" for number in range(2, 7)), "```"), (1, 1), "W1: Dowód ma 6 linii"),
    "linia-dowodu-301-znakow": (
        _replaced(EVIDENCE, "Dowód: " + "x" * 301),
        (1, 1),
        "W1: linia Dowodu ma 301 znaków, najwyżej 300; dłuższy dowód zapisz w pliku obok werdyktu i podaj w Dowodzie jego ścieżkę",
    ),
    "cytat-pola-bez-bloku-kodu": (_replaced(EVIDENCE, "Dowód: grep:", "Gdzie: tools/x.py:3"), (1, 1), f"a po Dowodzie jest linia „Gdzie: tools/x.py:3” ({QUOTE})"),
    "cytowany-korzen-bez-bloku-nie-nadpisuje-prawdziwego": (
        _replaced(EVIDENCE, "Dowód: odmowa:", "Korzeń: R-DRUGA-DROGA - cytat"),
        (1, 1),
        f"W1: linia „{ROOT}” to nie „Szczebel: (a) - zdanie”",
    ),
    "lista-w-dowodzie": (_replaced(EVIDENCE, "Dowód: wyniki:", "", "- wynik", ""), (1, 1), "W1: w Dowodzie tylko linie tekstu i bloki kodu, a jest punkt listy „wynik”"),
    "wiecej-waznych-niz-w-linii-znalezisk": (TEMPLATE, (0, 1), "w treści Ważne 1"),
    "mniej-drobnych-niz-w-linii-znalezisk": (_text(*MAJOR_LINES, *END_LINES), (1, 1), "w treści Ważne 1 i Drobne 0"),
    "wazne-po-drobnych": (_text(*MINOR_LINES, *MAJOR_LINES, *END_LINES), (1, 1), "W1: Ważne stoją przed Drobnymi"),
    "numer-nie-po-kolei": (_text(HEADING.replace("W1", "W2"), *LINES[1:]), (1, 1), "W2: to 1. Ważne"),
    "naglowek-czwartego-stopnia": (_text("#" + HEADING, *LINES[1:]), (1, 1), "blok <h4> „W1. Odmowa gubi przyczynę.”"),
    "drobne-z-drugim-polem": (_replaced(MINOR_WHERE, MINOR_WHERE, "Dowód: zdanie"), (1, 1), "D1: Drobne ma tylko pole Gdzie"),
    "drobne-bez-rodzaju": (_replaced(MINOR_KIND), (1, 1), "D1: po Gdzie linia „Rodzaj: <mutacja|proza|koszt|standard|sprzed>”, a jest koniec"),
    "drobne-rzadkie-wejscie-bez-rodzaju": (_text(*MAJOR_LINES, *DEFEKT_RZADKIEGO_WEJSCIA, *END_LINES), (1, 1), "nie ma rodzaju Drobnego: to Ważne, także gdy jego wejście jest rzadkie"),
    "drobne-rodzaj-rzadkie-wejscie": (_text(*MAJOR_LINES, *DEFEKT_RZADKIEGO_WEJSCIA, "Rodzaj: rzadkie wejście", *END_LINES), (1, 1), "D1: „Rodzaj: rzadkie wejście” to nie „Rodzaj: <mutacja|proza|koszt|standard|sprzed>”, a defekt"),
    "puste-pole-rodzaj": (_replaced(MINOR_KIND, "Rodzaj:"), (1, 1), "D1: „Rodzaj: ” to nie „Rodzaj: <"),
    "rodzaj-wielka-litera": (_replaced(MINOR_KIND, "Rodzaj: Mutacja"), (1, 1), "D1: „Rodzaj: Mutacja” to nie"),
    "rodzaj-przed-gdzie": (_text(*MAJOR_LINES, MINOR, MINOR_KIND, MINOR_WHERE, *END_LINES), (1, 1), "D1: po nagłówku jedna linia „Gdzie: <plik:linia>”, a jest linia „Rodzaj: proza”"),
    "dwa-rodzaje": (_replaced(MINOR_KIND, MINOR_KIND, "Rodzaj: koszt"), (1, 1), "D1: Drobne ma tylko pole Gdzie i pole Rodzaj, a jest linia „Rodzaj: koszt”"),
    "proza-poza-szablonem": (_text("Recenzent pisze prozą.", "", *LINES), (1, 1), "linia „Recenzent pisze prozą.” to nie nagłówek"),
    "bez-sprawdzone": (_text(*MAJOR_LINES, *MINOR_LINES), (1, 1), "brak „## Sprawdzone”"),
    "sprawdzone-bez-punktow": (_text(*MAJOR_LINES, *MINOR_LINES, CHECKED), (1, 1), "„## Sprawdzone” ma 0 punktów"),
    "sprawdzone-6-punktow": (_text(*LINES, *(f"- punkt {number}" for number in range(2, 7))), (1, 1), "„## Sprawdzone” ma 6 punktów"),
    "sprawdzone-pusty-punkt": (_text(*LINES, "-"), (1, 1), "po „## Sprawdzone” pusty punkt listy"),
    "sprawdzone-lista-w-liscie": (_text(*LINES, "  - podpunkt"), (1, 1), "po „## Sprawdzone” tylko punkty „- …”, a jest blok <ul>"),
    "proza-po-sprawdzone": (_text(*LINES, "", "Wszystko dobrze."), (1, 1), "a jest linia „Wszystko dobrze.”"),
    "cytat-po-sprawdzone": (_text(*LINES, "", "> cytat"), (1, 1), "a jest blok <blockquote> „cytat”"),
    "proza-po-szczeblu": (_replaced(RUNG, RUNG, "Dalsza proza."), (1, 1), "W1: pola w kolejności Gdzie, Dowód, Korzeń, Szczebel, Mechanizm, a po Szczeblu jest linia „Dalsza proza.”"),
    "proza-po-mechanizmie": (_replaced(MECHANISM, MECHANISM, "Dalsza proza."), (1, 1), "W1: po Mechanizmie nic, a jest linia „Dalsza proza.”"),
    "idiom-w-dowodzie": (_replaced(EVIDENCE, EVIDENCE, "Idiom: os.name"), (1, 1), f"a po Dowodzie jest linia „Idiom: os.name” ({QUOTE})"),
    "idiom-przed-szczeblem": (_replaced(RUNG, "Idiom: os.name", RUNG), (1, 1), "W1: linia „Idiom: os.name” to nie „Szczebel:"),
    "proza-zamiast-szczebla": (_replaced(RUNG, "Dalsza proza.", RUNG), (1, 1), "W1: linia „Dalsza proza.” to nie „Szczebel:"),
    "pass-z-waznym": (_text(*MAJOR_LINES, *END_LINES), (0, 0), "w treści Ważne 1"),
    "mutacja-z-nazwa-jezyka": (_with_mutation(*_mutation(fence="```json")), (1, 1), "Mutacja W1 r1: pod nagłówkiem tylko blok kodu ``` bez nazwy języka z JSON pliku mutacji, a jest blok <div>"),
    "mutacja-bez-bloku-kodu": (_with_mutation("### Mutacja W1 r1", MUTATION), (1, 1), "Mutacja W1 r1: pod nagłówkiem tylko blok kodu ``` bez nazwy języka z JSON pliku mutacji, a jest linia"),
    "mutacja-sam-naglowek": (_with_mutation("### Mutacja W1 r1"), (1, 1), "a jest koniec"),
    "mutacja-nie-json": (_with_mutation(*_mutation("[{nazwa: x}]")), (1, 1), "blok ### Mutacja W1 r1: to nie JSON"),
    "mutacja-pusta-lista": (_with_mutation(*_mutation("[]")), (1, 1), "blok ### Mutacja W1 r1: lista bez wpisu"),
    "mutacja-bez-zamiany": (_with_mutation(*_mutation('[{"nazwa": "x", "zmiany": [["a.py", "b"]]}]')), (1, 1), "blok ### Mutacja W1 r1: wpis 1 ma zły albo brakujący klucz 'zmiany'"),
    "mutacja-z-poleceniem": (
        _with_mutation(*_mutation('[{"nazwa": "x", "zmiany": [["a.py", "b", "c"]], "polecenie": ["-c", "pass"]}]')),
        (1, 1),
        "blok ### Mutacja W1 r1: wpis ma tylko klucze nazwa i zmiany, bo polecenie daje selektor strażnika (pytest <węzeł> albo mypy)",
    ),
    "mutacja-dwa-bloki-tego-samego-waznego": (_with_mutation(*_mutation(), *_mutation()), (1, 1), "Mutacja W1 r1: drugi blok tego Ważnego w werdykcie"),
    "mutacja-bez-rundy": (_with_mutation("### Mutacja W1", "```", MUTATION, "```"), (1, 1), "„### Mutacja W<n> r<k>”"),
    "rozstrzygniecie-szczebla-spoza-piramidy": (_text(*LINES, "- Mechanizm W1 r1: typ - typ zamyka klasę."), (1, 1), "punkt „Mechanizm W1 r1: typ - typ zamyka klasę.” to nie rozstrzygnięcie szczebla „Mechanizm W<n> r<runda>: <architektura|refaktor|lint|test|weryfikacja> - zdanie”"),
    "rozstrzygniecie-szczebla-bez-zdania": (_text(*LINES, "- Mechanizm W1 r1: test"), (1, 1), "punkt „Mechanizm W1 r1: test” to nie rozstrzygnięcie szczebla"),
    "rozstrzygniecie-szczebla-bez-rundy": (_text(*LINES, "- Mechanizm W1: test - reguła ast-grep alarmuje."), (1, 1), "punkt „Mechanizm W1: test - reguła ast-grep alarmuje.” to nie rozstrzygnięcie szczebla"),
}
PRZED_MECHANIZMEM = {
    "szablon-bez-mechanizmu": _replaced(MECHANISM),
    "szablon-z-mechanizmem": TEMPLATE,
    **{f"idiom-{name}": _replaced(MECHANISM, line) for name, line in IDIOMY.items()},
}
PRZED_RODZAJEM = {
    "drobne-bez-rodzaju": _replaced(MINOR_KIND),
    "drobne-z-rodzajem": TEMPLATE,
}
ODMOWY_PRZED_RODZAJEM: dict[str, tuple[str, tuple[int, int], str]] = {
    "rodzaj-rzadkie-wejscie": (_text(*MAJOR_LINES, *DEFEKT_RZADKIEGO_WEJSCIA, "Rodzaj: rzadkie wejście", *END_LINES), (1, 1), "D1: „Rodzaj: rzadkie wejście” to nie"),
}
ODMOWY_PRZED_MECHANIZMEM: dict[str, tuple[str, tuple[int, int], str]] = {
    "proza-po-idiomie": (_replaced(MECHANISM, "Idiom: os.name", "Dalsza proza."), (1, 1), "W1: po Szczeblu tylko pole Mechanizm: albo Idiom:, a jest linia „Dalsza proza.”"),
    "mechanizm-spoza-piramidy": (_replaced(MECHANISM, "Mechanizm: typ"), (1, 1), "W1: „Mechanizm: typ” to nie „Mechanizm: <"),
    "idiom-bez-reguly-z-klasa-spoza-listy": (_replaced(MECHANISM, "Idiom: bez reguły inna-klasa jak #1553 W1 r2"), (1, 1), "W1: „Idiom: bez reguły inna-klasa jak #1553 W1 r2” to nie „Idiom: <id> jak #N W<n> r<k>”"),
    "idiom-bez-reguly-bez-wczesniejszego-waznego": (_replaced(MECHANISM, "Idiom: bez reguły brak-testu"), (1, 1), "W1: „Idiom: bez reguły brak-testu” to nie"),
    "idiom-jak-bez-rundy": (_replaced(MECHANISM, "Idiom: komentarz-w-src jak #1553 W1"), (1, 1), "W1: „Idiom: komentarz-w-src jak #1553 W1” to nie"),
    "puste-pole-idiom": (_replaced(MECHANISM, "Idiom:"), (1, 1), "W1: „Idiom:” to nie"),
}
_MAJOR = (
    "### W1. Brak testu.",
    "Gdzie: kod/inne.py:1",
    "Dowód: tools/mutacje.py: NIEWYKRYTA",
    "Korzeń: R-BEZ-TESTU - gałąź bez testu.",
    "Szczebel: (c) - test zachowania.",
)
ROOTS_E2E = (
    "Korzeń: NOWY R-NOWY-KOD - opis kodu spoza listy.",
    "Korzeń: R-NOWY-KOD - kod dodany do listy przez HEAD.",
    "Korzeń: NOWY R-NOWY-KOD - opis kodu, który HEAD już dodał.",
    "Korzeń: R-NOWY-KOD - kod spoza listy.",
    "Korzeń: R-BEZ-TESTU - kod z listy.",
    "Korzeń: NOWY R-BEZ-TESTU - kod z listy.",
)
OTHER_WHERE = "Gdzie: kod/drugi.py:3"
OTHER_ROOT = "Korzeń: R-DRUGA-DROGA - druga droga do tego samego."
WERDYKTY = {
    "sprawdzone": _text("## Sprawdzone", "- diff"),
    "drobne": _text("### D1. Nazwa.", "Gdzie: kod/inne.py:1", "Rodzaj: mutacja", "## Sprawdzone", "- diff"),
    "drobne-bez-rodzaju": _text("### D1. Nazwa.", "Gdzie: kod/inne.py:1", "## Sprawdzone", "- diff"),
    "wazne": _text(*_MAJOR, "## Sprawdzone", "- diff"),
    "proza": "Wszystko dobrze, bez uwag.",
    # Blok mutacji dowodu ``pytest`` (``tests/test_na_scalonych_pr.py``): FAIL z blokiem, którego kotwicy nie ma na HEAD,
    # i późniejszy PASS z blokiem, który przywraca ``zakazane()``.
    "wazne-z-nieaktualna-mutacja": _text(
        *_MAJOR, "### Mutacja W1 r1", "```", '[{"nazwa": "inne z FAIL", "zmiany": [["kod/inne.py", "obiekt.inne()", "obiekt.zakazane()"]]}]', "```", "## Sprawdzone", "- diff"
    ),
    "pass-z-mutacja": _text(
        "### Mutacja W1 r1", "```", '[{"nazwa": "zakazane z FAIL", "zmiany": [["kod/inne.py", "obiekt.dozwolone()", "obiekt.zakazane()"]]}]', "```", "## Sprawdzone", "- diff"
    ),
    **{f"korzen-{index}": _text(*_MAJOR[:3], root, _MAJOR[4], "## Sprawdzone", "- diff") for index, root in enumerate(ROOTS_E2E)},
    "wazne-ten-sam-plik": _text(*_MAJOR[:3], OTHER_ROOT, _MAJOR[4], "## Sprawdzone", "- diff"),
    "wazne-ten-sam-kod": _text(_MAJOR[0], OTHER_WHERE, *_MAJOR[2:], "## Sprawdzone", "- diff"),
    "wazne-gdzie-indziej": _text(_MAJOR[0], OTHER_WHERE, _MAJOR[2], OTHER_ROOT, _MAJOR[4], "## Sprawdzone", "- diff"),
    "wazne-dwa-miejsca": _text(_MAJOR[0], f"{OTHER_WHERE}, kod/inne.py:9", _MAJOR[2], OTHER_ROOT, _MAJOR[4], "## Sprawdzone", "- diff"),
    "wazne-lint-i-architektura": _text(
        *LINES[: LINES.index(MECHANISM)], "Mechanizm: lint", "### W2. Druga droga obok właściciela.", WHERE, EVIDENCE, ROOT, RUNG, "Mechanizm: architektura", "## Sprawdzone", "- diff"
    ),
    "wazne-lint-i-architektura-z-nowym-kodem": _text(
        *LINES[: LINES.index(MECHANISM)], "Mechanizm: lint", "### W2. Druga droga obok właściciela.", WHERE, EVIDENCE, NEW_ROOT, RUNG, "Mechanizm: architektura", "## Sprawdzone", "- diff"
    ),
    "wazne-lint-z-nowym-kodem": _text(HEADING, WHERE, EVIDENCE, NEW_ROOT, RUNG, "Mechanizm: lint", "## Sprawdzone", "- diff"),
    "wazne-gdzie-indziej-drobne-tu": _text(_MAJOR[0], OTHER_WHERE, _MAJOR[2], OTHER_ROOT, _MAJOR[4], "### D1. Nazwa.", "Gdzie: kod/inne.py:1", "Rodzaj: mutacja", "## Sprawdzone", "- diff"),
}

# Treść werdyktu ponownego przeglądu tego samego HEAD i czy ma punkt „Ponowny przegląd: <zdanie>” w „## Sprawdzone”
# (``ponowny_przeglad``), punkt w bloku kodu Dowodu się nie liczy.
PONOWNE: dict[str, tuple[str, bool]] = {
    "z-punktem": (_text("## Sprawdzone", "- Ponowny przegląd: zlecenie kazało sprawdzić, czy pole Uwagi nie daje wycieku.", "- diff"), True),
    "punkt-z-gwiazdka": (_text("## Sprawdzone", "* diff", "* Ponowny przegląd: autor zakwestionował W1 bez pushu."), True),
    "bez-punktu": (WERDYKTY["sprawdzone"], False),
    "punkt-bez-zdania": (_text("## Sprawdzone", "- Ponowny przegląd:", "- diff"), False),
    "punkt-w-srodku-zdania": (_text("## Sprawdzone", "- diff, a Ponowny przegląd: zlecenie bez punktów."), False),
    "punkt-w-bloku-kodu-dowodu": (
        _text(*_MAJOR[:2], "Dowód: cytat:", "```", "Ponowny przegląd: cytat z innego werdyktu.", "```", *_MAJOR[3:], "## Sprawdzone", "- diff"),
        False,
    ),
    "wazne-z-punktem": (_text(*_MAJOR, "## Sprawdzone", "- Ponowny przegląd: zlecenie kazało sprawdzić, czy pole Uwagi nie daje wycieku."), True),
}


@functools.cache
def _saved() -> dict[str, str]:
    saved: dict[str, str] = json.loads(RENDERED.read_text(encoding="utf-8"))
    return saved


def rendered() -> dict[str, str]:
    return dict(_saved())


def html(text: str) -> str:
    return _saved()[text]


def bodies() -> list[str]:
    return [
        *PRZECHODZA.values(),
        *(text for text, _, _ in ODMOWY.values()),
        *PRZED_MECHANIZMEM.values(),
        *(text for text, _, _ in ODMOWY_PRZED_MECHANIZMEM.values()),
        *PRZED_RODZAJEM.values(),
        *(text for text, _, _ in ODMOWY_PRZED_RODZAJEM.values()),
        *WERDYKTY.values(),
        *(text for text, _ in PONOWNE.values()),
    ]


def _refresh() -> None:
    saved = {}
    for text in dict.fromkeys(bodies()):
        request = json.dumps({"text": text, "mode": "gfm", "context": REPO})
        saved[text] = subprocess.run(
            ["gh", "api", "markdown", "--input", "-"], input=request, capture_output=True, text=True, encoding="utf-8", check=True, timeout=60
        ).stdout
    RENDERED.write_text(json.dumps(saved, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"WERDYKTY OK | {len(saved)} treści w {RENDERED.name}")


if __name__ == "__main__":
    _refresh()
