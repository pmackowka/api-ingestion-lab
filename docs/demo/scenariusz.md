# Demo api-ingestion-lab — scenariusz (wersja 2)

Maks. 3:00, lektor AI w Google Vids, obraz bez dźwięku. Dane: GA4, Search Console i sitemapa prawdziwe (własna strona), HubSpot i Odoo syntetyczne. Liczby z `dw_prod` na 2026-12-06.

| # | Czas | Obraz | Napis na ekranie | Źródło nagrania |
|---|---|---|---|---|
| 1 | 0:00–0:27 | README repo na GitHubie: opis i linia „Łańcuch: ruch i wyszukiwanie → lead w CRM → faktura w ERP → przychód w PLN”, powolne przewinięcie do niej | „Które źródło ruchu przynosi pieniądze?” | nagranie strony (Playwright) |
| 2 | 0:27–0:51 | terminal: `nbp.ingest` i po nim `bq query` z `count(*)` tabeli `raw_nbp.exchange_rates_a`, całość dwa razy z rzędu — ta sama liczba wierszy | „Dwa uruchomienia, ten sam stan tabeli” | VHS |
| 3 | 0:51–1:11 | GitHub Actions: przebieg `Pipeline`, graf jobów (6 ingestów → generate-leads → hubspot → dbt → alert) | „6 ingestów równolegle · 2–3 minuty” | nagranie strony (Playwright) |
| 4 | 1:11–1:33 | terminal: `dbt build`, kadr na podsumowaniu „Processed: 21 models \| 130 tests \| 1 seed \| 6 unit tests” i „158 total \| 158 success” | „21 modeli · 130 testów · 6 testów jednostkowych” | VHS |
| 5 | 1:33–1:43 | dbt Docs: `fct_source_daily`, graf lineage | — | nagranie strony (Playwright) |
| 6 | 1:43–2:15 | terminal: `mf query --saved-query channel_performance --order -leads`, tabela kanałów | „CRM i ERP: dane syntetyczne” | VHS |
| 7 | 2:15–2:41 | Slack `#dane`: pytanie o konwersję sesji na leady i odpowiedź agenta (czekanie wycięte); 6 s widoku Executions w n8n (graf wykonania agenta) | „Agent AI w n8n, zapytania do marta dw_prod” | zrzuty Slacka i n8n zestawione w ffmpeg |
| 8 | 2:41–2:52 | README repo: tabela „Połączenia” | — | nagranie strony (Playwright) |

Liczby w lektorze (skąd: `docs/demo/README.md`): 20 leadów bez testowych, 3 wygrane transakcje, 27 600 zł netto; Direct 7 leadów i 0 wygranych; Organic Social 5 leadów, 1 wygrana, 8 000 zł; AI Assistant i Owned po 1 leadzie i 1 wygranej; Organic Search 5 leadów z 42 sesji (11,9%, w lektorze „dwanaście procent”); AI Assistant 1 lead z 3 sesji (33%); odpowiedź agenta z 2026-12-06: „Organic Search – 12 % (5 z 42) – spełnia wymóg ≥ 30 sesji. AI Assistant – 33 % (1 z 3) – bardzo mała próba (< 10 zdarzeń)”; `dbt build` 21 modeli, 130 testów, 6 testów jednostkowych (158 z 158); przebiegi `pipeline.yml` trwają 1:38–3:02 (ostatnie osiem).

Dryf liczb: sesje i leady rosną z każdym nocnym przebiegiem, więc ujęcia 6 i 7 nagrywamy tego samego dnia, a liczby w lektorze poprawiamy pod to, co widać na nagraniu. Ujęcie 7: odpowiedź agenta jest niedeterministyczna — nagrać kilka prób, wybrać poprawną, lektora dopasować do niej.

Wymowa w Vids: „di-bi-ti” i „en-ejt-en” zapisane fonetycznie w tekście lektora; napisy wypalane w filmie biorą wersję poprawną („dbt”, „n8n”). Przed złożeniem filmu odsłuchać próbkę: „lead”, „CRM”, „ERP”, „Organic Search”, „AI Assistant”, „MetricFlow”; jeśli głos je przeinacza, dopisać wersję fonetyczną.

## Lektor

**1. Problem**
Ruch na stronie, lead w CRM, faktura w ERP: trzy systemy i nikt nie widzi całości. Biznes pyta o jedno: które źródło ruchu przynosi pieniądze, a nie tylko wejścia. To repo składa ten łańcuch w BigQuery, od sesji w GA4 po wpłatę w złotówkach. Dane z GA4 i Search Console są prawdziwe, CRM i ERP przykładowe.

**2. Ingest**
Źródło z datami pobiera okno dat, ładuje je do tabeli roboczej i podmienia zakres w tabeli docelowej. Uruchom to dwa razy, a stan będzie ten sam, bez duplikatów. Nawet w sandboxie BigQuery, który nie pozwala zmieniać wierszy.

**3. Automat**
Co noc GitHub Actions odświeża źródła w chmurze: sześć ingestów równolegle, generator leadów, ingest CRM, di-bi-ti i raport na Slacku. Zajmuje to dwie, trzy minuty. ERP działa lokalnie i ładuję go ręcznie. Gdy któryś krok padnie, zamiast raportu przychodzi alarm.

**4. dbt**
Di-bi-ti składa z tego model lead-to-cash: warstwy pośrednie i cztery fakty na wspólnych wymiarach. Jedna komenda buduje dwadzieścia jeden modeli i uruchamia sto trzydzieści testów oraz sześć testów jednostkowych. Osobny test pilnuje, żeby faktura netto zgadzała się z kwotą wygranej transakcji po przeliczeniu kursem.

**5. Dokumentacja**
Strona dokumentacji pokazuje, skąd bierze się każda liczba: od surowych tabel po fakt dzienny.

**6. Wynik**
Pytanie o kanały to jedno zapytanie MetricFlow, bez pisania kodu. Dwadzieścia leadów, trzy wygrane transakcje, dwadzieścia siedem tysięcy sześćset złotych netto. Direct ma najwięcej leadów, siedem, i żadnej wygranej. Organic Social pięć leadów, jedną wygraną, osiem tysięcy złotych. AI Assistant i Owned po jednym leadzie, oba wygrane. CRM jest syntetyczny, więc zwycięzca to przypadek. Liczy się to, że odpowiedź to jedno polecenie.

**7. Slack**
Inne pytanie zadaję po polsku na Slacku. Agent w en-ejt-en sam pisze zapytania do hurtowni i odpowiada z liczbami: Organic Search konwertuje sesje na leady na dwanaście procent, pięć leadów z czterdziestu dwóch sesji, i spełnia próg trzydziestu sesji. AI Assistant ma trzydzieści trzy procent, ale z trzech sesji, więc agent zaznacza bardzo małą próbę.

**8. CTA**
Każdy etap ma własny opis z uruchomieniem krok po kroku. Repo jest otwarte.
