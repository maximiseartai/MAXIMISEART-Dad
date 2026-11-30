from __future__ import annotations

from stan_pr import Pull
import stawka_przegladu
import werdykt_pr

ZASADY = """Rodzaj Drobnego (skill ``przeglad``, „Co jest porażką”): każde Drobne werdyktu ma po polu ``Gdzie:`` linię
``Rodzaj: <rodzaj>`` z zamkniętej listy luk bez defektu (``szablon_werdyktu.MinorKind``): ``mutacja`` (przeżyta
mutacja albo brak testu, a kod na HEAD zachowuje się dobrze), ``proza`` (nieaktualne albo nieprawdziwe zdanie),
``koszt`` (kosztowna, ale poprawna droga), ``standard`` (punkt ``CODING_STANDARDS.md`` złamany bez defektu zachowania)
i ``sprzed`` (defekt, który recenzent powtarza na merge-base bez tej zmiany). Defekt zachowania na HEAD, którego
merge-base nie ma, nie ma rodzaju, więc recenzent pisze go jako Ważne także przy rzadkim wejściu: werdykty ``PASS``
#438 i #1100 nazwały taki defekt i uznały go za Drobne, bo wejście było mało prawdopodobne, a obie poprawki przyszły
potem w osobnych PR-ach (#786, #1107).

Pole obowiązuje w wątku, którego najstarszy werdykt nie powstał przed wdrożeniem tego modułu (``MARKER``;
``werdykt_pr.rule_applies``, decyzja Q20 ADR 0031), w pełnej stawce: w lekkiej rundzie (``stawka_przegladu.light``)
defekt poza zepsuciem ``main``, Wydania albo danych taty jest Drobnym bez rodzaju (aneks „Lekka runda” ADR 0042).
Gdzie nie obowiązuje, pole może stać, z wartością z listy. Odmowę daje ``--werdykt`` przed publikacją i zgoda na
merge (warunek 3), więc ``PASS`` opublikowany z pominięciem ``--werdykt`` też jej nie omija.
"""

MARKER = "tools/lib/rodzaj_drobnego.py"


def applies(pull: Pull) -> bool:
    """Czy w wątku ``pull`` obowiązuje pole Rodzaj Drobnego; baza i HEAD PR są już pobrane z ``origin``."""

    return werdykt_pr.rule_applies(pull, werdykt_pr.deployment(pull.base, MARKER)) and not stawka_przegladu.light(pull)
