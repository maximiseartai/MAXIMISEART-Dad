"""Reguły, które dopasowują tekst z plików taty, jako własności Hypothesis: położenie, interpunkcja, wielkość liter.

Recenzje łapały reguły sprawdzone tylko w jednym położeniu tekstu: słowo wyłącznie na początku i nigdy z przecinkiem
zaraz po nim (#460, ``technicolor,`` z Rejestru), fraza ``akt int`` jako fragment (#473), warianty dopisku ``S.A.`` i
wielkość liter (#557). Reguła danych (ADR 0025) maskuje telefony, ulice i wartości ``ADRES`` w wolnym tekście taty. Tu każda reguła dostaje wygenerowany zapis tego samego zlecenia, a oczekiwanie pochodzi z
GLOSSARY.md, ADR 0012, 0018 i 0019 oraz docstringów: zwykle to wynik tej samej reguły dla zapisu kanonicznego.

Przykłady są deterministyczne (``derandomize=True``, bez bazy przykładów), więc każdy przebieg i CI sprawdzają te same.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
import re

import pytest
from hypothesis import assume, example, given, settings
from hypothesis import strategies as st

from rozliczenia import tool_files
from rozliczenia import client_data
from rozliczenia.activity_legend_file import DEFAULT_ACTIVITY_LEGEND
from rozliczenia.allowed_words import CellKind, allowed_cell, names_and_streets
from rozliczenia.engine import SettlementInputs, run_settlements
from rozliczenia.quantity_engine import Component, DeviceList, OrderContent, RuleResult, WithoutRule, evaluate
from rozliczenia.quantity_rules_file import DEFAULT_QUANTITY_RULES
from rozliczenia.order_kind import OrderKind
from rozliczenia.raw_orders import CellFacts, OrderColumns, Placement, RawBlock, RowFacts, plan_day, recognize
from rozliczenia.run_context import RunContext
from rozliczenia.same_address import AddressIndex
from tests.fixtures.formy_telefonu import MASKED, PHONE
from tests.fixtures.lista_slow import Z_WYDANIA
from atrapy.settlement import CellValue, make_fixture, worker_list, write_quantity_source

PROPERTY = settings(derandomize=True, database=None, deadline=None, max_examples=100)

# Zapisy składników URZĄDZENIA z instrukcji taty (spec #268) i z Listy Urządzeń z Wydania, w zapisie z Rejestru.
COMPONENTS = (
    "nokia",
    "nokia zte",
    "nokia getewayHomeBox",
    "technicolor",
    "gateway",
    "zyxel",
    "fut",
    "globo",
    "stb2",
    "wifi6extra",
    "usterka",
    "usterka hurt",
    "usterka wew",
    "gniazdo",
    "zmiana instalacji w lokalu abonenta",
    "instalacja ręczna",
    "wizja",
)
LETTERS = "abcdefghijklmnopqrstuvwyząćęłńóśźżABCDEFGHIJKLMNOPQRSTUVWYZĄĆĘŁŃÓŚŹŻ"
SEPARATORS = (" ", "  ", ",", ", ", " ,", ",,", " , ")
TUESDAY_MORNING = datetime(2026, 10, 27, 9)


def _rules(devices: str, activities: str = "") -> RuleResult:
    return evaluate(DEFAULT_QUANTITY_RULES, OrderContent.of("", devices, activities, TUESDAY_MORNING))


@st.composite
def _mixed_case(draw: st.DrawFn, text: str) -> str:
    upper = draw(st.integers(0, 2 ** len(text) - 1))
    return "".join(char.upper() if upper >> index & 1 else char.lower() for index, char in enumerate(text))


@st.composite
def _written(draw: st.DrawFn, components: Sequence[tuple[int, str]]) -> str:
    """URZĄDZENIA tak, jak mógł je zapisać technik: wielkość liter, przecinki i spacje, ``n*`` ze spacjami, ``xg``."""

    text = draw(st.sampled_from(("", " ", ",")))
    for count, name in components:
        if count > 1:
            text += f"{count}{draw(st.sampled_from(('', ' ')))}*{draw(st.sampled_from(('', ' ')))}"
        words = draw(_mixed_case(name)).split(" ")
        text += words[0] + "".join(draw(st.sampled_from(SEPARATORS)) + word for word in words[1:])
        text += draw(st.sampled_from(("", "", "xg", "XG", "Xg", " xg", ",XG")))
        text += draw(st.sampled_from(SEPARATORS))
    return text


def _canonical(components: Sequence[tuple[int, str]]) -> str:
    return " ".join(f"{count}*{name}" if count > 1 else name for count, name in components)


_COUNTED_COMPONENTS = st.lists(st.tuples(st.integers(1, 3), st.sampled_from(COMPONENTS)), min_size=1, max_size=4)


@PROPERTY
@given(st.data(), _COUNTED_COMPONENTS)
def test_reguly_ilosci_czytaja_urzadzenia_bez_wielkosci_liter_z_przecinkami_jak_spacjami_i_bez_doklejonego_xg(
    data: st.DataObject, components: list[tuple[int, str]]
) -> None:
    written = data.draw(_written(components))

    assert _rules(written) == _rules(_canonical(components))


@PROPERTY
@given(_COUNTED_COMPONENTS.flatmap(lambda components: st.tuples(st.just(components), st.permutations(components))))
def test_skladnik_urzadzen_daje_te_same_ilosci_uslug_w_kazdym_miejscu_urzadzen(
    orders: tuple[list[tuple[int, str]], list[tuple[int, str]]],
) -> None:
    components, reordered = orders

    assert _rules(_canonical(reordered)) == _rules(_canonical(components))


@PROPERTY
@given(st.data(), st.lists(st.sampled_from(COMPONENTS), min_size=1, max_size=4))
def test_skladnik_z_doklejonymi_literami_to_skladnik_ktorego_reguly_ilosci_nie_znaja(
    data: st.DataObject, components: list[str]
) -> None:
    glued = data.draw(st.integers(0, len(components) - 1))
    before = data.draw(st.text(LETTERS, max_size=3))
    after = data.draw(st.text(LETTERS, min_size=0 if before else 1, max_size=3))
    words = components[glued].split(" ")
    words[0] = before + words[0]
    words[-1] += after
    devices = " ".join([*components[:glued], " ".join(words), *components[glued + 1 :]])

    assert isinstance(_rules(devices), WithoutRule), devices


_UNKNOWN_WORD = st.text(LETTERS, max_size=4).map(lambda letters: "q" + letters)


def test_slowo_spoza_listy_urzadzen_w_tescie_podpowiedzi_zaczyna_sie_od_q_bo_zaden_zapis_z_wydania_tak_sie_nie_zaczyna() -> None:
    spellings = [spelling for component in DEFAULT_QUANTITY_RULES.devices.components for spelling in component.spellings]

    assert [spelling for spelling in spellings if spelling.casefold().startswith("q")] == []


def test_litery_doklejane_w_testach_regul_ilosci_nie_maja_x_bo_doklejone_xg_znika_z_urzadzen() -> None:
    assert "x" not in LETTERS.casefold()


@PROPERTY
@given(st.data(), st.lists(st.tuples(st.integers(1, 3), st.one_of(st.sampled_from(COMPONENTS), _UNKNOWN_WORD)), min_size=1, max_size=5))
def test_podpowiedz_listy_urzadzen_to_kolejne_nieznane_slowa_a_po_ich_dodaniu_lista_zna_kazde_slowo(
    data: st.DataObject, items: list[tuple[int, str]]
) -> None:
    written = data.draw(_written(items))
    expected: list[list[str]] = []
    for index, (count, name) in enumerate(items):
        if name.startswith("q"):
            if index and items[index - 1][1].startswith("q") and count == 1:
                expected[-1].append(name.casefold())
            else:
                expected.append([name.casefold()])
    devices = DEFAULT_QUANTITY_RULES.devices

    suggested = devices.unknown_spellings(written)
    extended = DeviceList((*devices.components, *(Component(f"podpowiedz-{index}", (spelling,)) for index, spelling in enumerate(dict.fromkeys(suggested)))))

    assert suggested == tuple(" ".join(run) for run in expected), written
    assert extended.unknown_spellings(written) == (), written


# Tekst CZYNNOŚCI bez ``k``, więc bez frazy ``akt int``.
WITHOUT_PHRASE = "abcdefghijlmnopqrstuvwxyzABCDEFGHIJLMNOPQRSTUVWXYZąćęłńóśźżĄĆĘŁŃÓŚŹŻ 0123456789,.;:-()/"


@PROPERTY
@given(
    st.data(),
    st.integers(1, 3),
    st.text(WITHOUT_PHRASE, max_size=8),
    st.text(WITHOUT_PHRASE, max_size=8),
)
def test_samo_nokia_z_akt_int_w_dowolnym_miejscu_czynnosci_daje_jedno_o_na_zlecenie(
    data: st.DataObject, pieces: int, before: str, after: str
) -> None:
    devices = data.draw(st.sampled_from((" ".join(["nokia"] * pieces), f"{pieces}*nokia", ", ".join(["NOKIA"] * pieces))))
    phrase = data.draw(_mixed_case("akt" + data.draw(st.sampled_from((" ", "  ", "   "))) + "int"))
    again = data.draw(st.sampled_from(("", " akt int", ",AKT INT")))

    with_phrase = _rules(devices, before + phrase + after + again)

    assert with_phrase.quantities.get("O") == 1, (devices, before + phrase + after + again)
    assert with_phrase == _rules(devices, "akt int")
    assert "O" not in _rules(devices, before + after).quantities


# Ilości tylko dla INEA (ADR 0018): kolumna → słowo w URZĄDZENIA. Oba słowa mają ``o``, a wypełnienie wiersza nie,
# więc wiersz zawiera słowo tylko wtedy, gdy test je wstawił.
INEA_ONLY = {"AP": "gniazdo", "AK": "technicolor"}
FILLER = "abcdefghijklmnpqrstuvwxyząćęłńśźż0123456789*"


@st.composite
def _inea_row(draw: st.DrawFn) -> tuple[dict[str, CellValue], set[str]]:
    """Wiersz danych z URZĄDZENIA (D), AP i AK oraz kolumnami, których słowo test wstawił do URZĄDZENIA."""

    pieces = draw(st.lists(st.text(FILLER, min_size=1, max_size=6), max_size=3))
    columns = {column for column in INEA_ONLY if draw(st.booleans())}
    for column in sorted(columns):
        word = draw(_mixed_case(INEA_ONLY[column]))
        pieces.append(draw(st.sampled_from(("", ",", "(", "2*", "a", "ż"))) + word + draw(st.sampled_from(("", ",", ".", ")", "y", "ów"))))
    ordered = draw(st.permutations(pieces))
    devices = "".join(piece + draw(st.sampled_from(("", " ", ", ", ","))) for piece in ordered)
    values: dict[str, CellValue] = {column: draw(st.sampled_from((None, 0, 1, 2))) for column in INEA_ONLY}
    return {"D": devices, **values}, columns


def test_ilosci_tylko_dla_inea_przy_slowie_w_dowolnym_miejscu_urzadzen_bez_wzgledu_na_wielkosc_liter_i_liczbe(
    tmp_path: Path,
) -> None:
    source_path, _, config_path = make_fixture(tmp_path)
    template_path = tmp_path / tool_files.WORKER_TEMPLATE.name

    @settings(PROPERTY, max_examples=12)
    @given(st.lists(_inea_row(), min_size=1, max_size=10))
    def cleared_cells_match_words(rows: list[tuple[dict[str, CellValue], set[str]]]) -> None:
        write_quantity_source(source_path, [cells for cells, _ in rows])

        preview = run_settlements(SettlementInputs(source_path, worker_list(), template_path, dry_run=True), RunContext())

        expected = {column: sum(1 for cells, words in rows if column in words and cells[column] is not None) for column in INEA_ONLY}
        assert {str(column): count for column, count in preview.inea_only_cleared.items()} == expected, [cells["D"] for cells, _ in rows]

    cleared_cells_match_words()


# Kolumny arkusza zleceń INTERMAX w testach rozpoznania: te, które czyta Kolor operatora i Wpis, oraz adres (w nim też
# miasto, którego te testy nie czytają) i numer.
COLUMNS = OrderColumns(
    first=1, date=2, worker=3, last=8, devices=4, activities=5, contract_number=6, address=7, city=7, number=8
)
# Nazwy operatorów z GLOSSARY.md (Kolor operatora, Wpis urządzenia i czynności INTERMAX) w zapisie z niego.
OPERATORS = ("TMOBILE", "T-Mobile", "ORANGE", "Netia", "INEA", "P4", "Plus", "VECTRA", "SYSTEMIA")
WHOLESALE_INSTALLATION = "Instalacja Hurt"
OTHER_OPERATOR = "OXYLION"
# GLOSSARY.md, Kolor operatora: kto ma w ``CZYNNOŚCI`` i ``NUMER UMOWY`` jasny niebieski każdego innego operatora.
LIGHT_BLUE_ACTIVITIES = {"P4", "Plus", "VECTRA", "SYSTEMIA"}
LIGHT_BLUE_CONTRACT_NUMBER = {*LIGHT_BLUE_ACTIVITIES, "Netia"}
# GLOSSARY.md, Wpis urządzenia i czynności INTERMAX: jedyny z ``OPERATORS`` bez Wpisu.
WITHOUT_ENTRY = {"INEA"}


def _placement(activities: str, devices: str) -> Placement:
    """Surowe zlecenie z ``CZYNNOŚCI`` i ``URZĄDZENIA`` z aplikacji na dole arkusza po rozpoznaniu i planie dnia."""

    values = {COLUMNS.date: datetime(2026, 10, 26, 9), COLUMNS.worker: "jan.nowak", COLUMNS.devices: devices, COLUMNS.activities: activities}
    row = RowFacts(30, {column: CellFacts(value, ("Arial", 10.0), False) for column, value in values.items()}, False)
    block = recognize([row], COLUMNS)
    assert isinstance(block, RawBlock), block
    return plan_day(block, [row], COLUMNS, date(2026, 10, 26)).placements[0]


@st.composite
def _spaced(draw: st.DrawFn, name: str) -> str:
    """``name`` w dowolnej wielkości liter ze spacjami i myślnikami między znakami."""

    letters = draw(_mixed_case(name))
    return letters[0] + "".join(draw(st.sampled_from(("", "", " ", "-", " - ", "  "))) + letter for letter in letters[1:])


# Każdy operator osobno: losowanie z listy nie trafiało na Netię (dwa różne Kolory) ani SYSTEMIA (recenzja #631),
# a wynik dla zapisu kanonicznego ma kotwicę w GLOSSARY, bo zepsuty operator psuje też ten wynik.
@pytest.mark.parametrize("name", OPERATORS)
@PROPERTY
@given(data=st.data())
def test_kolor_operatora_i_wpis_nie_zaleza_od_wielkosci_liter_spacji_myslnikow_ani_dopisku_sa(
    data: st.DataObject, name: str
) -> None:
    written = data.draw(_spaced(name))
    suffix = data.draw(st.sampled_from(("", "S.A.", "SA", "S.A", "S. A.")))
    if suffix:
        written += data.draw(st.sampled_from(("", " ", "-", " - ", "  "))) + data.draw(_mixed_case(suffix))
    written = data.draw(st.sampled_from(("", " ", "  "))) + written + data.draw(st.sampled_from(("", " ", "  ")))

    placed = _placement(written, data.draw(_spaced(WHOLESALE_INSTALLATION)))
    canonical = _placement(name, WHOLESALE_INSTALLATION)
    other = _placement(OTHER_OPERATOR, WHOLESALE_INSTALLATION).color

    assert placed.color == canonical.color, written
    assert (placed.color.activities == other.activities, placed.color.contract_number == other.contract_number) == (
        name in LIGHT_BLUE_ACTIVITIES,
        name in LIGHT_BLUE_CONTRACT_NUMBER,
    ), written
    if name in WITHOUT_ENTRY:
        assert placed.entry is None, written
    else:
        assert placed.entry is not None, written
        assert canonical.entry is not None
        assert (placed.entry.operator, placed.entry.devices) == (canonical.entry.operator, canonical.entry.devices)
        assert placed.entry.activities == written.strip() + canonical.entry.activities.removeprefix(name)


@PROPERTY
@given(st.sampled_from(OPERATORS), st.text(LETTERS, max_size=3), st.text(LETTERS, max_size=3))
@example("Netia", "", "SAT")
@example("Netia", "X", "SA")
def test_nazwa_operatora_z_doklejonymi_literami_to_inny_operator(name: str, before: str, after: str) -> None:
    assume(before or after)
    # Samo ``SA`` doklejone za nazwą (``NetiaSA``) to dopisek ``S.A.`` bez spacji, więc ten sam operator (decyzja Maksa
    # z 6.11.2026, GLOSSARY.md, Kolor operatora), co sprawdza ``test_netia_z_dopiskiem_sa_bez_spacji_to_netia``.
    assume(before or after.casefold() != "sa")
    other = _placement(OTHER_OPERATOR, WHOLESALE_INSTALLATION)

    placed = _placement(before + name + after, WHOLESALE_INSTALLATION)

    assert (placed.color, placed.entry) == (other.color, None), before + name + after


# Decyzja Maksa z 6.11.2026 (GLOSSARY.md, Kolor operatora): dopisek S.A. bez spacji przed nim to dalej Netia.
@pytest.mark.parametrize("written", ["NetiaSA", "NetiaS.A.", "netiasa", "NetiaS. A."])
def test_netia_z_dopiskiem_sa_bez_spacji_to_netia(written: str) -> None:
    placed, netia = _placement(written, WHOLESALE_INSTALLATION), _placement("Netia", WHOLESALE_INSTALLATION)

    assert placed.color == netia.color
    assert placed.entry is not None


# Miasto reguły tego samego adresu Historii adresu (hasło w GLOSSARY.md, decyzja Maksa z 18.11.2026): nazwa miasta to
# jego słowa przed myślnikiem dzielnicy (litery po obu stronach), kod pocztowy (cyfry po obu stronach myślnika) się nie
# liczy, a zapis z innym myślnikiem jest miastem nierozpoznanym; dwa miasta o różnych nazwach nigdy nie są jednym.
CITY_WORDS = st.text(alphabet="abcdefghijklmnoprstuwyząćęłńóśźżABCDEFGHIJKLMNOPRSTUWYZĄĆĘŁŃÓŚŹŻ", min_size=1, max_size=6)
CITY_NAMES = st.lists(CITY_WORDS, min_size=1, max_size=2).map(" ".join)
DISTRICT_DASHES = ("-", " - ", " -", "- ", "–", " — ")
POSTAL_CODES = st.builds(
    lambda first, second, before, after: f"{first:02d}{before}-{after}{second:03d}",
    st.integers(0, 99),
    st.integers(0, 999),
    st.sampled_from(("", " ")),
    st.sampled_from(("", " ")),
)
CODE_PREFIXES = ("", "PL-", "PL - ", "Woj - ", "Poczta - ", "-", "(")


@st.composite
def city_spellings(draw: st.DrawFn, name: str, any_dash: bool = False) -> str:
    """Zapis miasta ``name`` z Bazy albo INTERMAX: słowa nazwy, za nimi czasem dzielnica (jedna albo dwie, po
    myślniku, półpauzie albo pauzie, z odstępami albo bez), a kod pocztowy w granicy tych części, sklejony albo ze
    spacją, albo bez kodu. Z ``any_dash`` zapis bywa też nierozpoznany: myślnik przed nazwą, kod tuż przed myślnikiem
    dzielnicy (``Miastko11-111-Dzielnica``), przed kodem znak kraju albo słowo z myślnikiem (``PL - 11-111``)."""

    pieces = [(" " if index else "") + word for index, word in enumerate(name.split(" "))]
    if any_dash and draw(st.booleans()):
        pieces[0] = "-" + pieces[0]
    for _ in range(draw(st.integers(0, 2))):
        pieces.append(draw(st.sampled_from(DISTRICT_DASHES)) + draw(CITY_WORDS))
    if draw(st.booleans()):
        code = draw(POSTAL_CODES)
        if any_dash:
            code = draw(st.sampled_from(CODE_PREFIXES)) + code
        names = len(name.split(" "))
        at = draw(st.integers(0, len(pieces)) if any_dash else st.sampled_from((*range(names), len(pieces))))
        glue = draw(st.sampled_from(("", " "))) if any_dash or at == len(pieces) else " "
        pieces.insert(at, f"{glue if at else ''}{code}{glue if at < len(pieces) else ''}")
    return "".join(pieces)


@PROPERTY
@given(data=st.data(), name=CITY_NAMES)
def test_miasto_historii_adresu_to_nazwa_bez_kodu_pocztowego_i_dzielnicy(data: st.DataObject, name: str) -> None:
    other = data.draw(
        CITY_NAMES | CITY_NAMES.map(lambda tail: name + tail) | CITY_NAMES.map(lambda tail: f"{name} {tail}"),
        label="inne miasto, też z tym samym początkiem",
    )
    index = AddressIndex(
        [("LIPOWA 5", data.draw(city_spellings(name)), "to miasto"), ("LIPOWA 5", data.draw(city_spellings(other)), "inne")]
    )

    found = index.matching("UL. LIPOWA 5", name)

    assert "to miasto" in found
    assert ("inne" in found) == (other.casefold() == name.casefold())


@settings(PROPERTY, max_examples=2000)
@given(data=st.data(), name=CITY_NAMES, other=CITY_NAMES)
def test_dwa_rozne_miasta_historii_adresu_nie_trafiaja_przy_zadnym_zapisie(data: st.DataObject, name: str, other: str) -> None:
    assume(name.casefold() != other.casefold())
    index = AddressIndex([("LIPOWA 5", data.draw(city_spellings(other, any_dash=True)), "inne")])

    assert index.matching("UL. LIPOWA 5", data.draw(city_spellings(name, any_dash=True))) == ()


@pytest.mark.parametrize(
    ("base_city", "order_city", "same"),
    [
        ("11-111Miastko", "Miastko", True),
        ("Miastko–Dzielnica", "Miastko", True),
        ("(11 - 111) Miastko", "Miastko", True),
        ("Miastko 11-111 - Dzielnica", "Miastko", False),
        ("11 - 111 Miastko", "11 - 222 Inne Miasto", False),
        ("PL 11 - 111 Miastko", "PL 11 - 222 Inne Miasto", False),
        ("(11 - 111) Miastko", "(11 - 222) Inne", False),
        ("PL-11-111 Miastko", "PL-11-222 Inne", False),
        ("PL - 11-111 Miastko", "PL - 11-222 Inne Miasto", False),
        ("Woj - 11 111 Miastko", "Woj - 11 222 Inne", False),
        ("Poczta - 11-111 Miastko", "Poczta - 11-111 Inne", False),
        ("Miastko11-111-Dzielnica", "Miastko Dzielnica", False),
        ("-", "Miastko", False),
    ],
    ids=lambda value: str(value),
)
def test_miasto_historii_adresu_na_zapisach_z_przegladow_2112(base_city: str, order_city: str, same: bool) -> None:
    """Zapisy, na których rundy przeglądu #2112 znalazły dwa miasta wzięte za jedno albo jedno za dwa."""

    found = AddressIndex([("LIPOWA 5", base_city, "wiersz")]).matching("UL. LIPOWA 5", order_city)

    assert (found == ("wiersz",)) is same


# Reguła danych (ADR 0025, docstring ``client_data``): telefon w tekście z tabeli form telefonu, który strażnik maskuje w
# całości, wzmianka ulicy „ul.”, „os.”, „al.”, „pl.” z nazwą i numerem, wartość ADRES bez wielkości liter i z dowolnymi znakami
# spoza słów między jej słowami: odstępami, końcem linii i tym, czym producent zapisał komórkę (⏎, \| tabeli Markdown).
PHONES = tuple(form.value for form in MASKED if isinstance(form.value, str) and form.masked == PHONE)
STREETS = ("ul. Kwiatowa 5", "ul.Kwiatowa 5/3", "os. Tysiąclecia 12 m 4", "al. 3 Maja 5", "pl. Jana Pawła II 2a")
FREE_TEXT = "abcdefghijklmnopqrstuvwyząćęłńóśźżABCDEFGHIJKLMNOPQRSTUVWYZĄĆĘŁŃÓŚŹŻ .,;:()„”-"
GUARDED_ADDRESS = "Syntetyczna Rubinowa 7/3 Kraków"
BETWEEN_WORDS = (" ", "  ", "\n", " \t", "\r\n", "/", " / ", "-", "⏎", "\\|", "`` ", ", ")


@PROPERTY
@given(
    st.sampled_from(PHONES + STREETS),
    st.text(FREE_TEXT, max_size=12),
    st.sampled_from(("", " ", ",", "(", "„", ": ")),
    st.sampled_from(("", " ", ",", ")", "”", ".")),
    st.text(FREE_TEXT, max_size=12),
    st.data(),
)
def test_telefon_i_ulica_w_dowolnym_miejscu_wolnego_tekstu_sa_zamaskowane_a_reszta_tekstu_zostaje(
    sensitive: str, before: str, opening: str, closing: str, after: str, data: st.DataObject
) -> None:
    assume(not before[-1:].isalnum() or (opening and not opening[-1].isalnum()))
    written = data.draw(_mixed_case(sensitive)) if sensitive in STREETS else sensitive
    mask = "[ulica]" if sensitive in STREETS else "[telefon]"
    assume(not after[:1].isalnum() or (closing and not closing.isalnum()))
    assume(client_data.free_text(before + after) == before + after)

    wynik = client_data.guarded(client_data.empty_memory(), f"{before}{opening}{written}{closing}{after}", "własność")

    assert wynik == client_data.Guarded(client_data.tool(f"{before}{opening}{mask}{closing}{after}"), ())


@PROPERTY
@given(st.text(FREE_TEXT, max_size=12), st.data())
def test_wartosc_adresu_przeczytana_z_pliku_jest_zamaskowana_w_kazdym_zapisie_z_uwaga_bez_wartosci(
    before: str, data: st.DataObject
) -> None:
    forbidden = client_data.empty_memory()
    forbidden.remember_value(client_data.ForbiddenColumn.ADDRESS, f"  {GUARDED_ADDRESS} ")
    words = re.findall(r"\w+", GUARDED_ADDRESS)
    written = "".join(
        data.draw(_mixed_case(word)) + (data.draw(st.sampled_from(BETWEEN_WORDS)) if index < len(words) - 1 else "")
        for index, word in enumerate(words)
    )
    assume(not before[-1:].isalnum())

    wynik = client_data.guarded(forbidden, f"{before}{written}, dalej", "komórka L6")

    assert wynik == client_data.Guarded(
        client_data.tool(f"{before}[adres], dalej"), ("Reguła danych: zamaskowano wartość kolumny ADRES w: komórka L6.",)
    )
    assert client_data.guarded(forbidden, f"{before}{written}ów", "komórka L6").notes == (), "dłuższe słowo to inny tekst"


# Rodzaje zleceń z GLOSSARY.md (Kolor operatora, Wpis urządzenia i czynności INTERMAX) w zapisie z niego.
ORDER_KINDS = ("Usterka", "Usterka hurt", "Instalacja Hurt")


@pytest.mark.parametrize("kind", ORDER_KINDS)
@PROPERTY
@given(data=st.data())
def test_rodzaj_zlecenia_z_urzadzen_zapamietany_jako_adres_zostaje_w_tekscie_a_adres_obok_jest_zamaskowany(
    data: st.DataObject, kind: str
) -> None:
    # ADR 0025: wiersz w obu położeniach daje pamięci URZĄDZENIA jako ADRES i NUMER UMOWY; zapis, który Planowanie
    # czyta jako rodzaj, nie wskazuje klienta, a cała wartość adresu z tym słowem dalej nim jest.
    written = data.draw(_spaced(kind))
    assert _placement("Netia", written).order.kind is not OrderKind.OTHER, "Planowanie czyta ten zapis jako rodzaj"
    forbidden = client_data.empty_memory()
    for column in client_data.ForbiddenColumn:
        forbidden.remember_value(column, written)
    forbidden.remember_value(client_data.ForbiddenColumn.ADDRESS, GUARDED_ADDRESS)
    forbidden.remember_value(client_data.ForbiddenColumn.ADDRESS, f"{kind} {GUARDED_ADDRESS}")

    wynik = client_data.guarded(forbidden, f"{written}, dalej {GUARDED_ADDRESS}; {kind} {GUARDED_ADDRESS}", "komórka D7")

    assert wynik == client_data.Guarded(
        client_data.tool(f"{written}, dalej [adres]; [adres]"), ("Reguła danych: zamaskowano wartość kolumny ADRES w: komórka D7.",)
    )


FOREIGN_WORDS = st.text("bcdfghjklmnprstwzćńśźżBCDFGHJKLMNPRSTWZĆŃŚŹŻ", min_size=3, max_size=7).map(lambda letters: "q" + letters)
GLUE = ("", " ", ",", ", ", "(", ")", "„", "”", ": ", ".", "-", "/", "\n")
HOSTS = ("", "wymiana routera", "kabel 15m", "Netia S.A.", "nokia zte", "instmdik", "2*nokia xg")


@PROPERTY
@given(FOREIGN_WORDS, st.sampled_from(HOSTS), st.sampled_from(GLUE), st.sampled_from(GLUE), st.data())
def test_slowo_spoza_listy_nie_wychodzi_w_zadnym_miejscu_komorki_doklejone_ani_w_dluzszym_slowie(
    word: str, host: str, before: str, after: str, data: st.DataObject
) -> None:
    written = data.draw(_mixed_case(word))
    longer = data.draw(st.sampled_from(("", "router", "ont")))
    placed = data.draw(st.sampled_from((f"{host}{before}{written}{after}", f"{written}{after}{before}{host}")))
    text = placed.replace(written, data.draw(st.sampled_from((written, longer + written, written + longer))))
    kind = data.draw(st.sampled_from(tuple(kind for kind in CellKind if kind is not CellKind.CLOSED)))

    wynik = allowed_cell(Z_WYDANIA, text, kind)

    assert word.casefold() not in wynik.casefold(), (text, kind)
    assert allowed_cell(Z_WYDANIA, wynik, kind) == wynik, "drugie przejście nic nie zmienia"


@st.composite
def _devices(draw: st.DrawFn) -> str:
    parts = draw(st.lists(st.one_of(st.sampled_from(COMPONENTS), FOREIGN_WORDS), min_size=1, max_size=4))
    written = [
        draw(st.sampled_from(("", "", "2*", "3 * "))) + draw(_mixed_case(part)) + draw(st.sampled_from(("", "", "xg", " xg")))
        for part in parts
    ]
    return "".join(part + draw(st.sampled_from(SEPARATORS)) for part in written).strip(" ,")


@st.composite
def _activities(draw: st.DrawFn) -> str:
    operator = draw(_spaced(draw(st.sampled_from(OPERATORS))))
    suffix = draw(st.sampled_from(("", " S.A.", " - akt int", " - akt pętli LLU")))
    foreign = draw(st.lists(FOREIGN_WORDS, max_size=2))
    return " ".join((operator + suffix, *foreign))


@st.composite
def _description(draw: st.DrawFn) -> str:
    words = draw(
        st.lists(st.one_of(st.sampled_from(("instmdik", "inst20m", "dzielnik1/2", "rt2", "wymiana", "Router")), FOREIGN_WORDS), max_size=5)
    )
    return " ".join(words)


@PROPERTY
@given(_devices(), _activities(), _description())
def test_maska_wolnego_tekstu_nie_zmienia_ilosci_koloru_operatora_wpisu_rodzaju_zlecenia_ani_kodow_czynnosci(
    devices: str, activities: str, description: str
) -> None:
    masked_devices = allowed_cell(Z_WYDANIA, devices, CellKind.DEVICES)
    masked_activities = allowed_cell(Z_WYDANIA, activities, CellKind.ACTIVITIES)
    masked_description = allowed_cell(Z_WYDANIA, description, CellKind.TEXT)
    before, after = _placement(activities, devices), _placement(masked_activities, masked_devices)

    assert _rules(masked_devices, masked_activities) == _rules(devices, activities), (devices, activities)
    assert (after.color, after.order.kind, after.entry is None) == (before.color, before.order.kind, before.entry is None)
    if before.entry is not None and after.entry is not None:
        assert (after.entry.operator, after.entry.devices) == (before.entry.operator, before.entry.devices)
    assert DEFAULT_ACTIVITY_LEGEND.read(masked_description, fault=False) == DEFAULT_ACTIVITY_LEGEND.read(description, fault=False)


FIRST_NAMES = ("Jan", "Anna", "Piotr", "Marek", "Ewa", "Róża", "Kamil", "Zenon")
SURNAMES = ("Kowalski", "Mazur", "Wilk", "Król", "Zając", "Sikora", "Nowak", "Kowal", "Kowalska-Nowak", "Pstrągowicz")
TRIGGER_FORMS = (
    "zgłaszający", "zgłaszającego", "zgłaszającemu", "zgłaszającym", "zgłaszająca", "zgłaszającej", "zgłaszającą",
    "zgłaszające", "zgłaszających", "zgłaszającymi", "pan", "pana", "panu", "panem", "panie", "panowie", "panów",
    "panom", "panami", "panach", "pani", "panią", "pań", "paniom", "paniami", "paniach", "p.",
)
TRIGGERS = st.tuples(
    st.sampled_from(TRIGGER_FORMS), st.booleans(), st.sampled_from((str.lower, str.capitalize, str.upper))
).map(lambda drawn: drawn[2](drawn[0].translate(str.maketrans("ąćęłńóśźż", "acelnoszz")) if drawn[1] else drawn[0]))
PERSON_BEFORE = ("", "brak sygnału. ", "klient ", "rozmowa: ", "wymiana routera, ", "Opis: ")
PERSON_AFTER = ("", " nie otworzył", ", oddzwoni", ".", ")", " - brak klienta")
PERSON_BETWEEN = st.text(st.characters(exclude_categories=("L", "N", "M", "Cs")), min_size=1, max_size=4)
NAMES = st.sampled_from(FIRST_NAMES)
INITIALS = st.one_of(
    st.sampled_from("ABCDEFGHIJKLMNOPRSTUWZŁŚŻ").map(lambda letter: f"{letter}."),
    st.sampled_from("BCDEFGHJKLMNPRSTŁŚŻ"),
)
JOINED_NAMES = st.tuples(NAMES, st.one_of(NAMES, st.sampled_from(SURNAMES))).map("/".join)


def _words(text: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]+", text))


@st.composite
def _person(draw: st.DrawFn, first_names: st.SearchStrategy[str]) -> tuple[str, str, str]:
    first, surname = draw(first_names), draw(st.sampled_from(SURNAMES))
    between = draw(PERSON_BETWEEN)
    written = f"{surname}{between}{first}" if draw(st.booleans()) else f"{first}{between}{surname}"
    return draw(st.sampled_from(PERSON_BEFORE)) + written + draw(st.sampled_from(PERSON_AFTER)), first, surname


@PROPERTY
@given(_person(st.one_of(NAMES, INITIALS, JOINED_NAMES, FOREIGN_WORDS.map(str.capitalize))))
@example(("Kowalski / Jan nie otworzył", "Jan", "Kowalski"))
@example(("Kowalski, Jan", "Jan", "Kowalski"))
@example(("Kowalski J.", "J.", "Kowalski"))
@example(("Kowalski J nie otworzył", "J", "Kowalski"))
@example(("Mazur A oddzwoni", "A", "Mazur"))
@example(("Kowalski\tJan", "Jan", "Kowalski"))
@example(("Wilk Jan/Anna", "Jan/Anna", "Wilk"))
def test_imie_z_nazwiskiem_w_kazdej_kolejnosci_i_miejscu_komorki_nie_wychodzi(person: tuple[str, str, str]) -> None:
    written, first, surname = person

    wynik = allowed_cell(Z_WYDANIA, written, CellKind.TEXT)

    assert _words(wynik) & (_words(first) | _words(surname)) == set(), written


@PROPERTY
@given(_person(st.one_of(NAMES, INITIALS, JOINED_NAMES)))
@example(("klient Jan / Kowalski oddzwoni", "Jan", "Kowalski"))
@example(("Kowalski, Jan", "Jan", "Kowalski"))
@example(("Wilk\tJan nie otworzył", "Jan", "Wilk"))
@example(("Kowalska-Nowak/Jan nie otworzyła", "Jan", "Kowalska-Nowak"))
@example(("klient Jan/Kowalski dzwonił", "Jan", "Kowalski"))
@example(("J Pstrągowicz", "J", "Pstrągowicz"))
@example(("Kowalski W dzwonił", "W", "Kowalski"))
def test_imie_z_nazwiskiem_w_kazdej_kolejnosci_i_miejscu_uwagi_taty_nie_wychodzi(person: tuple[str, str, str]) -> None:
    written, first, surname = person

    wynik = names_and_streets(written, (), None)

    assert _words(wynik) & (_words(first) | _words(surname)) == set(), written


@PROPERTY
@given(
    TRIGGERS,
    PERSON_BETWEEN,
    st.one_of(st.sampled_from(SURNAMES), FOREIGN_WORDS.map(str.capitalize)),
    st.sampled_from(PERSON_BEFORE),
    st.sampled_from(PERSON_AFTER),
)
@example("zgłaszający", " - ", "Kowalski", "", " oddzwoni")
@example("zgłaszającym", " ", "Kowalskim", "rozmowa ze ", "")
@example("zglaszajacego", " ", "Mazura", "", "")
@example("pani", ", ", "Mazur", "", "")
def test_nazwisko_po_wyzwalaczu_nie_wychodzi_z_komorki_ani_z_uwagi_taty(
    trigger: str, between: str, surname: str, before: str, after: str
) -> None:
    written = f"{before}{trigger}{between}{surname}{after}"

    for wynik in (allowed_cell(Z_WYDANIA, written, CellKind.TEXT), names_and_streets(written, (), None)):
        assert _words(wynik) & _words(surname) == set(), written


STREET_WORDS = ("Polna", "Polnej", "Kwiatowa", "Kwiatowej", "Lipowa", "Słonecznej", "Mickiewicza", "Leśna", "polna", "kwiatowej")
HOUSE_NUMBERS = ("5", "12/3", "7a", "5 m. 3", "104", "2b/14")
STREET_BEFORE = ("", "przy ", "klient z ", "adres: ", "wymiana routera, na ", "Opis: ")
STREET_AFTER = ("", " brak sygnału", ", oddzwoni", ".", " - klient nieobecny")


@PROPERTY
@given(
    st.sampled_from(STREET_WORDS),
    st.sampled_from(("", "nr ", "nr. ", "numer ")),
    st.sampled_from(HOUSE_NUMBERS),
    st.sampled_from((" ", "  ", "\t")),
    st.sampled_from(STREET_BEFORE),
    st.sampled_from(STREET_AFTER),
)
@example("Polna", "nr ", "5", " ", "", " brak sygnału")
def test_slowo_nazwy_ulicy_przed_numerem_domu_nie_wychodzi_z_komorki_ani_z_uwagi_taty(
    street: str, connector: str, number: str, gap: str, before: str, after: str
) -> None:
    written = f"{before}{street}{gap}{connector}{number}{after}"

    for wynik in (allowed_cell(Z_WYDANIA, written, CellKind.TEXT), names_and_streets(written, (), None)):
        assert street not in _words(wynik), written
