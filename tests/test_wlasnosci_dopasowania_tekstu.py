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
from rozliczenia.engine import SettlementInputs, run_settlements
from rozliczenia.quantity_engine import Component, DeviceList, OrderContent, RuleResult, WithoutRule, evaluate
from rozliczenia.quantity_rules_file import DEFAULT_QUANTITY_RULES
from rozliczenia.activity_legend_file import DEFAULT_ACTIVITY_LEGEND
from rozliczenia.order_kind import OrderKind, order_kind
from rozliczenia.raw_orders import CellFacts, OrderColumns, Placement, RawBlock, RowFacts, plan_day, recognize
from rozliczenia.run_context import RunContext
from rozliczenia.same_address import AddressIndex
from tests.fixtures.formy_telefonu import MASKED, PHONE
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
    assume(client_data.guarded(client_data.empty_memory(), before + after, "własność").text == before + after)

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


CLIENT_ADDRESS = "ul. Źródlana Łąkowa 7/3"
HOUSE_NUMBERS = ("5", "21a", "14B/2", "71/3/2", "2,4,6", "8 i 10", "30-34", "21 m 3", "21 lok. 3")
OPENINGS = ("", " ", ",", "(", "„", ": ", "\n")
CLOSINGS = ("", " ", ",", ")", "”", ".", "\n")
_WITHOUT_POLISH_LETTERS = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")


def _client_streets() -> client_data.ForbiddenValues:
    forbidden = client_data.empty_memory()
    forbidden.remember_value(client_data.ForbiddenColumn.ADDRESS, CLIENT_ADDRESS)
    forbidden.remember_value(client_data.ForbiddenColumn.ADDRESS, GUARDED_ADDRESS)
    return forbidden


@st.composite
def _client_street(draw: st.DrawFn) -> str:
    words = ["Źródlana", "Łąkowa"] if draw(st.booleans()) else ["Łąkowa"]
    words[-1] = words[-1][:-1] + draw(st.sampled_from(("a", "ej", "ą", "y")))
    written = " ".join(draw(_mixed_case(word)) for word in words)
    return written.translate(_WITHOUT_POLISH_LETTERS) if draw(st.booleans()) else written


_MENTION = st.tuples(
    _client_street(), st.sampled_from(HOUSE_NUMBERS), st.text(FREE_TEXT, max_size=8), st.sampled_from(OPENINGS), st.sampled_from(CLOSINGS)
)


@PROPERTY
@given(st.lists(_MENTION, min_size=1, max_size=2), st.text(FREE_TEXT, max_size=8))
def test_ulica_z_adres_z_numerem_domu_w_dowolnym_miejscu_wolnego_tekstu_jest_zamaskowana_a_reszta_tekstu_zostaje(
    mentions: list[tuple[str, str, str, str, str]], tail: str
) -> None:
    written = expected = ""
    for street, number, before, opening, closing in mentions:
        assume(not (written + before)[-1:].isalnum() or (opening and not opening[-1].isalnum()))
        written += f"{before}{opening}{street} {number}{closing}"
        expected += f"{before}{opening}[ulica]{closing}"
    assume(not tail[:1].isalnum() or not written[-1:].isalnum())
    assume(all(not (closing == "" and (later + tail)[:1].isalnum()) for (*_, closing), later in zip(mentions, [m[2] + m[3] for m in mentions[1:]] + [""], strict=True)))

    wynik = client_data.guarded(_client_streets(), written + tail, "własność")

    assert wynik == client_data.Guarded(client_data.tool(expected + tail), ())


TEXT_PHONES = tuple((form.value, form.masked) for form in MASKED if isinstance(form.value, str))


@PROPERTY
@given(
    _client_street(),
    st.sampled_from(("", *HOUSE_NUMBERS)),
    st.sampled_from((" ", ", ", " - ", " i ", " m ")),
    st.sampled_from(TEXT_PHONES),
    st.text(FREE_TEXT, max_size=8),
    st.text(FREE_TEXT, max_size=8),
)
def test_telefon_po_ulicy_z_adres_z_numerem_domu_albo_bez_niego_jest_zamaskowany_w_calosci(
    street: str, number: str, separator: str, phone: tuple[str, str], before: str, after: str
) -> None:
    written, masked = phone
    assume(not before[-1:].isalnum() and not after[:1].isalnum())
    mention = f"{street} {number}" if number else street

    wynik = client_data.guarded(_client_streets(), f"{before}{mention}{separator}{written}{after}", "własność")

    assert wynik.text == f"{before}{'[ulica]' if number else street}{separator}{masked}{after}"


@PROPERTY
@given(st.text(LETTERS, min_size=3, max_size=8), st.sampled_from(HOUSE_NUMBERS), st.sampled_from(("", "Łąkowa", "Źródlana")))
def test_slowo_spoza_nazwy_ulicy_z_adres_i_nazwa_ulicy_w_dluzszym_slowie_wychodza_z_numerem_bez_zmian(
    word: str, number: str, glued: str
) -> None:
    assume(glued or not re.match(r"(?:z|ź)r(?:o|ó)dlan|(?:l|ł)(?:a|ą)kow", word, re.IGNORECASE))
    text = f"próba {word}{glued} {number} dalej"

    assert client_data.guarded(_client_streets(), text, "własność").text == text


@PROPERTY
@given(
    st.lists(
        st.one_of(
            st.text(FREE_TEXT, max_size=8),
            st.tuples(_client_street(), st.sampled_from(HOUSE_NUMBERS)).map(" ".join),
            st.sampled_from((*PHONES, *STREETS, *client_data.MASKS, GUARDED_ADDRESS, CLIENT_ADDRESS)),
        ),
        max_size=6,
    ),
    st.sampled_from(("", " ", "\n", ", ")),
)
def test_tekst_po_strazniku_przechodzi_go_drugi_raz_bez_zmian(pieces: list[str], separator: str) -> None:
    forbidden = _client_streets()
    once = client_data.guarded(forbidden, separator.join(pieces), "własność").text

    assert client_data.guarded(forbidden, once, "własność").text == once


@PROPERTY
@given(st.data(), _COUNTED_COMPONENTS, st.sampled_from(("inst15m", "rt2", "spawpg", "dzielnik1/2", "pz3m")))
def test_ulica_klienta_w_pamieci_nie_zmienia_regul_ilosci_legendy_ani_rodzaju_zlecenia_po_strazniku(
    data: st.DataObject, components: list[tuple[int, str]], code: str
) -> None:
    devices = data.draw(_written(components))
    street = data.draw(st.tuples(_client_street(), st.sampled_from(HOUSE_NUMBERS)).map(" ".join))
    completed = f"{code} {street} {code}"
    forbidden = _client_streets()

    guarded_devices = client_data.guarded(forbidden, devices, "własność").text
    guarded_completed = client_data.guarded(forbidden, completed, "własność").text

    assert _rules(guarded_devices) == _rules(devices)
    assert order_kind(guarded_devices) == order_kind(devices)
    assert DEFAULT_ACTIVITY_LEGEND.read(guarded_completed, fault=False) == DEFAULT_ACTIVITY_LEGEND.read(completed, fault=False)
