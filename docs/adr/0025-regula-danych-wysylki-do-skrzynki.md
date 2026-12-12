# ADR 0025: Reguła danych wysyłki do Skrzynki Zgłoszeń

## Status

Zaakceptowana (grilling Maksa 4.11.2026, specyfikacja #837, ticket #838).
Zmienia:

- [ADR 0015](0015-logi-uruchomienia-uwagi-taty-i-powiadomienia.md), punkt
  „Treść Logów”: zdanie „Logi nie niosą treści wierszy: nigdy adresu, numeru
  zlecenia, numeru umowy, Wykonawcy przy wierszu, daty dziennej z komórki,
  `CZYNNOŚCI ZREALIZOWANE` ani opisu technika” zastępuje reguła danych niżej.
  Od #841 Logi niosą Wiersze danych w Kopii wejścia, bez zakazanych kolumn,
  a wszystko, co niosą, przechodzi przez strażnika;
- [ADR 0007](0007-zgloszenia-do-maksa-w-prywatnym-repo.md), zdanie „Bez treści
  wierszy, adresów, numerów zleceń, stawek, treści wyjątków i pełnych
  ścieżek” w rewizji reguły prywatności: o treści wierszy w Zgłoszeniu,
  Kontroli ilości ([ADR 0013](0013-kontrola-ilosci-wysylana-automatycznie.md)),
  Logach i Uwadze taty rozstrzyga odtąd reguła danych. Treści wyjątków, stawek,
  pełnych ścieżek i klucza dalej nic nie wysyła.

Zmieniona 5.11.2026 (decyzja Maksa, #913, #918, zastępuje PR #966): położenie
wiersza Rejestru zleceń i INTERMAX w pamięci reguły danych (sekcja „Położenie
wiersza”). Uzupełniona 6.11.2026 (decyzja Maksa, po przeglądzie #984 r2 i r3):
fakty wklejenia INTERMAX to pewniki, a plik, który je łamie, jest poza dziedziną
(sekcja „Pewniki i granica dziedziny”); pierwszy wiersz bloku ma jedno położenie
tylko wtedy, gdy jego przesunięcie widać, a klasy ryzyka A, B i C Maks przyjął.
Wcześniej A i B stały tu jako decyzja Maksa z 5.11.2026, a pierwszy wiersz tylko
przy widocznym przesunięciu jako decyzja koordynatora.
Uzupełniona 18.11.2026 (decyzja Maksa o danych taty): Wzorce taty idą do
Archiwum Logów okresu raz na wersję, a Logi niosą Listę Wykonawców ze startu bez
adresów. Wzorzec szedł w całości, więc zdanie „Treści wyjątków, stawek, pełnych
ścieżek i klucza dalej nic nie wysyła” nie obejmowało stawek z wiersza 14 i celu
łącza zewnętrznego we Wzorcu.
Zmieniona 9.12.2026 (decyzja Maksa): Wzorce nie wychodzą z komputera taty, Logi
mają tylko ich SHA-256, a odtworzenie bierze Wzorzec z kopii Maksa (sekcja
„Wzorce zostają na komputerze taty”). Zdanie o stawkach znów obejmuje Wzorce.
Zmieniona 12.12.2026 (decyzja Maksa z 9.12.2026, #2631): wolny tekst z plików
taty wychodzi słowo po słowie przez listę dozwolonych słów, a każde inne słowo
staje się `[słowo]` (sekcja „Lista dozwolonych słów”).

Publiczne repozytorium bez zmian: PR-y, commity, issue i testy nie niosą
treści wierszy, numerów zleceń ani Wykonawców taty, a testy mają tylko dane
syntetyczne.

## Kontekst

Maks utrzymuje narzędzie zdalnie i chce odtwarzać Uruchomienie tak, jakby
siedział przy komputerze taty (#837). Do tego potrzebuje treści wierszy,
których dotąd nic nie wysyłało, z wyjątkami (`ZLE_SKUTECZNE`, Kontrola
ilości) dopisywanymi w kolejnych ADR. Każdy rodzaj wysyłki (Logi
Uruchomienia, Zgłoszenie, Kontrola ilości, Uwaga taty) miał własną listę
tego, czego nie niesie, a pilnował jej tylko przegląd. Klienta wskazują
adres i numer umowy Orange, nie numer zlecenia, Wykonawca, miasto czy opis
technika. Skan kopii plików taty (Maks, 4.11.2026): w INTERMAX 17 telefonów i
16 ulic na 25 839 opisów `CZYNNOŚCI ZREALIZOWANE`, w Plikach zbiorczych 0–2
telefony na okres.

## Decyzja

- **Jedna reguła danych dla wszystkiego, co Centrum wysyła do Skrzynki
  Zgłoszeń**: Logów Uruchomienia, Zgłoszeń, Kontroli ilości i Uwag taty.
  Nigdy nie wychodzą z komputera taty wartości kolumn `ADRES` i
  `NUMER UMOWY/ZLECENIA ORANGE` (w Rejestrze zleceń i INTERMAX także `adres`
  i `NUMER UMOWY`) ani dane adresowe ze strony zlecenia efenix. W Pliku
  zbiorczym to kolumny B i I z układu Wzorca, także gdy tata zmienił ich
  nagłówek, i każda inna kolumna A:K z takim nagłówkiem (#841). INTERMAX nie
  ma stałego układu kolumn, więc w jego arkuszu zleceń to kolumny z takim
  nagłówkiem w wierszu 1, po którym Uporządkowanie znajduje też kolumny
  zlecenia (#842).
  Każda inna kolumna wiersza może wyjść: kolumna o zamkniętym kształcie
  (data, `NUMER ZL.`, `WYKONAWCA`, `MIASTO`) w całości, a każda inna przez
  listę dozwolonych słów (sekcja „Lista dozwolonych słów”). Kolumny z aplikacji za `UWAGI` w wklejeniu INTERMAX nie mają
  nagłówka i nie wychodzą: jedna z nich niesie części adresu ze słowami
  sklejonymi `_`, których strażnik nie rozpozna jako wartości `ADRES` (skan
  kopii INTERMAX taty z 25.10.2026 na Macu Maksa: słowo z `ADRES` spoza
  miasta w 48 z 83 wklejonych wierszy, zamaskowany 1, #842).
- **Wolny tekst idzie słowo po słowie z maskowaniem**: numer telefonu
  (komórkowy 3-3-3, stacjonarny 2-3-2-2, z numerem kierunkowym `+48`, `0048`
  albo `48` albo bez) staje się `[telefon]`, a wzmianka ulicy („ul.”, „os.”,
  „al.”, „pl.” z nazwą i numerem domu, z lokalem albo bez) `[ulica]`. W
  komórce pliku taty potem każde słowo spoza listy dozwolonych słów staje się
  `[słowo]` (sekcja „Lista dozwolonych słów”). Cyfry zaraz po
  `#` to `NUMER ZL.`, nie telefon, a 9 cyfr od `0` też nie, bo żaden polski
  numer tak się nie zaczyna, a Wykonawca pisze w raporcie `NUMER ZL.` z zerem
  z przodu. Które formy telefonu strażnik maskuje, a które nie, mówi tabela w
  sekcji „Telefon: formy i znane granice”.
- **`NUMER ZL.` z zerem z przodu nie jest telefonem** (18.11.2026): w 40
  Logach taty z Archiwum (17.11.2026) 11 Logów Wpisania raportów miało
  `[telefon]` w miejscu numeru Wpisu, który Wykonawca napisał z zerem z
  przodu, więc odtworzenie nie wiedziało, do którego zlecenia szedł Wpis.
  Numer Wpisu bez zera z przodu z 9 cyframi zostaje pod maską, bo ten sam
  kształt ma telefon klienta na początku linii raportu, który rdzeń też czyta
  jako Wpis.
- **Strażnik u producenta, nie w kolejce.** Tam, gdzie powstaje tekst pliku
  Logów i każdej wysyłki (Logi, podgląd Zgłoszenia, Kontrola ilości, podgląd
  Uwagi taty), Centrum szuka w nim każdej zakazanej wartości z plików, które
  przeczytało, i każdą znalezioną zastępuje `[adres]` albo
  `[numer Orange]`. Wartość to ciąg jej słów: tekst ją zawiera, gdy ma te
  słowa po kolei, całe i bez wielkości liter, z dowolnymi znakami spoza słów
  między nimi. Producent może więc zapisać komórkę po swojemu przed strażnikiem
  (koniec linii jako `⏎` i `|` jako `\|` w tabeli Kontroli ilości, cudzysłów
  Komunikatu), a z kilku wartości od tego samego słowa wygrywa najdłuższa.
  Dopisuje uwagę techniczną z nazwą kolumny i miejscem (w Logach pole
  pliku, np. `messages[0].where`), bez wartości: w Logach do
  `technical_notes` (o polu Kopii wejścia do `input_copy_notes`, #841, bo
  `technical_notes` pokazuje karta Uruchomienia z Logów, a Kopii nie), w
  Zgłoszeniu i Kontroli ilości sekcją „Uwagi techniczne”, w Uwadze taty linią
  pod jej tekstem. Tata widzi w podglądzie
  Zgłoszenia i Uwagi dokładnie to, co wyjdzie. Tekst narzędzia bez zakazanej
  wartości, telefonu i ulicy wychodzi bez zmian i bez uwagi, a `[słowo]` nie
  ma uwagi technicznej.
- **W Logach słowa i chwile narzędzia zostają** (#936). Strażnik porównuje
  słowa, a nie pochodzenie wartości, więc wartość z pliku taty równa słowu
  narzędzia (`zapis`, token okresu, część chwili startu) trafiała też w pole,
  które niesie tylko to, co dało narzędzie, i gubiła całe Logi albo ich okres,
  Uruchomienie i commit, z których odtworzenie (#847) buduje Uruchomienie.
  Strażnik zostawia więc wartość z rekordu w tych polach Logów, a lista jest
  jedna (`TOOL_FIELDS` w `run_logs_guard.py`):
  - `run_id`: identyfikator `uuid4`;
  - `period`: token okresu z żądania przeglądarki po `parse_period_token`
    albo z zegara (Uporządkowanie INTERMAX);
  - `process`, `mode`, `result`, `ending`, `stop_kind`: wartości zamkniętych
    list schematu;
  - `started_at`, `ended_at`: chwile zegara Centrum (w Logach Urwanego
    Uruchomienia z dziennika Wyceny, który pisze Centrum);
  - `tool`: Wydanie i commit z Gita narzędzia;
  - `phases`: etapy z zamkniętej listy ze stanem, czasem i chwilami projekcji
    postępu;
  - `trace`: typy wyjątków i ramki kodu narzędzia, bez treści wyjątku;
  - `dad_actions`: chwile, wartości zamkniętych list i operacje API z
    kontraktu, bez treści zapytań;
  - `system` i `python` Środowiska: moduł `platform`.

  Nazw pól schematu (kluczy modeli Logów) strażnik też nie maskuje, a klucze
  słowników (operator, kod pozycji, litera kolumny) to dane i maskuje je jak
  tekst. Każde inne pole może nieść treść pliku taty (tekst Komunikatu,
  Wykonawca, nazwa pliku, odczyt strony efenix, Kopia wejścia) i dalej ma
  maskę. Pole typowane spoza listy (kwota, data, wartość z zamkniętej listy w
  elemencie listy), które maski nie przyjmuje, zostaje puste albo odpada jego
  element listy z uwagą techniczną (#929), więc maska nie gubi całych Logów.
  Reguły ilości z Listą Urządzeń i Legenda czynności stoją w Logach jako tekst
  JSON swojego pliku Ustawień, a nie jako słownik: nazwy pól pliku reguł to
  słowa narzędzia, a klucze słownika strażnik maskowałby jak dane.
- **Liczba ma tekst, który pokazuje Excel** (#841): numer Orange albo
  telefon, który tata wpisał w komórkę bez innego tekstu, Excel trzyma jako
  liczbę, a liczba całkowita zapisana jako ułamek to jej cyfry. Format General
  gubi `+` i zera z przodu, więc telefon `+48600123456` albo `0048600123456`
  to liczba `48600123456`. Tak liczbę zapamiętuje pamięć i tak sprawdza ją
  strażnik, który maskuje ją w całości: `[numer Orange]` z uwagą techniczną
  albo `[telefon]`, gdy to liczba całkowita z 9 cyframi albo z `48` i 9
  cyframi. Liczba z częścią ułamkową nie jest telefonem. W Logach sprawdza
  liczby w polach z wartościami z komórek pliku taty i ze strony efenix
  (komórki Kopii wejścia i ilości przy zleceniu Wyceny w efenix), bo każdą
  inną liczbę Logów (wiersz, rozmiar, czas, liczbę zleceń) policzyło
  narzędzie.
- **Skąd Centrum zna zakazane wartości.** Każdy czytnik Wierszy danych,
  który czyta dla Centrum (Pliku zbiorczego w Przebiegu rozliczeń, Kontroli
  ilości, Wycenie w efenix i Uzupełnieniu, Rejestru zleceń w Przygotowaniu i
  Diagnozie, INTERMAX w Uporządkowaniu, na jego karcie i przy szukaniu
  Surowych zleceń w Przygotowaniu), czyta plik uchwytem plików taty
  (`dad_files.DadFiles`) i oddaje przy odczycie komórki zakazanych kolumn
  pamięci reguły danych, a Wycena w efenix dane adresowe każdego
  wiersza listy wyników. Każdy wiersz Rejestru zleceń i INTERMAX pamięć zna w
  jednym położeniu (sekcja „Położenie wiersza” niżej): pierwszy wiersz bloku
  wklejenia dwie kolumny na lewo od nagłówków, każdy inny pod nimi, a wiersz z
  siatki w obu.
  Pamięć jest jedna na pracę
  Centrum: Centrum tworzy ją przy starcie i podaje czytnikom i producentom, a
  nie jest stanem modułu, więc dwie prace Centrum w jednym procesie (testy)
  jej nie dzielą. Tylko rośnie i nie trafia na dysk, więc chroni także Uwagę
  taty, która nie ma Uruchomienia, i Zgłoszenie z Diagnozy. Proces bez Centrum
  (Skrypt dla maszyn) ma własną pamięć, której nic nie czyta, bo nic nie
  wysyła, więc żaden czytnik nie ma drogi bez pamięci. Wartość krótsza niż
  5 znaków jest pomijana: nie wskazuje klienta, a pasowałaby do zwykłych słów
  i liczb. Pomijana jest też wartość, którą Planowanie czyta jako rodzaj
  zlecenia z zamkniętego słownika `URZĄDZENIA` (`order_kind`: „Usterka”,
  „Usterka hurt”, „Instalacja hurt”), bo nie wskazuje klienta, a wiersz w obu
  położeniach daje ją pamięci jako `ADRES` i maska w Kopii wejścia gubiła w
  odtworzeniu rodzaj zlecenia i Wpis INTERMAX. Pomijana jest też godzina z
  komórki zakazanej kolumny: nie wskazuje klienta, a zamaskowałaby tę samą
  godzinę w każdym miejscu Logów.
- **Zgoda taty.** Tata wie, że wysyłki do prywatnej Skrzynki Zgłoszeń będą
  niosły numery zleceń, Wykonawców, miasta i opisy techników, i zgodził się
  na to z Maksem (grilling 4.11.2026). Od 12.12.2026 opisy techników wychodzą
  przez listę dozwolonych słów, czyli mniej, niż tata się zgodził.

## Położenie wiersza (decyzje Maksa z 5.11.2026 i 6.11.2026, #913, #918)

Fakt domeny (Maks): z aplikacji firmowej przychodzi przesunięty o dwie kolumny
w lewo zawsze pierwszy wiersz wklejenia i tylko on (ADR 0019; kopia INTERMAX taty
z 25.10.2026: 84 wklejone wiersze, przesunięty pierwszy). Maks wybrał regułę
deterministyczną opartą na tym fakcie:

- **Pierwszy wiersz bloku wklejenia** to wiersz z wyglądem z aplikacji (żadna
  komórka z wartością w kolumnach wyglądu nie ma Calibri 8), nad którym najbliższy
  wiersz z wartościami w odczycie jest uporządkowany albo nie ma żadnego, także
  nad uporządkowanymi (`raw_orders.first_in_block`; odczyt INTERMAX od dołu
  sięga o jeden wiersz z wartościami dalej). Gdy jego przesunięcie widać, czyli
  dwie kolumny przed `DATA GODZ. POCZ.` ma datę z godziną, a pod nią nie
  (`raw_orders.shift_visible`; tak stoi u taty każdy przesunięty pierwszy wiersz
  z aplikacji), pamięć zna jego `ADRES` i `NUMER UMOWY` tylko dwie kolumny na lewo
  od nagłówków i maskuje je wszędzie.
- **Kolumny wyglądu** są w obu procesach te same (`OrderColumns.look_columns`,
  `raw_orders.look`): od `AKCJE` do `UWAGI` bez `WYKONAWCA`, którą tata pisze
  też Calibri 9; w starszym układzie Rejestru bez `AKCJE` i `UWAGI` kolumny
  `COLUMNS` bez `WYKONAWCA`. Komórka z samymi spacjami nie ma wartości. Do
  N5b-2 Przygotowanie brało tylko kolumny `COLUMNS`, więc wiersz z Calibri 8
  tylko w `AKCJE`, `ZWROT` albo `UWAGI` był w nim z aplikacji, a w
  Uporządkowaniu uporządkowany; teraz granice bloków Przygotowania i
  Uporządkowania na tym samym pliku są te same.
- **Każdy inny wiersz** pamięć zna tylko pod nagłówkiem i maskuje wszędzie.
  Drugich położeń z wąską maską, faktów przesunięcia i podpisów nie ma.
- **Siatka** (`raw_orders.both_positions`): dwa rodzaje wierszy pamięć zna w obu
  położeniach. To dodatkowe położenie, a nie reguła, która z treści wiersza
  wybiera jedno; u taty kosztuje 0:
  - inny wiersz z datą z godziną dwie kolumny przed `DATA GODZ. POCZ.` (ślad
    przesunięcia, `raw_orders.shift_traced`). Logi mają o nim uwagę w
    `input_copy_notes` („Fakt domeny złamany: wiersz N …”; w INTERMAX o wierszach
    wklejenia w Kopii, w Rejestrze o każdym przeczytanym). Wariant a, sama uwaga,
    dał w repro 1 (drugi wklejony wiersz przesunięty) te same maski i wypuścił do
    Kopii prawdziwą wartość, a b nie;
  - pierwszy wiersz bloku, którego przesunięcia nie widać: z datą z godziną pod
    `DATA GODZ. POCZ.`, z datą tekstem albo bez daty, bez uwagi. Fakt Maksa dalej
    wybiera, który wiersz jest kandydatem, ale sam kształt treści nigdy nie
    zdejmuje z pierwszego wiersza drugiego położenia. Tak stoi wiersz, który
    uchodzi za pierwszy, bo tata wpisał coś w Calibri 8 w wiersz wklejenia nad nim
    (przegląd #984 r1 i r2), gdy nie ma daty z godziną w kolumnie A (z nią to klasa
    C niżej), i wiersz na górze odczytu okresu ze środka arkusza
    (zawężenie zaczyna się od daty z godziną pod `DATA GODZ. POCZ.`). Granica
    bloku z kroju zostaje: reguła z większości komórek przestawia u taty granice
    dziesiątek bloków (odrzucone warianty).
- **Kopia wejścia** niesie wiersz w położeniu, w którym czyta go Planowanie, bez
  kolumn `ADRES` i `NUMER UMOWY`, więc przesunięty pierwszy wiersz ma
  `URZĄDZENIA` i `NUMER ZL.`. Wiersz z siatki ma tylko komórki dozwolone w obu
  położeniach i datę z godziną spod `DATA GODZ. POCZ.`; odtworzenie (#847)
  traktuje go jako zastrzeżenie, nie granicę blokującą.

Sondy przeglądów #917, #952 i #966 (179 przypadków przez HTTP API Centrum, te
same bajty na `main` b3f1c625a i na tej regule; ta sama tabela stoi w opisie
PR #984, a sondy opisują werdykty tych przeglądów):

| klasa | sond | wyciek na `main` | wyciek na tej regule |
|---|---|---|---|
| fakt domeny zachodzi | 91 | 11 | 0 |
| ślad przesunięcia (siatka) | 40 | 0 | 0 |
| przesunięty inny wiersz niż pierwszy, bez śladu | 19 | 4 | 19 |
| pierwszy wiersz bloku z widocznym przesunięciem nie przesunięty w całości | 25 | 6 | 16 |
| przesunięcie w prawo | 3 | 3 | 3 |
| `ADRES` jako data z godziną (adresu nie ma w pliku) | 1 | 1 | 1 |

Ryzyko przyjęte przez Maksa (6.11.2026) to trzy klasy plików poza dziedziną
(sekcja „Pewniki i granica dziedziny” niżej):

- **A**: przesunięty inny wiersz niż pierwszy, bez śladu; 19 sond.
- **B**: pierwszy wiersz bloku ma widoczne przesunięcie (data z
  godziną dwie kolumny przed `DATA GODZ. POCZ.`, pod nią nie), a jest przesunięty
  tylko w części albo stoi na miejscu; 16 sond.
- **C**: fakt domeny zachodzi, ale wiersz na miejscu, który nie jest
  pierwszym przesuniętym wierszem wklejenia, ma datę z godziną w kolumnie A i bez
  daty z godziną pod `DATA GODZ. POCZ.`, a reguła bierze go za pierwszy wiersz
  bloku: pod wpisem taty w Calibri 8, także na początku bloku nad
  uporządkowanymi. Przesunięcie widać, więc pamięć zna go tylko przesuniętego.
  Sondy przeglądu #984 r3 C4, RC1–RC3, DC4 i DC5 wypuszczają wtedy wartości albo
  zostawiają je strażnikowi nieznane (na `main` 0), a C1–C3, C5 i C6 w INTERMAX
  wyciekają tak samo jak na `main`. U taty kolumna A Rejestru jest pusta w 31 779
  wierszach kopii z 20.10.2026, w INTERMAX z wklejeniem ma tylko datę prawdziwego
  przesuniętego pierwszego wiersza, a Uporządkowanie ją czyści, więc taki wiersz
  wymaga wartości wpisanej ręcznie w kolumnę bez nagłówka.

W każdej klasie adres albo numer Orange wiersza wychodzi, gdy stoi też w wolnym
tekście, w Uwadze taty albo w zwykłej kolumnie innego wiersza. Testy `KNOWN`
(xfail strict, termin 5.02.2027, `tests/fixtures/fakt_domeny.py`) mają przypadek
każdej klasy w testach INTERMAX (A i B w tabeli położeń, C we wpisach taty i w
Diagnozie) i Rejestru (A, B i C w tabeli położeń). Wpis taty w Calibri 8 we
wklejonym wierszu nie wypuszcza wartości, gdy wiersz pod nim nie ma daty z
godziną w kolumnie A: z datą z godziną, z datą tekstem i bez daty pod `DATA GODZ.
POCZ.` (sondy przeglądu #984 r1 i r2: I1, I1b, I2, R1, R3, N1–N6t, RN1–RN3, D9,
D10).

Znana granica sygnału: gdy tata wpisze coś w Calibri 8 w przesunięty pierwszy
wiersz wklejenia, ten wiersz ma wygląd uporządkowany, więc jego data z godziną w
kolumnie przed `DATA GODZ. POCZ.` daje fałszywą uwagę „Fakt domeny złamany”, a
granica bloku przesuwa się o wiersz. Wartości nie wychodzą, gdy pierwszy wiersz
za nim nie ma daty z godziną w kolumnie A: stoi na miejscu, więc jego przesunięcia
nie widać i ma oba położenia (z datą w kolumnie A to klasa C). Na
kopii Rejestru taty z 20.10.2026 w 41 okresach 2026 uwag o złamanym fakcie
domeny jest 0.

Koszt na kopiach plików taty (tylko odczyt, Mac Maksa, pomiar w PR, `main`
b3f1c625a → ta reguła): Kopia wejścia Uporządkowania na kopii INTERMAX z
wklejeniem bez Diagnozy 0 → 0 masek, po Diagnozie Przygotowania 165 (`NUMER ZL.`
83, `URZĄDZENIA` 82) → 0, komórek 518 → 518; prawdziwych wartości wklejonych
wierszy (168) w Kopii po strażniku 0 i nieznanych strażnikowi 0. W repro 1, które
łamie fakt domeny, 81 → 81 masek `URZĄDZENIA`, a w następnym Uporządkowaniu po
poprawce taty 82 → 82, bez wycieku. Kopia Przygotowania 41 okresów 2026: 0 masek,
0 uwag o złamanym fakcie domeny. Granice bloków z kroju bez zmian: pierwszych
wierszy bloków w Diagnozie całego Rejestru 10, w Uporządkowaniu INTERMAX 7
(`first_in_block`), w 41 okresach razem 4. Przesunięcie widać tylko w pierwszym
wierszu ostatniego wklejenia INTERMAX, więc oba położenia ma 10 z 10, 6 z 7 i 4 z
4. Pamięć nie poznaje przez to żadnej nowej wartości (ich `ADRES` i `NUMER UMOWY`
są puste albo znane), a masek w Kopii jest tyle samo. Po N5b-2 (jedne kolumny
wyglądu) na tej samej kopii Rejestru pierwszych wierszy bloków w Diagnozie jest
6, tyle co w Uporządkowaniu tego pliku, a w 41 okresach 1, każdy w obu
położeniach. Odpadły 4 wiersze z Calibri 8 tylko w `AKCJE`, `ZWROT` albo
`UWAGI`; uwag o złamanym fakcie domeny jest tyle samo (0), masek w Kopii też
(2 w Diagnozie całego Rejestru, 0 w 41 okresach).

## Pewniki i granica dziedziny (decyzja Maksa z 6.11.2026)

Dwa fakty wklejenia taty do INTERMAX to pewniki, nie przypuszczenia:

1. Przesunięty o dwie kolumny w lewo jest zawsze tylko pierwszy wklejony wiersz;
   każdy następny stoi pod nagłówkami.
2. Granica bloku wklejenia, czyli koniec ostatniego uporządkowanego dnia, jest
   pewna: tata nic nie zmienia w wklejonych Surowych zleceniach i od razu
   uruchamia Uporządkowanie INTERMAX.

Plik, który łamie 1 albo 2, jest poza dziedziną reguły. Takie są klasy ryzyka A,
B i C z sekcji „Położenie wiersza” i znana granica sygnału (wpis taty w Calibri 8
we wklejonym wierszu łamie 2); Maks przyjął je wszystkie.

Ostrożna część kodu zostaje bez zmian: siatka, oba położenia wiersza ze Śladem
przesunięcia i uwaga „Fakt domeny złamany” w Logach. Nie obiecuje braku wycieku
poza dziedziną, a u taty kosztuje 0.

Przegląd: przypadek (sonda, test, repro), który wypuszcza wartość albo zostawia
ją strażnikowi nieznaną tylko w pliku łamiącym 1 albo 2, nie jest defektem, nie
daje `FAIL` i nie otwiera reguły od nowa. Defektem zostaje wyciek w pliku, w
którym oba pewniki zachodzą.

## Wzorce zostają na komputerze taty (decyzje Maksa z 18.11.2026 i 9.12.2026)

Odtworzenie Przebiegu rozliczeń i Przygotowania pliku zbiorczego liczy Wzorcami, a
Wzorzec pliku zbiorczego Maksa i taty miały różny rozmiar (1 413 088 B i
1 412 974 B, pomiar Maksa 18.11.2026), więc odtworzenie musi wiedzieć, czy liczy
Wzorcem taty. Od 18.11.2026 Kolejka wysyłki wysyłała do Archiwum Logów okresu
każdą wersję Wzorca raz, jako `wzorzec-<SHA-256>.xlsx`, po sprawdzeniu reguły
danych całego pakietu. Wzorzec rozliczenia pracownika niesie jednak cennik taty, a
do odtworzenia wystarczy skrót: Maks ma kopie Wzorców, bo sam kopiuje je tacie.
Dlatego od 9.12.2026:

- **Wzorzec nie wychodzi.** Do Archiwum Logów okresu idzie tylko plik Logów. Plik
  Kolejki wysyłki ze starszego Wydania, który niesie Wzorzec obok pliku Logów,
  wysyła same Logi, a Wzorzec odpada przy odczycie pliku i znika z niego przy
  pierwszym przepisaniu.
- **Logi mają SHA-256 bajtów każdego Wzorca procesu** z `config/`
  (`LoggedFile.sha256`). Plików z OneDrive narzędzie nie haszuje, bo odczyt pliku
  „tylko online” go pobiera.
- **Lista Wykonawców ze startu w Logach, bez adresów** (`RunLog.workers`):
  loginy, nazwa i to, czy Wykonawca jest aktywny, w Logach procesu, który nią
  liczy. Adresów Raportów wykonawcy Logi nie mają.
- **Odtworzenie** bierze Wzorzec z `--konfiguracja` (kopie Maksa, domyślnie
  `config/` głównego checkoutu) i porównuje skrót: ten sam skrót to ten sam
  Wzorzec, a inny, brak pliku albo brak folderu to zastrzeżenie albo granica z
  pełnym SHA-256 Wzorca taty, po którym Maks znajdzie właściwą kopię.
- **Wzorce, które już leżą w Archiwach okresów**, zostają tam, dopóki Maks ich nie
  usunie: Centrum ich nie rusza.

## Lista dozwolonych słów (decyzja Maksa z 9.12.2026, #2631)

Maska telefonu, ulicy z przedrostkiem i wartości `ADRES` przepuszczała ulicę z
numerem domu bez „ul.” i nazwisko w opisie technika. Maks (9.12.2026) chce, żeby
wolny tekst z plików taty nie wynosił nazwisk ani adresów także w przypadkach,
których nikt jeszcze nie widział. Dlatego lista mówi, które słowa wolno wysłać,
a nie których nie wolno. Właścicielem reguły jest `allowed_words.allowed_cell`,
a typ `AllowedCell` niesie jej wynik do Kopii wejścia, Kontroli ilości, Logów
Wpisania raportów i Logów Uporządkowania INTERMAX.

- **Słowo komórki zostaje**, gdy:
  - czyta je dziedzina: kod Legendy czynności, zapis Listy Urządzeń (także z
    liczbą przed `*`), część `URZĄDZENIA`, którą silnik ilości pomija (`xg`),
    słowo tekstów Reguł ilości, nazwa operatora i dopisek Wpisu INTERMAX, rodzaj
    zlecenia albo liczba z jednostką. Cała komórka `URZĄDZENIA` z tekstem
    reguły „dokładnie” i cała komórka `CZYNNOŚCI` ze znanym operatorem zostają
    bez zmian;
  - należy do Wykonawcy z Listy Wykonawców albo do wartości kolumny `WYKONAWCA`
    przeczytanego pliku (także byłego Wykonawcy, bo ta kolumna i tak wychodzi),
    a cały ciąg słów z wielkiej litery należy do jednego Wykonawcy;
  - jest słowem słownika polskiego zapisanym małą literą, także bez polskich
    liter (`podlaczenie`), albo słowem przejrzanego żargonu.
- **`[słowo]` staje się** każde inne słowo, a słowo słownika także wtedy, gdy:
  - jest imieniem z rejestru PESEL z wielkiej litery, także w odmianie;
  - stoi z wielkiej litery w środku zdania albo zaraz po masce;
  - stoi w ciągu słów, które dzielą same znaki bez liter i cyfr (przecinek,
    nawias, ukośnik, tabulator, koniec linii, kropka), a w ciągu są słowa z
    wielkiej litery, wyzwalacze (każda forma `pan`, `pani` i `zgłaszać` ze
    słownika, także bez polskich liter, i `p.`) i imiona (także imię małą
    literą, które nie jest zwykłym słowem), i jest w nim imię, inicjał (wielka
    litera z kropką albo bez niej; `w`, `z`, `u`, `o`, `i`, `a` bez kropki tylko
    w środku ciągu), wyzwalacz albo słowo spoza słownika; słowo z ukośnikiem w środku
    to jego części. Nazwisko obok imienia wychodzi więc jako `[słowo]` w każdym
    zapisie (`Kowalski, Jan`, `Kowalski / Jan`, `Kowalski J.`, `Wilk Jan/Anna`,
    `zgłaszający - Kowalski`), a sam wyzwalacz zostaje;
  - jest słowem nazwy ulicy z TERYT, także w odmianie i bez polskich liter, a
    zaraz po nim stoi numer domu, także po `nr` albo `numer`.
- **Liczba słów się nie zmienia**, a drugie przejście nic nie zmienia, bo
  odtworzenie przepuszcza Logi przez strażnika jeszcze raz. Znacznik ma litery,
  bo `folded_name` gubi znaki spoza liter i `Usterka […]` byłoby rodzajem
  zlecenia `usterka`.
- **Kolumny o zamkniętym kształcie** (data, `NUMER ZL.`, `WYKONAWCA`, `MIASTO`)
  wychodzą w całości, a każda inna kolumna, także bez znanego nagłówka, jest
  wolnym tekstem.
- **Uwaga taty** dostaje tylko reguły, które nie potrzebują kolumny: ciąg słów
  z imieniem, inicjałem albo wyzwalaczem (ta sama reguła ciągu co w komórce, ale
  słowo spoza słownika nie robi z ciągu osoby), maskę ze słowem z wielkiej
  litery i słowo nazwy ulicy z numerem domu. Wykonawcy z Listy zostają. Pełnej
  listy nie dostaje, bo tata pisze Uwagę sam i widzi jej podgląd.
- **Komórka w Komunikacie**: Komunikat wstawia komórkę taty do Gdzie jako
  osobną część (`message.Cited`, dziś w `ZLE_SKUTECZNE`), którą tata widzi
  dosłownie, a Logi, Zgłoszenie i Diagnoza dostają ją przez listę
  (`allowed_words.outgoing_where`). Wysyłka nie szuka komórki w gotowym tekście
  Gdzie: lista cytatów, o której producent mógł zapomnieć (przegląd #2644 W2 r1),
  i cudzysłów w treści komórki, który przesuwał granicę cytatu (W2 r2), wynosiły
  ją bez maski; ich powrót zatrzymują reguły ast-grep `lista-cytatow-komunikatu`
  i `cytat-z-tekstu-gdzie`. Część zwykłego tekstu Gdzie z cudzysłowem wychodzi
  przez listę w całości, bo to komórka wstawiona bez `Cited` (W2 r3), a innego
  sposobu na tekst Gdzie niż `Message.shown_where` dla taty i `outgoing_where`
  do wysyłki nie ma: powrót dawnego `message.shown` z własną funkcją cytatu
  zatrzymuje reguła ast-grep `renderer-gdzie-poza-komunikatem`. Prosty
  cudzysłów i `«…»` w części Gdzie działają tak samo jak „…”. Komórka przechodzi listę bez Wykonawców i bez
  Reguł ilości, bo Zgłoszenie i Diagnoza nie mają słownika Uruchomienia, więc
  Wykonawca w niej też jest `[słowo]`.

Słownik leży w `src/rozliczenia/slownik/`. Pliki xz buduje
`tools/slownik_reguly_danych.py` z przypiętych źródeł publicznych, a ich adres,
datę, licencję, zmianę i skrót podaje `ZRODLA.md` obok:

- słownik sjp.pl z 2026-05-11 (CC BY 4.0) z repozytorium LibreOffice
  dictionaries, z samymi wpisami pisanymi małą literą i wpisami imion, bo lista
  pyta go tylko o słowo pisane małą literą i o temat imienia;
- imiona pierwsze z rejestru PESEL ze stanem na 2026-01-20 (CC0), co najmniej 50
  osób;
- słowa nazw ulic z katalogu ULIC TERYT GUS ze stanem na 2026-12-09 (CC BY 4.0);
- `zargon.txt`: 59 słów żargonu z plików taty (`ont`, `patchcord`, `gpon`, …).
  Przeszły filtr: żadne nie jest imieniem ani nazwiskiem z PESEL, słowem ulicy z
  TERYT ULIC, miejscowością z TERYT SIMC ani słowem Wykonawcy, każde stoi małą
  literą w co najmniej połowie wystąpień i w co najmniej 5 wierszach, a `mdic`,
  `mdika`, `mdicka`, `zteq` i `tapach` małą literą albo przy zapisie urządzenia
  w co najmniej 90% wierszy. Listę przejrzał koordynator na zgodę Maksa z
  12.12.2026. Słowo żargonu jest słowem słownika,
  więc z wielkiej litery w środku zdania też jest `[słowo]`.

Słownik czyta `rozliczenia.lexicon`: tematy i reguły PFX i SFX sjp.pl, bez
biblioteki do formatu hunspell. Na 392 464 formach małą literą i 2 372 słowach z
wielkiej litery z kopii INTERMAX taty daje te same odpowiedzi co `spylls` na
pełnym słowniku sjp.pl (0 różnic). Pliki xz mają razem 1,0 MB wobec 5,9 MB
pełnych plików. Na Macu Maksa (M4 Max) słownik ładuje się 0,17 s i zajmuje 50 MB,
a sprawdzenie słowa trwa 5,9 µs; `spylls` na pełnym słowniku to 1,04 s, 327 MB i
165 µs.

Pomiar na kopii INTERMAX taty na Macu Maksa (12.12.2026: 31 846 wierszy, 94 896
komórek wolnego tekstu, 360 868 słów). Imię z nazwiskiem, wyzwalacz z nazwiskiem,
samo imię i samo nazwisko to wystąpienia znalezione regułą, a nie przejrzane
ręcznie, więc dwa ostatnie są górnymi granicami:

| | lista bez żargonu | lista z żargonem |
|---|---|---|
| słowa jako `[słowo]`, wszystkie kolumny | 11,1% | 5,4% |
| opis technika: słowa jako `[słowo]` | 17,3% | 8,3% |
| opis technika: komórki z `[słowo]` | 66,5% | 36,3% |
| imię z nazwiskiem (25): w całości `[słowo]` | 25 | 25 |
| wyzwalacz z nazwiskiem (3), samo imię (82), samo nazwisko (79) | 3, 82, 79 | 3, 82, 79 |
| Wykonawca (28): `[słowo]`, choć powinien zostać | 2 | 2 |
| ulica z `ADRES` z numerem domu (88): oba zostają | 0 | 0 |
| inny wynik silnika ilości albo legendy (31 785 wierszy z datą) | 0 | 0 |
| Kody czynności po masce (138) | 138 | 138 |
| inny Kolor operatora, Wpis INTERMAX albo rodzaj zlecenia | 0 | 0 |

Znane granice, w których nazwisko albo adres wychodzi, to przypadki tabeli w
`tests/test_lista_dozwolonych_slow.py`: nazwisko, które jest zwykłym słowem, i
imię, które jest zwykłym słowem, zapisane małą literą (`kowal`, `maja`), takie
nazwisko na początku zdania bez imienia, inicjału i wyzwalacza obok
(`Wilk nie otworzył`), nazwa
ulicy spoza TERYT zapisana małą literą przed numerem domu, komórka wstawiona do
Gdzie Komunikatu zwykłym tekstem bez cudzysłowu zamiast części `Cited`, a w Uwadze
taty samo nazwisko, nazwisko przy imieniu spoza PESEL, nazwisko pisane małą
literą także przy imieniu albo wyzwalaczu (`jan kowalski`, `Jan pstrągowicz`) i
numer sklejony z nazwą ulicy (`Polnej5`).

## Konsekwencje

- Reguła ma jedno miejsce w kodzie (`client_data`), a każdy producent woła
  jego strażnika; nowy rodzaj wysyłki dostaje go tak samo.
- Wartości przeczytane przed startem tej pracy Centrum strażnik zna dopiero
  po ponownym odczycie pliku. Uwaga taty napisana zaraz po starcie Centrum
  ma tylko maskowanie telefonów i ulic oraz reguły imion i ulic listy
  dozwolonych słów, a Logi Urwanego Uruchomienia tylko maskowanie telefonów i
  ulic (#845): start Centrum przepuszcza je przez strażnika przed plikiem i
  wysyłką, także Logi zapisane, a niewysłane przez poprzednią pracę Centrum,
  ale zamyka je i wysyła, zanim ta praca Centrum przeczyta plik taty.
- Strażnik maskuje ciąg słów wartości także z innymi znakami między nimi
  (`Kwiatowa 5-3` przy wartości `Kwiatowa 5/3`): to więcej niż sama wartość,
  nigdy mniej. Część wartości (sama ulica z numerem z danych adresowych efenix
  bez miejscowości przed nią) nie jest wartością i ma tylko maskowanie ulicy.
- Czas strażnika zależy od długości tekstu, nie od liczby zapamiętanych
  wartości, więc pamięć po Diagnozie całego Rejestru (~31,7 tys. wierszy) nie
  spowalnia wysyłek (pomiar w PR #851).
- W tekście narzędzia telefon w formie spoza tabeli niżej i ulica bez „ul.”,
  „os.”, „al.” ani „pl.” wychodzą bez maskowania. W komórce pliku taty ulicę
  bez przedrostka łapie lista dozwolonych słów, gdy po słowie nazwy ulicy
  stoi numer domu.

## Telefon: formy i znane granice

Dopisek #841 (PR #863). Tabela mówi, co strażnik robi z każdą formą telefonu
w komórce z tekstem albo w wolnym tekście (tekst) i w komórce, którą Excel
trzyma jako liczbę (liczba). Te same formy są danymi testu
`tests/fixtures/formy_telefonu.py`, który przechodzi przez całą tabelę.

| Forma | Przykład | Wynik |
|---|---|---|
| tekst: komórkowy 3-3-3 bez separatorów, ze spacjami albo kreskami | `600 123 456` | `[telefon]` |
| tekst: z `+48`, `0048` albo `48`, z separatorami albo bez | `48600123456` | `[telefon]` |
| tekst: stacjonarny 2-3-2-2, ze spacjami albo kreskami, z numerem kierunkowym albo bez | `12 345 67 89` | `[telefon]` |
| tekst: `+48` w nawiasie | `(+48) 600 123 456` | `(+48) [telefon]` |
| tekst: 9 cyfr od `0` (`NUMER ZL.` z zerem z przodu) | `014043137` | bez zmian |
| liczba całkowita z 9 cyframi, także zapisana jako ułamek albo w notacji E | `600123456` | `[telefon]` |
| liczba całkowita z `48` i 9 cyframi (`+48` albo `0048` zgubione przez format General) | `48600123456` | `[telefon]` |

Znane granice, w których telefon wychodzi bez maski: telefon z kropkami
(`600.123.456`), numer w nawiasie (`(600) 123 456`, `(12) 345 67 89`),
komórkowy w grupach 3-2-2-2 (`600 12 34 56`) i telefon sklejony z literami w
jedno słowo (`tel600123456`). Kropki między grupami cyfr mają też daty z
godziną i adresy IP, a słowo z cyframi to też numer urządzenia w opisie
technika, więc maska tych form zabierałaby wartości, które nie są telefonem.

Znane granice w drugą stronę, w których strażnik maskuje wartość, która nie
jest telefonem: liczba z 9 cyframi bez `#` w komórce i w wolnym tekście, gdy
nie zaczyna się od `0` (`NUMER ZL.` ma dziś 8 cyfr), i ciąg `48` z 9 cyframi w
tekście (np. numer seryjny).

Bez maski wychodzą ilość, kwota, `NUMER ZL.` z `#` (8 albo 9 cyfr), data, data
z godziną, liczba z częścią ułamkową i liczba całkowita, która nie ma 9 cyfr
ani `48` i 9 cyfr. Liczb policzonych przez narzędzie (numer wiersza, rozmiar
pliku) strażnik liczby nie sprawdza.

Skan kopii plików taty (PR #863: 2 kopie Rejestru zleceń, 3 Pliki zbiorcze,
2 Rozliczenia wewnętrzne i surowe zlecenia z aplikacji firmowej, ok. 613 tys.
komórek z wartością): form ze znanych granic jest 0. Numer kierunkowy `48`
bez `+` i zer (PR #863) maskuje tam 5 wartości więcej: 4 liczby z `48` i 9
cyframi w `CZYNNOŚCI ZREALIZOWANE` i `ZWROT` Rejestru i 1 taki ciąg w tekście,
wszystkie z prefiksem sieci komórkowej, i żadnej wartości, która nie jest
telefonem.
Poza telefonami maska łapie tam, jak przed tą zmianą, 8 numerów umowy z
przedrostkiem i 9 cyframi (kolumna `NUMER UMOWY` surowych zleceń i
Rozliczenia wewnętrznego, której wartości reguła danych i tak nie wypuszcza)
i 1 liczbę z 9 cyframi w arkuszu „komentarze” Rejestru, którego żaden proces
nie czyta.

## Odrzucone warianty

- **Lista dozwolonych pól dla każdego rodzaju wysyłki osobno.** Tak było
  dotąd: cztery listy, których pilnował tylko przegląd, a każda nowa potrzeba
  Maksa dokładała wyjątek w kolejnym ADR.
- **Strażnik w Kolejce wysyłki.** Tata nie widziałby w podglądzie tego, co
  naprawdę wychodzi, a plik Logów na dysku i plik w Skrzynce różniłyby się.
- **Dwa położenia każdego wiersza z wyglądem z aplikacji, wartość z drugiego
  maskowana wąsko (opcja 3, PR #966).** Po trzech rundach przeglądu wciąż
  wyciekała w kolejnych układach podpisu przesunięcia, a reguła rosła o fakty i
  wyjątki; Maks odrzucił dwa położenia i maskę w wielu kolumnach.
- **Oba położenia każdego wiersza bez wyglądu uporządkowanego wszędzie (`main`
  przed tą decyzją, #952).** Maskowało `URZĄDZENIA` i `NUMER ZL.` w 165
  komórkach Kopii Uporządkowania po Diagnozie.
- **Siatka bez drugiego położenia (wariant a).** Te same maski co wariant b, a w
  repro 1 prawdziwa wartość w Kopii.
- **Wygląd uporządkowany z większości komórek w Calibri 8 bez kolumn, w które tata
  pisze ręcznie (przegląd #984 r1).** Na kopiach taty robi pierwszymi wierszami
  bloków stare wiersze wpisane innym krojem albo częściowo przeformatowane: w
  INTERMAX 94 zamiast 7 (92 na miejscu), w Rejestrze 93 zamiast 6. Większość
  wśród wszystkich komórek daje 69, większość w kroju aplikacji (Roboto) 60, a
  pomijanie samych kolumn ręcznych 23 (20 na miejscu).
- **Pierwszy wiersz z datą z godziną pod `DATA GODZ. POCZ.` tylko pod nagłówkiem
  (przegląd #984 r1).** Przesunięty pierwszy wiersz z `ADRES` jako datą z godziną
  wygląda wtedy na wiersz na miejscu: 3 sondy, w których fakt domeny zachodzi,
  wypuszczają wartości (na `main` 0).
- **Pierwszy wiersz w obu położeniach tylko z datą z godziną pod `DATA GODZ.
  POCZ.` (przegląd #984 r2).** Wpis taty w Calibri 8 nad wierszem na miejscu z
  datą tekstem albo bez daty robił z tego wiersza pierwszy wiersz bloku znany
  tylko przesunięty: 10 sond przeglądu (N1–N6t, RN1–RN3, D9, D10) wypuszczało adres
  i numer Orange albo zostawiało je strażnikowi nieznane (na `main` 0).
- **Reguła bez wycieku także w plikach łamiących pewniki.** Opcja 3 i rundy
  przeglądu #984 pokazały, że każda łata dla takiego pliku dokłada fakty i
  wyjątki, a wyciek przechodzi do kolejnego układu; Maks (6.11.2026) wyznaczył
  granicę dziedziny pewnikami.
- **Ponowny odczyt plików taty przy wysyłce, żeby poznać zakazane wartości.**
  Przebieg rozliczeń i Kontrola ilości czytają Plik zbiorczy raz (ADR 0013);
  drugi odczyt Rejestru zleceń trwa sekundy.
- **Wzorzec w Archiwum Logów okresu po sprawdzeniu reguły danych (18.11.2026,
  zastąpiony 9.12.2026).** Sprawdzenie nie maskowało Wzorca, tylko go przepuszczało
  albo odrzucało, więc cennik taty, czyli stawki z wiersza 14, i cel łącza
  zewnętrznego wychodziły w całości, a odtworzeniu wystarczy skrót, bo Maks ma te
  same Wzorce.
- **Wykrywacz imion zamiast listy dozwolonych słów (9.12.2026).** Na kopii
  INTERMAX taty zabierał 0,02% słów, ale przepuszczał każdą ulicę z numerem
  domu bez „ul.” (0 z 88) i każde nazwisko bez imienia przed nim (0 z 79).
- **Lista samych słów dziedziny (9.12.2026).** Bez słownika polskiego
  zabierała 79% słów opisów techników.
- **Pamięć części wartości `ADRES` (9.12.2026).** Łapie tylko adresy
  przeczytane w tej pracy Centrum, a nie ulicę, której pliki taty nie mają w
  `ADRES`.
- **Słowa `MIASTO` przeczytanych plików na liście (12.12.2026).** Na kopii
  INTERMAX taty oszczędzały 40 z 360 868 słów, a 7 z 79 samych nazwisk wychodziło
  jako nazwa miejscowości innego wiersza.
- **Żargon w każdej wielkości liter (12.12.2026).** Dawał 6,8% zamiast 8,0%
  słów opisów jako `[słowo]` (pomiar przed regułą ciągu z imieniem), ale 3 z 25
  wystąpień imienia z nazwiskiem zostawały w części.
- **Pełny słownik sjp.pl z biblioteką `spylls`.** 5,9 MB danych w repozytorium,
  które tata klonuje, i 327 MB pamięci Centrum.
- **Wzorzec z maską w miejscu zakazanej wartości (18.11.2026).** Zmieniony plik
  ma inne bajty i inny skrót niż Wzorzec taty, więc odtworzenie nie liczyłoby
  jego Wzorcem.
