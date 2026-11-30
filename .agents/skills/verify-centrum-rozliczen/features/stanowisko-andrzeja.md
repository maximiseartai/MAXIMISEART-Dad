# Stanowisko Andrzeja

On Andrzej's laptop the same Centrum rozliczeń starts with the Stanowisko Andrzeja, which Maks writes once at the
installation (`config/stanowisko.txt`, ADR 0045), and without the Wzorce in `config/`. It opens on Uruchomienia with
only the card `Uporządkuj INTERMAX`: the menu has no other page, an address of a page outside his Zakres opens
Uruchomienia, and the page has no tab Historia of the Metryki. The window Ustawienia has only Foldery (the Rejestr
zleceń alone), Kopie INTERMAX, Zgłoszenia, Narzędzie (without the switch of the autostart), Wygląd and Historia.
No page shows a load failure, Centrum answers every read of his pages, and no page names the Stanowisko. Without the
file the computer has Dad's Stanowisko again, with every Function and the start on Okresy.

## Sub-features

Printed by `scripts/sub_features.py --feature stanowisko-andrzeja` from the drive's steps and checks; refresh the section with it.

- `start-bez-wzorcow`: Andrzej's Centrum starts without the Wzorce; it has no Uruchomienie from before its start; its Zakres has only Uporządkowanie and Kopie INTERMAX (…).
- `strona-startowa`: the menu has only Uruchomienia (…); no card of a process with a period; Uruchomienia have no tab Historia of the Metryki; …: the page names no Stanowisko.
- `adres-spoza-zakresu`: each address outside the Zakres opens Uruchomienia.
- `ustawienia`: the window has only the groups of Andrzej's sections (…); the window has only Andrzej's sections (…); Foldery has only the Rejestr zleceń; Narzędzie has no switch of the autostart; …: the page names no Stanowisko.
- `bez-bledow-ladowania`: no page shows a load failure; Centrum answered every read of Andrzej's pages (…).
- `powrot-taty`: Dad's Centrum has every Function (…); Dad's menu starts with Okresy (…).

## How to get to it (user POV)

Andrzej clicks the desktop shortcut „Centrum rozliczeń” that Maks installed with
`py -3 install_centrum_shortcut.py --stanowisko andrzej`; Dad's computer has no such file and nothing to do.

## Driving it with Playwright for Python

Run `.venv/bin/python .agents/skills/verify-centrum-rozliczen/scripts/run_centrum_verification.py --feature stanowisko-andrzeja`; the shared proof and the Windows form are in point 3 of [`README.md`](README.md).
Its proof adds `api/andrzej-zakres.json`, `api/andrzej-uruchomienie.json`, `api/tata-zakres.json`, `api/andrzej-start-server.txt` and `api/tata-start-server.txt`.

## Gotchas

- The Stanowisko is read once at the start, so the drive closes Centrum, writes the file and moves aside what
  Andrzej's new laptop does not have, the run's Wzorce from `config/` and Dad's Uruchomienia beside the Centrum log
  (the last one and the Logi Uruchomień), before it starts Centrum again, and restores them before Dad's start at the
  end; a run that fails in between leaves Andrzej's Stanowisko for the features after it.
- In every part of `all` a feature with an Uruchomienie drives before this one, and Uruchomienia open on the last
  Uruchomienie of the computer instead of the card `Uporządkuj INTERMAX`, so this feature driven alone does not show
  that it passes in CI.
- The drive sends nothing from Andrzej's Centrum, so it does not reach the skrzynka Zgłoszeń, where his cases carry
  the prefix `ANDRZEJ ` no page shows:
  `tests/test_centrum_zgloszenie.py::test_uwaga_ze_stanowiska_andrzeja_ma_w_skrzynce_prefiks_a_w_jego_powiadomieniach_tytul_bez_prefiksu`
  checks that the same Uwaga is titled `Nie działa przycisk` from Dad's Centrum and `ANDRZEJ Nie działa przycisk` from
  Andrzej's in the skrzynka, and that the Powiadomienia of both show it without the prefix;
  `tests/test_klucz_zgloszen.py::test_szukanie_po_linii_daje_tylko_issue_z_prefiksem_stanowiska_na_poczatku_tytulu`
  checks that the search for an issue by its line finds an issue whose title starts with the word `ANDRZEJ` and a
  space only from Andrzej's Stanowisko, and every other issue only from Dad's.
- A `config/stanowisko.txt` whose content is neither `tata` nor `andrzej` is not driven:
  `tests/test_centrum_launcher.py::test_nieznane_stanowisko_w_config_daje_komunikat_startu_zamiast_stanowiska_taty`
  checks that such a file (capital letters, two names, empty, not text) ends the start with exit `1`, the three-part
  message „Centrum rozliczeń nie wystartowało, bo nie rozpoznaje Stanowiska tego komputera.”, no opened tab and
  `kod=NIEZNANE_STANOWISKO` in the Centrum log.
- The installation step itself (`--stanowisko andrzej`, only the desktop shortcut) runs only on Windows:
  `tests/test_centrum_launcher.py::test_krok_instalacji_ze_stanowiskiem_andrzeja_zapisuje_je_i_daje_skrot_tylko_na_pulpicie_do_centrum_andrzeja`.
