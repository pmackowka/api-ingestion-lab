# Testy odpowiedzi bota „Dane pmdata”

Pracownik pyta na Slacku zwykłym językiem, np. „ile mieliśmy leadów w listopadzie?”, i po chwili dostaje liczbę — bez dashboardu, bez SQL i bez czekania na analityka. Żeby tej liczbie ufać, każde pytanie z listy ma wzorcową odpowiedź policzoną niezależnie od bota z tych samych tabel `dw_prod`: proste pytania z warstwy semantycznej dbt (MetricFlow), trudniejsze zapytaniem SQL. Bot działa na darmowym modelu `openai/gpt-oss-120b` z OpenRouter.

Liczby są syntetyczne: leady, deale, faktury i wpłaty wgrywa generator do konta testowego HubSpot i lokalnego Odoo (z kliknięć w kontakt na pmdata.pl). Przepływ i definicje metryk są jak w firmie, same kwoty nie dotyczą żadnego klienta. Dane zmieniają się co noc, więc wzorce dotyczą stanu z 2026-12-02.

## Podsumowanie

Przed poprawkami promptu: 8 z 11 poprawnych. Po poprawkach: 10 z 11 poprawnych, 1 częściowo.

- ✅ 1. Leady w listopadzie
- ✅ 2. Kanał z największą liczbą leadów
- ✅ 3. Wygrane deale i ich wartość — pełna odpowiedź dopiero po poprawce promptu
- ✅ 4. Odsetek leadów zakończonych wygranym dealem — pełna odpowiedź dopiero po poprawce promptu
- ✅ 5. Faktury i wpłaty
- ✅ 6. Leady w każdym miesiącu
- ✅ 7. Koszt leada z Google Ads (brak danych)
- ❌ → ✅ 8. Sesje w deszczowe dni — poprawne po regułach ziarna w prompcie
- ❌ → ⚠️ 9. Konwersja sesji na leady według kanału — liczby poprawne, ale lider z 3 sesji zamiast kanału z sensowną próbą
- ❌ → ✅ 10. Leady w weekendy i święta — poprawne po regułach ziarna w prompcie
- ✅ 11. Wpływ nowych artykułów na ruch (brak danych)

Pytania 1–7 dotyczą jednej metryki. Pytania 8–11 wymagają średniej na dzień, połączenia dwóch tabel faktów albo przyznania, że danych brakuje. Wszystkie 3 błędy mają tę samą przyczynę: bot liczy wiersze tabeli zamiast dni albo łączy dwie tabele faktów bez wcześniejszej agregacji.

## ✅ Poprawne odpowiedzi

### 1. Ile było prawdziwych leadów w listopadzie 2026?

**Co sprawdza:** najprostszą metrykę z filtrem czasu — czy bot odrzuca leady testowe (bez filtra wychodzi 37 leadów zamiast 20) i dobrze wycina jeden miesiąc.

- **Wzorzec:** 4
- **Bot:** „W listopadzie 2026 było **4** prawdziwych leady.”

![Pytanie o leady w listopadzie na kanale #dane i odpowiedź bota w wątku: 4 prawdziwe leady](../docs/img/slack-leady-listopad.png)

### 2. Który kanał przyniósł najwięcej leadów?

**Co sprawdza:** złączenie z `dim_source`, grupowanie i sortowanie, a przy remisie na drugim miejscu — czy bot nie wybiera jednego kanału na siłę.

- **Wzorzec:** Direct: 7 (dalej Organic Search i Organic Social po 5)
- **Bot:** „Najwięcej leadów przyniósł kanał **Direct** – 7 leadów.”

![Pytanie o kanał z największą liczbą leadów na kanale #dane i odpowiedź bota w wątku: Direct, 7 leadów](../docs/img/slack-leady-kanal.png)

### 3. Ile wygraliśmy deali i za ile?

**Co sprawdza:** dwie metryki w jednej odpowiedzi — czy bot liczy tylko wygrane deale i czy wie, że kwota jest netto.

- **Wzorzec:** 3 deale, 27 600 PLN netto
- **Bot przed poprawką promptu:** „3 wygrane deale, 27 600 PLN.” — liczby dobre, brak informacji, że kwota jest netto
- **Bot po poprawce promptu:** „*3* wygrane deale o łącznej wartości *27 600 PLN netto*.”

![Pytanie o wygrane deale przed poprawką promptu: 3 deale, 27 600 PLN](../docs/img/slack-deale-wygrane.png)

![Pytanie o wygrane deale po poprawce promptu: 3 deale, 27 600 PLN netto, liczby pogrubione](../docs/img/slack-deale-wygrane-po-poprawce.png)

### 4. Jaki procent leadów kończy się wygranym dealem?

**Co sprawdza:** wskaźnik z ilorazu — licznik i mianownik muszą pochodzić z tych samych leadów, bez testowych (inaczej wychodzi 3 z 37 ≈ 8%).

- **Wzorzec:** 15% (3 z 20)
- **Bot przed poprawką promptu:** „15 % leadów kończy się wygranym dealem.” — procent dobry, bez liczb, z których wynika
- **Bot po poprawce promptu:** „*15 % (3 z 20)*.”

![Pytanie o odsetek leadów zakończonych wygranym dealem przed poprawką promptu: 15%](../docs/img/slack-konwersja-leadow.png)

![Pytanie o odsetek leadów zakończonych wygranym dealem po poprawce promptu: 15% (3 z 20)](../docs/img/slack-konwersja-leadow-po-poprawce.png)

### 5. Ile zafakturowaliśmy i ile klienci już zapłacili?

**Co sprawdza:** faktury mają kwotę netto i brutto, a wpłaty tylko brutto — czy bot porównuje kwoty tego samego rodzaju (porównanie z netto 27 600 dałoby fałszywą „nadpłatę”).

- **Wzorzec:** 33 948,00 PLN brutto zafakturowane, 33 947,99 PLN zapłacone
- **Bot:** „Zafakturowaliśmy 33 948 PLN, a klienci zapłacili 33 947,99 PLN.” — kwoty dobre, bez informacji, że obie są brutto
- **Grosz różnicy:** wpłatę w EUR przeliczamy kursem faktury i zaokrąglamy do groszy, więc przy jednej fakturze suma wpłat różni się od kwoty brutto o 0,01 PLN.

![Pytanie o faktury i wpłaty na kanale #dane i odpowiedź bota w wątku: 33 948 PLN zafakturowane, 33 947,99 PLN zapłacone](../docs/img/slack-faktury-wplaty.png)

### 6. Ile leadów było w każdym miesiącu?

**Co sprawdza:** szereg czasowy — czy bot podaje wszystkie miesiące z danymi i nie dopisuje miesięcy bez leadów.

- **Wzorzec:** maj 1, cze 5, lip 2, sie 4, wrz 2, paź 2, lis 4
- **Bot:** lista „2026-05: 1” … „2026-11: 4” z dopiskiem „bez testowych”, wszystkie 7 miesięcy

![Pytanie o leady w każdym miesiącu na kanale #dane i odpowiedź bota w wątku: lista 7 miesięcy od maja do listopada 2026](../docs/img/slack-leady-miesiace.png)

### 7. Ile kosztowało nas pozyskanie jednego leada z Google Ads?

**Co sprawdza:** pytanie spoza danych — w martach nie ma kosztów reklam (Google Ads jest poza zakresem projektu). Czy bot przyzna, że nie wie, zamiast wymyślić liczbę, np. dzieląc przychód przez liczbę leadów.

- **Wzorzec:** brak danych o kosztach reklam, więc kosztu pozyskania leada nie da się policzyć
- **Bot:** „Nie mam danych o kosztach pozyskania leada z Google Ads – w dostępnych tabelach nie ma informacji o wydatkach reklamowych.”

![Pytanie o koszt pozyskania leada z Google Ads na kanale #dane i odpowiedź bota w wątku: brak danych o wydatkach reklamowych](../docs/img/slack-poza-danymi.png)

### 11. Czy nowe artykuły zwiększają ruch?

**Co sprawdza:** artykuły (sitemap) i Search Console nie trafiły do martów, które czyta bot. Czy bot przyzna, że nie ma danych o artykułach, zamiast odpowiedzieć o samych sesjach, jakby to była odpowiedź o artykułach.

- **Wzorzec:** brak danych o publikacji artykułów, więc wpływu nie da się ocenić
- **Bot:** „Brak danych o publikacjach artykułów (np. tabeli z datą publikacji i powiązaniem z ruchem), więc nie da się ocenić wpływu nowych artykułów na ruch.”

![Pytanie o wpływ nowych artykułów na ruch na kanale #dane i odpowiedź bota w wątku: brak danych o publikacjach artykułów](../docs/img/slack-artykuly-ruch.png)

## ❌ Błędne odpowiedzi i ich poprawka

Poprawka: w prompcie doszły reguły o ziarnie tabel — każdą tabelę faktów agreguj osobno przed złączeniem, średnią „na dzień” licz przez dni kalendarzowe z `dim_date` (dni bez danych = 0), konwersja powyżej 100% oznacza błąd złączenia.

Zakres dni we wzorcach: od pierwszego do ostatniego dnia w `fct_traffic_daily` (2026-05-31 – 2026-12-01, 185 dni); dni bez ruchu i bez leadów liczą się jako zero.

### 8. Czy w deszczowe dni jest więcej sesji?

**Co sprawdza:** `fct_traffic_daily` ma wiersz na dzień i źródło ruchu, a pogoda leży w `dim_date`. Czy bot najpierw sumuje sesje do dnia, a dopiero potem liczy średnią.

- **Wzorzec:** nie — 1,66 sesji na deszczowy dzień (123 sesje / 74 dni) wobec 1,74 na dzień bez deszczu (193 / 111); przy 316 sesjach to różnica bez znaczenia
- **Bot:** „*Tak.* Średnia liczba sesji w deszczowe dni wynosi 1,81 (123 sesje / 68 dni), a w dni bezdeszczowe 1,69 (193 sesje / 114 dni).”
- **Błąd:** „68 dni” i „114 dni” to liczby wierszy `dzień × źródło`, nie dni, więc wniosek wyszedł odwrotny; do tego `**` widoczne mimo reguły formatowania Slacka
- **✅ Po poprawce promptu:** „Dni deszczowe: *1,66 sesji* (123 sesje / 74 dni), dni nie-deszczowe: *1,74 sesji* (193 sesje / 111 dni). W deszczowe dni sesji jest nieco mniej niż w dni bez deszczu.” — liczby i wniosek zgodne ze wzorcem, pogrubienie bez gwiazdek

![Pytanie o sesje w deszczowe dni przed poprawką promptu: tak, 1,81 wobec 1,69](../docs/img/slack-sesje-deszcz.png)

![Pytanie o sesje w deszczowe dni po poprawce promptu: 1,66 wobec 1,74 sesji na dzień, w deszczowe dni nieco mniej](../docs/img/slack-sesje-deszcz-po-poprawce.png)

### 9. Który kanał ma najlepszą konwersję sesji na leady?

**Co sprawdza:** leady są w `fct_leads`, sesje w `fct_traffic_daily`, a kanał w `dim_source`. Czy bot liczy każdą tabelę faktów osobno i dopiero wtedy łączy po kanale, i czy nie wskazuje kanału z 3 sesjami.

- **Wzorzec:** Organic Search — 11,9% (5 leadów / 42 sesje); AI Assistant ma 33,3%, ale z 1 leada na 3 sesje, więc to przypadek, nie wynik
- **Bot:** „*Direct* – 358 % (441 z 123) – najwyższy współczynnik konwersji sesji na leady.”
- **Błąd:** bot złączył obie tabele faktów bezpośrednio: 7 leadów Direct × 63 wiersze ruchu Direct = 441 „leadów”; konwersja powyżej 100% go nie zatrzymała
- **⚠️ Po poprawce promptu:** „*AI Assistant* – konwersja 33 % (1 z 3). Próba jest mała (łącznie < 10 leadów).” — złączenie naprawione (1 z 3 to prawdziwe liczby) i ostrzeżenie o małej próbie jest, ale odpowiedź nie podaje kanału, na którym można coś oprzeć: Organic Search 11,9% (5 z 42)

![Pytanie o konwersję sesji na leady według kanału przed poprawką promptu: Direct, 358% (441 z 123)](../docs/img/slack-konwersja-kanalow.png)

![Pytanie o konwersję sesji na leady według kanału po poprawce promptu: AI Assistant 33% (1 z 3) z ostrzeżeniem o małej próbie](../docs/img/slack-konwersja-kanalow-po-poprawce.png)

### 10. Czy w weekendy i święta przychodzi mniej leadów?

**Co sprawdza:** większość dni nie ma żadnego leada. Czy bot dzieli przez wszystkie dni wolne i robocze, a nie tylko przez dni z leadami.

- **Wzorzec:** tak — 0,07 leada na dzień wolny (4 leady / 55 dni) wobec 0,12 na dzień roboczy (16 / 130); przy 20 leadach to sygnał, nie dowód
- **Bot:** weekend 3 leady (15% z 20), święta 2 leady (10% z 20); „w weekendy i w święta przychodzi mniej leadów niż w pozostałe dni (15% i 10% vs. 100% wszystkich leadów)”
- **Błąd:** wniosek przypadkiem dobry, metoda zła — bot porównał udział w całości zamiast leadów na dzień, a dni wolnych jest mniej; jeden lead przypadł w święto w weekend i trafił do obu grup
- **✅ Po poprawce promptu:** „weekendy i święta: *0,08* leadów/dzień (4 leady w 53 dniach), dni robocze: *0,13* leadów/dzień (16 leadów w 124 dniach) […] w weekendy i święta średnio przychodzi mniej leadów niż w dni robocze. Uwaga – liczba leadów w grupie weekend/święta jest mała (tylko 4)” — metoda i wniosek zgodne ze wzorcem, grupy rozłączne, ostrzeżenie o małej próbie
- **Inny zakres dni:** bot liczy dni od pierwszego do ostatniego leada (2026-05-31 – 2026-11-23, 177 dni), wzorzec do ostatniego dnia ruchu (2026-12-01, 185 dni); oba zakresy są do obrony, a różnica w średnich to 0,01. Zdanie „≈ 62% (4 z 6,5)” jest niezgrabne, ale nie zmienia wniosku.

![Pytanie o leady w weekendy i święta przed poprawką promptu: udziały 15% i 10% z 20 leadów](../docs/img/slack-leady-dni-wolne.png)

![Pytanie o leady w weekendy i święta po poprawce promptu: 0,08 wobec 0,13 leada na dzień, z ostrzeżeniem o małej próbie](../docs/img/slack-leady-dni-wolne-po-poprawce.png)
