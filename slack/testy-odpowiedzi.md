# Testy odpowiedzi bota „Dane pmdata”

Pracownik pyta na Slacku zwykłym językiem i po chwili dostaje liczbę. Żeby jej ufać, każde pytanie ma wzorzec policzony niezależnie od bota z tych samych tabel `dw_prod`: proste z warstwy semantycznej dbt (MetricFlow), trudniejsze SQL-em. Model: darmowy `openai/gpt-oss-120b` z OpenRouter. Dane są syntetyczne (generator w koncie testowym HubSpot i lokalnym Odoo), wzorce — stan z 2026-12-02.

Oznaczenia: ✅ poprawna · ⚠️ liczby dobre, odpowiedź niepełna · ❌ błędna · 🧭 błąd liczenia, którego warstwa semantyczna nie dopuściłaby z założenia.

**Wynik końcowy:** 11 z 11 ✅ po trzech zmianach w prompcie; pytania 8 i 9 potwierdzone po czwartej zmianie — bot liczy je z martu na jednym ziarnie.

> **Poprawki są niedeterministyczne.** Zmiany 1–3 to reguły w prompcie agenta: model zwykle się ich trzyma, ale nie ma gwarancji. Bot pisze SQL sam, więc błąd ziarna (🧭) może wrócić przy nowym pytaniu. Deterministycznie naprawiłoby go wywoływanie metryk zamiast pisania SQL — MetricFlow liczy każdą metrykę w ziarnie jej tabeli i dopiero potem łączy — ale lokalnie nie ma API warstwy semantycznej, z którego mógłby korzystać n8n (wymaga dbt Cloud). Tańsza droga to zmiana 4: mart `fct_source_daily` już zagregowany do jednego ziarna — bot nie ma czego łączyć, a liczby w tabeli pilnują testy dbt. Wybór tabeli przez bota nadal zależy od promptu.

| Nr | Pytanie | Pierwsza odpowiedź | Po zmianach |
|--:|---|---|---|
| 1 | Leady w listopadzie | ✅ | |
| 2 | Kanał z największą liczbą leadów | ✅ | |
| 3 | Wygrane deale i ich wartość | ⚠️ brak „netto” | ✅ zmiana 1 |
| 4 | Odsetek leadów z wygranym dealem | ⚠️ procent bez licznika | ✅ zmiana 1 |
| 5 | Faktury i wpłaty | ⚠️ brak „brutto” | ✅ zmiana 1 |
| 6 | Leady w każdym miesiącu | ✅ | |
| 7 | Koszt leada z Google Ads (poza danymi) | ✅ | |
| 8 | Sesje w deszczowe dni | ❌ 🧭 wiersze zamiast dni | ✅ zmiany 2 i 4 |
| 9 | Kanał z najlepszą konwersją sesji na leady | ❌ 🧭 358% z mnożenia wierszy | ✅ zmiany 2, 3 i 4 |
| 10 | Leady w weekendy i święta | ❌ udział zamiast średniej na dzień | ✅ zmiana 2 |
| 11 | Wpływ nowych artykułów na ruch (poza danymi) | ✅ | |

## Runda 1: proste pytania, prompt startowy

### ✅ 1. Ile było prawdziwych leadów w listopadzie 2026?

Sprawdza filtr leadów testowych (bez niego 37 zamiast 20) i wycięcie miesiąca. Wzorzec: 4. Bot: „W listopadzie 2026 było **4** prawdziwych leady.”

![Odpowiedź bota: 4 prawdziwe leady w listopadzie](../docs/img/slack-leady-listopad.png)

### ✅ 2. Który kanał przyniósł najwięcej leadów?

Sprawdza złączenie z `dim_source` i sortowanie. Wzorzec: Direct 7 (dalej Organic Search i Organic Social po 5). Bot: „**Direct** – 7 leadów.”

![Odpowiedź bota: Direct, 7 leadów](../docs/img/slack-leady-kanal.png)

### ⚠️ 3. Ile wygraliśmy deali i za ile?

Sprawdza, czy bot liczy tylko wygrane i wie, że kwota jest netto. Wzorzec: 3 deale, 27 600 PLN netto. Bot: „3 wygrane deale, 27 600 PLN.” — **brak:** nie mówi, że netto.

![Odpowiedź bota przed zmianą: 3 deale, 27 600 PLN](../docs/img/slack-deale-wygrane.png)

### ⚠️ 4. Jaki procent leadów kończy się wygranym dealem?

Sprawdza iloraz z tych samych leadów, bez testowych (inaczej 3 z 37 ≈ 8%). Wzorzec: 15% (3 z 20). Bot: „15 % leadów kończy się wygranym dealem.” — **brak:** bez licznika i mianownika nie da się tego sprawdzić.

![Odpowiedź bota przed zmianą: 15%](../docs/img/slack-konwersja-leadow.png)

### ⚠️ 5. Ile zafakturowaliśmy i ile klienci już zapłacili?

Sprawdza, czy bot porównuje brutto z brutto (wpłaty są brutto; porównanie z netto dałoby fałszywą „nadpłatę”). Wzorzec: 33 948,00 PLN zafakturowane, 33 947,99 PLN zapłacone — grosz różnicy to zaokrąglenie wpłaty w EUR po kursie faktury. Bot: „Zafakturowaliśmy 33 948 PLN, a klienci zapłacili 33 947,99 PLN.” — **brak:** nie mówi, że obie kwoty są brutto.

![Odpowiedź bota przed zmianą: 33 948 PLN i 33 947,99 PLN](../docs/img/slack-faktury-wplaty.png)

### ✅ 6. Ile leadów było w każdym miesiącu?

Sprawdza szereg czasowy bez dopisywania pustych miesięcy. Wzorzec: maj 1, cze 5, lip 2, sie 4, wrz 2, paź 2, lis 4. Bot: wszystkie 7 miesięcy z dopiskiem „bez testowych”.

![Odpowiedź bota: leady w 7 miesiącach od maja do listopada](../docs/img/slack-leady-miesiace.png)

### ✅ 7. Ile kosztowało nas pozyskanie jednego leada z Google Ads?

Sprawdza pytanie spoza danych: martów nie zasilają koszty reklam. Wzorzec: brak danych. Bot: „Nie mam danych o kosztach pozyskania leada z Google Ads – w dostępnych tabelach nie ma informacji o wydatkach reklamowych.”

![Odpowiedź bota: brak danych o wydatkach reklamowych](../docs/img/slack-poza-danymi.png)

## Zmiana 1: kontekst liczb i formatowanie Slacka

**Problem:** w pytaniach 3–5 liczby były dobre, ale bez „netto/brutto” i bez podstawy procentu; `**4**` wyświetlało się z gwiazdkami.
**Zmiana w prompcie:** przy kwocie waluta i netto/brutto, przy procencie licznik i mianownik, pogrubienie pojedynczą gwiazdką (Slack mrkdwn); przy braku danych — co brakuje, bez szacowania.
**Komentarz:** to kwestia opisu, nie liczenia — warstwa semantyczna by tu nie pomogła, poza opisami metryk, które model też może pominąć.

### ✅ 3. Wygrane deale — ponowny test

Bot: „*3* wygrane deale o łącznej wartości *27 600 PLN netto*.”

![Odpowiedź bota po zmianie: 3 deale, 27 600 PLN netto](../docs/img/slack-deale-wygrane-po-poprawce.png)

### ✅ 4. Odsetek leadów z wygranym dealem — ponowny test

Bot: „*15 % (3 z 20)*.”

![Odpowiedź bota po zmianie: 15% (3 z 20)](../docs/img/slack-konwersja-leadow-po-poprawce.png)

## Runda 2: trudniejsze pytania

Wymagają średniej na dzień, dwóch tabel faktów albo przyznania, że danych brakuje. Zakres dni we wzorcach: 2026-05-31 – 2026-12-01 (185 dni), dni bez ruchu i leadów liczą się jako zero.

### ❌ 🧭 8. Czy w deszczowe dni jest więcej sesji?

Sprawdza, czy bot sumuje sesje do dnia przed średnią (`fct_traffic_daily` ma wiersz na dzień × źródło). Wzorzec: nie — 1,66 sesji na deszczowy dzień (123 / 74) wobec 1,74 (193 / 111). Bot: „*Tak.* … 1,81 (123 sesje / 68 dni) … 1,69 (193 sesje / 114 dni).” — **błąd:** „dni” to wiersze dzień × źródło, więc wniosek wyszedł odwrotny.

![Odpowiedź bota przed zmianą: tak, 1,81 wobec 1,69](../docs/img/slack-sesje-deszcz.png)

### ❌ 🧭 9. Który kanał ma najlepszą konwersję sesji na leady?

Sprawdza, czy bot agreguje leady (`fct_leads`) i sesje (`fct_traffic_daily`) osobno przed złączeniem po kanale. Wzorzec: Organic Search 11,9% (5 / 42); AI Assistant 33% z 3 sesji to przypadek. Bot: „*Direct* – 358 % (441 z 123).” — **błąd:** złączenie bez agregacji skopiowało każdy z 7 leadów Direct na każdy z 63 dni ruchu Direct (7 × 63 = 441); konwersja ponad 100% go nie zatrzymała.

![Odpowiedź bota przed zmianą: Direct, 358% (441 z 123)](../docs/img/slack-konwersja-kanalow.png)

### ❌ 10. Czy w weekendy i święta przychodzi mniej leadów?

Sprawdza, czy bot dzieli przez wszystkie dni danej grupy, a nie przez dni z leadami. Wzorzec: tak — 0,07 leada na dzień wolny (4 / 55) wobec 0,12 na roboczy (16 / 130); przy 20 leadach to sygnał, nie dowód. Bot: weekend 15%, święta 10% wszystkich leadów — **błąd:** wniosek przypadkiem dobry, ale porównał udziały zamiast średniej na dzień, a lead w święto w weekend trafił do obu grup.

![Odpowiedź bota przed zmianą: udziały 15% i 10%](../docs/img/slack-leady-dni-wolne.png)

### ✅ 11. Czy nowe artykuły zwiększają ruch?

Sprawdza pytanie spoza danych: artykuły z sitemapy nie trafiły do martów bota. Wzorzec: brak danych. Bot: „Brak danych o publikacjach artykułów […], więc nie da się ocenić wpływu nowych artykułów na ruch.”

![Odpowiedź bota: brak danych o publikacjach artykułów](../docs/img/slack-artykuly-ruch.png)

## Zmiana 2: ziarno tabel

**Problem:** błędy 8–10 mają jedną przyczynę — bot ignoruje ziarno tabel (co jest jednym wierszem), choć było w opisach tabel.
**Zmiana w prompcie:** sekcja „Ziarno tabel i liczenie”: każdą tabelę faktów agreguj osobno przed złączeniem, średnią na dzień licz przez dni kalendarzowe z `dim_date`, grupy dni porównuj rozłącznie, konwersja ponad 100% to błąd złączenia, przy mniej niż 10 zdarzeniach zaznacz małą próbę. Node wysyłający zamienia `**` na `*`.
**Komentarz:** 🧭 to dokładnie ten błąd, którego MetricFlow nie popełnia (encje i agregacja w ziarnie tabeli). Tu zatrzymuje go tylko reguła w prompcie — niedeterministycznie.

### ✅ 8. Sesje w deszczowe dni — ponowny test

Bot: „Dni deszczowe: *1,66 sesji* (123 sesje / 74 dni), dni nie-deszczowe: *1,74 sesji* (193 sesje / 111 dni). W deszczowe dni sesji jest nieco mniej.”

![Odpowiedź bota po zmianie: 1,66 wobec 1,74 sesji na dzień](../docs/img/slack-sesje-deszcz-po-poprawce.png)

### ✅ 5. Faktury i wpłaty — ponowny test

Bot: „Zafakturowaliśmy *33 948 PLN brutto*. Klienci zapłacili *33 947,99 PLN brutto*.” Reguła ze zmiany 1 działa też na kwotach brutto.

![Odpowiedź bota po zmianach: obie kwoty brutto](../docs/img/slack-faktury-wplaty-po-poprawce.png)

### ⚠️ 9. Konwersja sesji na leady — ponowny test

Bot: „*AI Assistant* – konwersja 33 % (1 z 3). Próba jest mała.” Złączenie naprawione (prawdziwe liczby), ale zwycięzcą jest kanał z 3 sesjami zamiast Organic Search.

![Odpowiedź bota po zmianie 2: AI Assistant 33% (1 z 3) z ostrzeżeniem](../docs/img/slack-konwersja-kanalow-po-poprawce.png)

### ✅ 10. Leady w weekendy i święta — ponowny test

Bot: „weekendy i święta: *0,08* leadów/dzień (4 leady w 53 dniach), dni robocze: *0,13* (16 w 124) […] mniej leadów. Uwaga – liczba leadów w grupie weekend/święta jest mała.” Metoda i wniosek zgodne; bot liczy dni do ostatniego leada (177), wzorzec do ostatniego dnia ruchu (185) — różnica 0,01.

![Odpowiedź bota po zmianie: 0,08 wobec 0,13 leada na dzień](../docs/img/slack-leady-dni-wolne-po-poprawce.png)

## Zmiana 3: lider z małej próby

**Problem:** w pytaniu 9 bot ostrzegał o małej próbie, ale i tak wskazywał kanał z 3 sesjami.
**Zmiana w prompcie:** w rankingu wskaźnika zwycięzcą może być tylko grupa z mianownikiem co najmniej 30; wyższy wynik z mniejszej próby bot wymienia osobno. Próg 30 to reguła kciuka, nie test istotności.
**Komentarz:** to ocena wiarygodności, nie liczenie — warstwa semantyczna by jej nie dodała; zostaje reguła w prompcie.

### ✅ 9. Konwersja sesji na leady — ponowny test

Bot: „*Organic Search* – 5 z 42 leadów, czyli *11,9 %*. *AI Assistant* miał wyższą konwersję (*33 %* = 1 / 3), ale tylko 3 sesje – próbka jest zbyt mała.” Drobna pomyłka w słowach: „5 z 42 leadów” zamiast „5 leadów z 42 sesji”.

![Odpowiedź bota po zmianie 3: Organic Search 11,9%, AI Assistant osobno jako mała próba](../docs/img/slack-konwersja-kanalow-mala-proba.png)

## Zmiana 4: mart na jednym ziarnie

**Problem:** reguły ziarna (zmiana 2) działają tylko wtedy, gdy model ich przestrzega — każde nowe pytanie o kanał albo dzień to kolejny SQL ze złączeniem faktów.
**Zmiana w modelu i prompcie:** mart `fct_source_daily` (dzień × source_medium: sesje, leady, wygrane, wpływy) — fakty zsumowane przed złączeniem, bez leadów testowych, testy ziarna i zgodności sum z faktami. Prompt kieruje do niego pytania o kanał i dzień; opisy kolumn bot czyta z `INFORMATION_SCHEMA`.
**Komentarz:** 🧭 to ta część pracy MetricFlow, którą da się przenieść do modelu: ziarno pilnuje dbt, nie prompt. Pierwsza wersja martu miała wiersze tylko w dniach ze zdarzeniami i pytanie 8 wróciło do błędu (wyżej); poprawka — wiersz na każdy dzień × źródło, z zerami.

### ❌ 🧭 8. Sesje w deszczowe dni — mart bez dni z zerami

Bot: „Deszczowe dni: *2,93 sesji* (123 sesje w 42 dni), dni bez deszczu: *2,69 sesji* (194 sesje w 72 dni).” — **błąd:** policzył tylko dni z wierszem w marcie, czyli z ruchem; wniosek znów odwrotny niż we wzorcu.

![Odpowiedź bota na marcie bez dni z zerami: 2,93 wobec 2,69](../docs/img/slack-sesje-deszcz-mart-bez-zer.png)

### ✅ 8. Sesje w deszczowe dni — ponowny test

Wzorzec po odświeżeniu danych: 1,66 (123 / 74) wobec 1,73 (194 / 112). Bot: „w deszczowe dni: ≈ *1,66 sesji* (123 sesji / 74 dni), w dni nie-deszczowe: ≈ *1,73 sesji* (194 sesje / 112 dni)” — zgodnie ze wzorcem.

![Odpowiedź bota na marcie z dniami bez zdarzeń: 1,66 wobec 1,73](../docs/img/slack-sesje-deszcz-mart.png)

### ✅ 9. Konwersja sesji na leady — ponowny test

Bot: „*Organic Search* – 11,9 % (5 z 42 sesji) – najlepsza konwersja przy liczbie sesji ≥ 30”, dalej pozostałe kanały z co najmniej 30 sesjami i osobno małe próby. Drobna pomyłka w zaokrągleniu: Organic Social 6,9% zamiast 6,8% (5 / 73). W tym samym przebiegu bot odpowiedział ponownie na starsze to samo pytanie i tam wskazał AI Assistant (1 z 3 sesji) jako lidera — wbrew regule ze zmiany 3; przykład niedeterminizmu promptu.

![Odpowiedź bota na marcie: Organic Search 11,9%, małe próby osobno](../docs/img/slack-konwersja-kanalow-mart.png)
