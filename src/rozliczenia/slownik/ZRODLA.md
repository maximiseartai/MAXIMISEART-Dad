# Źródła słownika listy dozwolonych słów

Pliki tego folderu zapisuje `tools/slownik_reguly_danych.py` ze źródeł publicznych poniżej, a czyta je
`rozliczenia.lexicon` (ADR 0025). Nie zmieniaj ich ręcznie. Wyjątek to `zargon.txt`: słowa żargonu z plików
taty, które przeszły filtr imion, nazwisk, ulic, miejscowości i Wykonawców i które przejrzał koordynator na
zgodę Maksa (12.12.2026).

| Źródło | Stan | Adres | Licencja | Zmiana | SHA-256 źródła |
|---|---|---|---|---|---|
| `pl_PL.dic` | słownik sjp.pl z 2026-05-11 | https://raw.githubusercontent.com/LibreOffice/dictionaries/c78220a23be17268eb08040fdeb5f817776d520c/pl_PL/pl_PL.dic | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (sjp.pl udostępnia go też na GPL 2, LGPL 2.1, MPL 1.1 i Apache 2.0) | wpisy pisane małą literą i wpisy imion z PESEL, z afiksów tylko PFX i SFX, UTF-8, xz | `c0848440599eb88e5aca500418d5f389e562ec2c157b63dbe39d354658ffba49` |
| `pl_PL.aff` | słownik sjp.pl z 2026-05-11 | https://raw.githubusercontent.com/LibreOffice/dictionaries/c78220a23be17268eb08040fdeb5f817776d520c/pl_PL/pl_PL.aff | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (sjp.pl udostępnia go też na GPL 2, LGPL 2.1, MPL 1.1 i Apache 2.0) | wpisy pisane małą literą i wpisy imion z PESEL, z afiksów tylko PFX i SFX, UTF-8, xz | `82973651651aa930335c865b339b98db376ca3dbf3a661b70b9eeb71fdf41dca` |
| `imiona-m.xlsx` | rejestr PESEL, stan na 2026-01-20 | https://api.dane.gov.pl/resources/1159669,lista-imion-meskich-w-rejestrze-pesel-stan-na-20012026-imie-pierwsze/file | CC0 1.0 | imiona pierwsze męskie i żeńskie razem, co najmniej 50 osób i 3 litery | `b9faca8309390781d61475f868dbfe2e5afe6a15a1f15cec529c911a855a58b4` |
| `imiona-k.xlsx` | rejestr PESEL, stan na 2026-01-20 | https://api.dane.gov.pl/resources/1159670,lista-imion-zenskich-w-rejestrze-pesel-stan-na-20012026-imie-pierwsze/file | CC0 1.0 | imiona pierwsze męskie i żeńskie razem, co najmniej 50 osób i 3 litery | `00a7b8f202ea8af7684aff21da1ff47c7a2e935fd12df3b99583303b7d441eea` |
| `ULIC_Urzedowy_2026-12-09.csv` | katalog ULIC (urzędowy) rejestru TERYT GUS, stan na 2026-12-09 | https://eteryt.stat.gov.pl/eTeryt/rejestr_teryt/udostepnianie_danych/baza_teryt/uzytkownicy_indywidualni/pobieranie/pliki_pelne.aspx | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (dane.gov.pl, zbiór 747); źródło: Główny Urząd Statystyczny | słowa nazw ulic (NAZWA_1 i NAZWA_2), co najmniej 3 znaki, bez samych cyfr, małą literą, xz | `2d2caee9c534120fa3932373baf0b5ffa80d37fa4680f4d13d9bc4b172481643` |

| Plik | Bajty | SHA-256 |
|---|---|---|
| `sjp-tematy.xz` | 868600 | `f9bdb5c66c85e543ffb867c0595f9e8624af37b7b36f469097fb73a9bc10700c` |
| `sjp-afiksy.xz` | 23956 | `a866f4fac07cad1122403db22cd13b7c5f6d38694f283b8d584d2a3842192ceb` |
| `pesel-imiona.xz` | 12672 | `9fa37921d8f5017afb47c6627af3a2ff2ed079f3a1a33395bdeb61b0f7c674bd` |
| `teryt-ulice.xz` | 95508 | `3f39ba20872b15e2eda5fa086dbd9fda51ffb003027c5f080b33d2848f7241e1` |
