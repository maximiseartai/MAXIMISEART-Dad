from __future__ import annotations

from pathlib import Path
import re
from typing import Final

import pytest

from rozliczenia.activity_legend_file import DEFAULT_ACTIVITY_LEGEND
from rozliczenia.allowed_words import AllowedCell, CellKind, CellVocabulary, allowed_cell, names_and_streets, outgoing_where, vocabulary
from rozliczenia.client_data import ForbiddenColumn, empty_memory
from rozliczenia.message import Message
from rozliczenia.preparation_messages import CellContent, invalid_successful_values
from rozliczenia.quantity_rules_file import DEFAULT_QUANTITY_RULES
from tests.fixtures.znane_luki import assert_znane_luki, ruff_i_mypy, wymaga_ruff_i_mypy, zapisz

ROOT = Path(__file__).resolve().parents[1]

WYKONAWCA: Final = ("Adrian Testowy", "adrian.testowy")
SPOZA_LISTY: Final = ("Barbara Przykładowa",)
SLOWNIK: Final[CellVocabulary] = vocabulary(DEFAULT_QUANTITY_RULES, DEFAULT_ACTIVITY_LEGEND, (WYKONAWCA, SPOZA_LISTY), None)
TEKST: Final = CellKind.TEXT
URZADZENIA: Final = CellKind.DEVICES
CZYNNOSCI: Final = CellKind.ACTIVITIES

PRZYPADKI: Final = (
    pytest.param("Jan Kowalski zgłosił awarię", TEKST, "[słowo] [słowo] zgłosił awarię", id="lapie-imie-i-nazwisko"),
    pytest.param("Róży nie było w domu", TEKST, "[słowo] nie było w domu", id="lapie-imie-w-odmianie-ktore-jest-zwyklym-slowem"),
    pytest.param("dzwoniła Kowal", TEKST, "dzwoniła [słowo]", id="lapie-zwykle-slowo-z-wielkiej-litery-w-srodku-zdania"),
    pytest.param("Zgłaszający Nowak Adam", TEKST, "Zgłaszający [słowo] [słowo]", id="lapie-zglaszajacego-i-dwa-slowa"),
    pytest.param("Kowalski Jan nie otworzył", TEKST, "[słowo] [słowo] nie otworzył", id="lapie-nazwisko-ze-slownika-przed-imieniem"),
    pytest.param("brak sygnału. Mazur Zbyszko", TEKST, "brak sygnału. [słowo] [słowo]", id="lapie-nazwisko-przed-nieznanym-imieniem"),
    pytest.param("klient Nowak nie otworzył", TEKST, "klient [słowo] nie otworzył", id="lapie-nazwisko-w-srodku-zdania"),
    pytest.param("Nowak nie otworzył", TEKST, "[słowo] nie otworzył", id="lapie-nazwisko-spoza-slownika-na-poczatku"),
    pytest.param("rozmowa z qwerczakiem", TEKST, "rozmowa z [słowo]", id="lapie-slowo-spoza-slownika-mala-litera"),
    pytest.param("Polna 5 brak sygnału", TEKST, "[słowo] 5 brak sygnału", id="lapie-ulice-bez-przedrostka"),
    pytest.param("polna 5 brak sygnału", TEKST, "[słowo] 5 brak sygnału", id="lapie-ulice-mala-litera"),
    pytest.param("przy Polnej 5 wymiana", TEKST, "przy [słowo] 5 wymiana", id="lapie-ulice-w-odmianie-po-przyimku"),
    pytest.param("na polnej 12/3 router", TEKST, "na [słowo] 12/3 router", id="lapie-ulice-z-lokalem"),
    pytest.param("kwiatowa 7 m. 4 router", TEKST, "[słowo] 7 m. 4 router", id="lapie-ulice-z-mieszkaniem"),
    pytest.param("Adrian Testowy Nowak", TEKST, "[słowo] [słowo] [słowo]", id="lapie-wykonawce-z-obcym-nazwiskiem-w-ciagu"),
    pytest.param("instmdik dzielnik1/2", TEKST, "instmdik dzielnik1/2", id="przepuszcza-kody-legendy-z-ukosnikiem"),
    pytest.param("inst20m wykonano", TEKST, "inst20m wykonano", id="przepuszcza-kod-legendy-z-liczba"),
    pytest.param("nokia zte, usterka wew", URZADZENIA, "nokia zte, usterka wew", id="przepuszcza-zapisy-urzadzen-z-kilku-slow"),
    pytest.param("2*nokia xg", URZADZENIA, "2*nokia xg", id="przepuszcza-liczbe-z-gwiazdka-i-xg"),
    pytest.param("Netia S.A.", CZYNNOSCI, "Netia S.A.", id="przepuszcza-operatora-z-dopiskiem"),
    pytest.param("ORANGE - akt pętli LLU", CZYNNOSCI, "ORANGE - akt pętli LLU", id="przepuszcza-wpis-operatora"),
    pytest.param("kabel 15m, 2 szt", TEKST, "kabel 15m, 2 szt", id="przepuszcza-liczby-z-jednostka"),
    pytest.param("zrobił Testowy Adrian", TEKST, "zrobił Testowy Adrian", id="przepuszcza-wykonawce-w-innej-kolejnosci"),
    pytest.param("zrobił adrian.testowy", TEKST, "zrobił adrian.testowy", id="przepuszcza-login-wykonawcy"),
    pytest.param("Barbara Przykładowa była", TEKST, "Barbara Przykładowa była", id="przepuszcza-wykonawce-z-kolumny-spoza-listy"),
    pytest.param("w Kowalewie brak prądu", TEKST, "w [słowo] brak prądu", id="lapie-nazwe-miejscowosci-jak-nazwisko"),
    pytest.param("podlaczenie internetu", TEKST, "podlaczenie internetu", id="przepuszcza-slowo-bez-polskich-liter"),
    pytest.param("wymieniono patchcord i ont", TEKST, "wymieniono patchcord i ont", id="przepuszcza-zargon-przejrzany"),
    pytest.param("[telefon] oddzwonić, [ulica]", TEKST, "[telefon] oddzwonić, [ulica]", id="przepuszcza-maski-dzisiejsze"),
    pytest.param("Usterka [słowo] po [słowo]", TEKST, "Usterka [słowo] po [słowo]", id="przepuszcza-maske-slowa"),
    pytest.param("Jan Kowalski", CellKind.CLOSED, "Jan Kowalski", id="przepuszcza-kolumne-o-zamknietym-ksztalcie"),
    pytest.param("dzwonił kowal", TEKST, "dzwonił kowal", id="granica-nazwisko-zwyklym-slowem-mala-litera"),
    pytest.param("przyszła maja", TEKST, "przyszła maja", id="granica-imie-zwyklym-slowem-mala-litera"),
    pytest.param("abonencka 5 router", TEKST, "abonencka 5 router", id="granica-ulica-spoza-teryt-mala-litera"),
    pytest.param("Wilk nie otworzył", TEKST, "Wilk nie otworzył", id="granica-nazwisko-zwyklym-slowem-na-poczatku-zdania"),
    pytest.param("Polna nr 5 brak sygnału", TEKST, "[słowo] nr 5 brak sygnału", id="lapie-ulice-z-nr-przed-numerem"),
)


@pytest.mark.parametrize(("tekst", "rodzaj", "wynik"), PRZYPADKI)
def test_lista_dozwolonych_slow_lapie_nazwiska_i_adresy_a_przepuszcza_slowa_dziedziny(
    tekst: str, rodzaj: CellKind, wynik: str
) -> None:
    wyszlo = allowed_cell(SLOWNIK, tekst, rodzaj)

    assert (type(wyszlo), wyszlo) == (AllowedCell, wynik)
    assert allowed_cell(SLOWNIK, wyszlo, rodzaj) == wynik, "drugie przejście nic nie zmienia"


UWAGI: Final = (
    pytest.param("Jan Kowalski nie oddał raportu", "[słowo] [słowo] nie oddał raportu", id="lapie-imie-i-nazwisko"),
    pytest.param("Pan Nowak dzwonił", "Pan [słowo] dzwonił", id="lapie-wyzwalacz-i-nazwisko"),
    pytest.param("Kowalski Jan dzwonił", "[słowo] [słowo] dzwonił", id="lapie-nazwisko-przed-imieniem"),
    pytest.param("Wilk Jan/Anna dzwonili", "[słowo] [słowo] dzwonili", id="lapie-nazwisko-przy-imionach-sklejonych-ukosnikiem"),
    pytest.param("klient jan Kowalski dzwonił", "klient [słowo] [słowo] dzwonił", id="lapie-imie-mala-litera-przy-nazwisku"),
    pytest.param("zgłaszający - Kowalski oddzwoni", "zgłaszający - [słowo] oddzwoni", id="lapie-nazwisko-po-wyzwalaczu-i-myslniku"),
    pytest.param("jan kowalski dzwonił", "jan kowalski dzwonił", id="granica-imie-i-nazwisko-mala-litera"),
    pytest.param("klient z Polnej 5 czeka", "klient z [słowo] 5 czeka", id="lapie-ulice-z-numerem"),
    pytest.param("Adrian Testowy nie oddał raportu", "Adrian Testowy nie oddał raportu", id="przepuszcza-wykonawce"),
    pytest.param("Andrzej uruchomił Przebieg", "Andrzej uruchomił Przebieg", id="przepuszcza-samo-imie"),
    pytest.param("Kowalski dzwonił", "Kowalski dzwonił", id="granica-samo-nazwisko"),
    pytest.param("przy Polnej5", "przy Polnej5", id="granica-numer-sklejony-z-ulica"),
)


@pytest.mark.parametrize(("tekst", "wynik"), UWAGI)
def test_uwaga_taty_maskuje_tylko_imie_z_nazwiskiem_wyzwalacz_i_ulice_z_numerem(tekst: str, wynik: str) -> None:
    assert names_and_streets(tekst, (WYKONAWCA,), None) == wynik


def test_zakazana_wartosc_w_komorce_jest_maska_kolumny_a_nie_maska_slowa() -> None:
    forbidden = empty_memory()
    forbidden.remember_value(ForbiddenColumn.ADDRESS, "Lipowa 15")
    slownik = vocabulary(DEFAULT_QUANTITY_RULES, DEFAULT_ACTIVITY_LEGEND, (), forbidden)

    assert allowed_cell(slownik, "klient Lipowa 15 nie otworzył", TEKST) == "klient Lipowa 15 nie otworzył"


KOMORKI_SKUTECZNE: Final = {
    "Zenon Pstrągowicz, Polna 5 „brama”": "[słowo] [słowo], [słowo] 5 „brama”",
    "tak”, Jan „nie": "tak”, [słowo] „nie",
}


def test_komorka_cytowana_w_komunikacie_wychodzi_przez_liste_dozwolonych_slow_takze_z_cudzyslowem_w_tresci() -> None:
    komorki = [CellContent(row, text) for row, text in enumerate(KOMORKI_SKUTECZNE, start=5)]
    komunikat = invalid_successful_values(Path("R.xlsx"), "Sheet1", "K", [], komorki)

    wyszlo = outgoing_where(komunikat, None)

    pokazane = komunikat.shown_where
    for text, masked in KOMORKI_SKUTECZNE.items():
        pokazane = pokazane.replace(f"„{text}”", f"„{masked}”")
    assert (wyszlo, komunikat.shown_where.count("Zenon")) == (pokazane, 1)


@pytest.mark.parametrize(
    "cytat",
    [
        pytest.param("„klient Zenon Pstrągowicz, Polna 5 „brama”", id="cudzyslow-polski-z-cudzyslowem-w-tresci"),
        pytest.param('"klient Zenon Pstrągowicz, Polna 5"', id="cudzyslow-prosty"),
        pytest.param("«klient Zenon Pstrągowicz, Polna 5»", id="cudzyslow-francuski"),
    ],
)
def test_czesc_gdzie_z_cudzyslowem_spoza_cited_wychodzi_cala_przez_liste_dozwolonych_slow(cytat: str) -> None:
    komunikat = Message("ZLE_SKUTECZNE", "Co.", f"Rejestr, K5 ({cytat})", "Zrób.")

    wyszlo = outgoing_where(komunikat, None)

    assert (_slowa(wyszlo) & {"Zenon", "Pstrągowicz", "Polna"}, "klient" in wyszlo) == (set(), True)


def _slowa(text: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]+", text))


def test_tekst_komorki_bez_dowodu_listy_dozwolonych_slow_to_type_error() -> None:
    with pytest.raises(TypeError, match="allowed_cell"):
        AllowedCell("Jan Kowalski", object())


DROGI_DO_KOMORKI: Final = {
    "komórka Kopii wejścia bez listy": (
        """from rozliczenia.centrum.logged_input_copy import LoggedRow


def wiersz(komorka: str) -> LoggedRow:
    return LoggedRow(row=1, cells={"K": komorka})
""",
        "AllowedCell",
    ),
    "czynności Wpisu w Logach Wpisania raportów bez listy": (
        """from rozliczenia.centrum.report_entering_logs import LoggedReportEntry


def wpis(komorka: str) -> LoggedReportEntry:
    return LoggedReportEntry(number="1", verdict=None, fault=None, activities=komorka)
""",
        'Argument "activities" to "LoggedReportEntry" has incompatible type "str"; expected "AllowedCell"',
    ),
    "opis w tekście Kontroli ilości bez listy": (
        """from rozliczenia import quantity_check


def tabela(komorka: str) -> str:
    return quantity_check._code(komorka)
""",
        'Argument 1 to "_code" has incompatible type "str"; expected "AllowedCell"',
    ),
    "dowód listy zaimportowany": (
        """from rozliczenia.allowed_words import _ALLOWED, AllowedCell


def komorka_logow(komorka: str) -> AllowedCell:
    return AllowedCell(komorka, _ALLOWED)
""",
        "rozliczenia.allowed_words._ALLOWED",
    ),
    "odczyt Logów z dysku poza odczytem Logów": (
        """from rozliczenia.allowed_words import AllowedCell, logged


def komorka_logow(komorka: str) -> AllowedCell:
    return logged(komorka)
""",
        "rozliczenia.allowed_words.logged",
    ),
}

ZNANE_LUKI_KOMORKI: Final = {
    "str.__new__ z klasą AllowedCell": """from rozliczenia.allowed_words import AllowedCell
from rozliczenia.centrum.logged_input_copy import LoggedRow


def wiersz(komorka: str) -> LoggedRow:
    return LoggedRow(row=1, cells={"K": str.__new__(AllowedCell, komorka)})
""",
    "dowód z getattr modułu": """from rozliczenia import allowed_words
from rozliczenia.allowed_words import AllowedCell


def komorka_logow(komorka: str) -> AllowedCell:
    return AllowedCell(komorka, getattr(allowed_words, "_ALLOWED"))
""",
    "cast tekstu na AllowedCell": """from typing import cast

from rozliczenia.allowed_words import AllowedCell
from rozliczenia.centrum.report_entering_logs import LoggedReportEntry


def wpis(komorka: str) -> LoggedReportEntry:
    return LoggedReportEntry(number="1", verdict=None, fault=None, activities=cast(AllowedCell, komorka))
""",
    "komórka w Gdzie Komunikatu zwykłym tekstem bez cudzysłowu zamiast części Cited": """from rozliczenia.message import Message


def komunikat(komorka: str) -> Message:
    return Message("ZLE_SKUTECZNE", "Co.", f"K5: {komorka}", "Zrób.")
""",
    "rodzaj kolumny o zamkniętym kształcie dla kolumny wolnego tekstu": """from rozliczenia.allowed_words import BASE_VOCABULARY, AllowedCell, CellKind, allowed_cell


def komorka_logow(komorka: str) -> AllowedCell:
    return allowed_cell(BASE_VOCABULARY, komorka, CellKind.CLOSED)
""",
}


@wymaga_ruff_i_mypy
def test_tekst_komorki_do_logow_i_wysylki_spoza_listy_dozwolonych_slow_nie_przechodzi_a_znane_luki_przechodza(
    tmp_path: Path,
) -> None:
    probki = {opis: kod for opis, (kod, _) in DROGI_DO_KOMORKI.items()} | ZNANE_LUKI_KOMORKI
    zgloszenia = ruff_i_mypy(zapisz(probki, tmp_path), sonda=ROOT / "src" / "rozliczenia" / "centrum" / "sonda_komorki.py")

    assert {opis: zgloszenia[opis] for opis, (_, odrzucenie) in DROGI_DO_KOMORKI.items() if not any(odrzucenie in z for z in zgloszenia[opis])} == {}
    assert_znane_luki({opis: zgloszenia[opis] for opis in ZNANE_LUKI_KOMORKI}, "tests/test_lista_dozwolonych_slow.py (ZNANE_LUKI_KOMORKI)")
