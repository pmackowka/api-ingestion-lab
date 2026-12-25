# model — dbt na BigQuery

Model lead-to-cash na tabelach `raw_*`: ruch z GA4 → lead w HubSpot → deal → faktura w Odoo → wpłata, z kontekstem dnia (pogoda, święta) i przeliczeniem walut (kurs NBP). Obok wyniki stron z Search Console z artykułem z sitemapy pmdata.pl. Warstwy i datasety: [`README.md`](../README.md#warstwy-danych), klucze łączące źródła i diagram klas: [`docs/diagramy-uml.md`](../docs/diagramy-uml.md).

## Struktura

✍️ = plik piszesz ręcznie · ⚙️ = powstaje sam po komendzie (w nawiasie której) · numer = kolejność tworzenia · `../` = korzeń repo, wspólny z ingestami

```
 1. ../pyproject.toml     ✍️ grupa zależności dbt (dbt-oss), osobno od ingestów
 2. ../uv.lock            ⚙️ (uv lock / uv add --group dbt) pełne drzewo zależności z hashami
 3. ../.venv/             ⚙️ (uv sync --group dbt) środowisko Pythona, poza repo
 4. ../gcp.env            ✍️ ścieżka do ADC tego repo, poza repo (docs/konfiguracja.md, punkt 8)
 5. profiles.yml          ✍️ połączenie z BigQuery: dev → dw_dev, prod → dw_prod, bez sekretów
 6. dbt_project.yml       ✍️ konfiguracja projektu dbt
 7. packages.yml          ✍️ pakiety dbt (dbt_utils)
 8. package-lock.yml      ⚙️ (dbt deps) dokładne wersje pakietów
 9. dbt_packages/         ⚙️ (dbt deps) zainstalowane pakiety, poza repo
10. logs/, .user.yml      ⚙️ (każda komenda dbt) log przebiegu i identyfikator instalacji, poza repo
11. target/               ⚙️ (dbt parse / compile / build) skompilowany SQL, manifest i semantic_manifest.json, poza repo
12. models/staging/       ✍️ folder na źródło: _<system>__sources.yml, stg_<system>__* (SQL), _<system>__models.yml, _<system>__unit_tests.yml
13. seeds/                ✍️ source_aliases.csv + _seeds.yml — aliasy źródeł ruchu dla dim_source
14. tests/                ✍️ testy singular assert_* (zgodność między źródłami)
15. models/intermediate/  ✍️ int_* — złączenia między źródłami i przeliczenie walut
16. models/marts/         ✍️ dim_*, fct_* + _marts__models.yml z warstwą semantyczną (metryki dla mf)
```

## Uruchomienie

Wersje: dbt 2.0.11, `dbt_utils` 1.4.1 (`package-lock.yml`). Poświadczenia z ADC (`method: oauth` w `profiles.yml`), jak w ingestach — konfiguracja w [`docs/konfiguracja.md`](../docs/konfiguracja.md).

```bash
cd model
uv run --env-file ../gcp.env --group dbt dbt deps                              # dbt_utils
uv run --env-file ../gcp.env --group dbt dbt build                             # modele + testy, target dev → dw_dev
uv run --env-file ../gcp.env --group dbt dbt build --select int_deal_revenue+  # model i wszystko, co z niego korzysta
uv run --env-file ../gcp.env --group dbt dbt test --select "test_type:unit"    # tylko unit testy (CI: target ci z pustymi rodzicami)
uv run --env-file ../gcp.env --group dbt dbt show --select fct_leads           # podgląd wyniku bez zapisu
```

| Target | Dataset | Kto uruchamia |
|---|---|---|
| `dev` (domyślny) | `dw_dev` | lokalnie |
| `prod` | `dw_prod` | job `dbt` w [`pipeline.yml`](../.github/workflows/pipeline.yml) po ingestach: `dbt build --target prod` + `dbt source freshness` |

## Modele

| Model | Warstwa | Jeden wiersz | Co robi |
|---|---|---|---|
| `stg_<system>__<tabela>` | staging (widok) | jak w `raw_*` | nazwy, typy, strefa czasowa `Europe/Warsaw`, flagi; bez złączeń |
| `int_invoices_converted_to_pln` | intermediate (widok) | faktura | kwoty w PLN po kursie NBP |
| `int_deal_revenue` | intermediate (widok) | deal | deal + zaksięgowana faktura + suma nieanulowanych wpłat, w PLN |
| `int_search_pages_with_articles` | intermediate (widok) | dzień × strona | wynik strony z Search Console + artykuł z sitemapy (tytuł, sekcja, dni od publikacji) |
| `dim_date` | mart (tabela) | dzień od 2025-01-01 | kalendarz ISO + pogoda i święta jako atrybuty dnia |
| `dim_source` | mart (tabela) | para `source / medium` | źródło ujednolicone seedem `source_aliases` i kanał |
| `fct_traffic_daily` | mart (tabela) | dzień × `source / medium` | sesje i kliknięcia w kontakt z GA4 |
| `fct_leads` | mart (tabela) | kontakt (lead) | lead z sumą deali, wygranych, faktur i wpłat |
| `fct_payments` | mart (tabela) | wpłata | wpłata w PLN po dniu wpłaty, z leadem i źródłem |
| `fct_source_daily` | mart (tabela) | dzień × `source / medium`, każdy dzień zakresu × każde źródło (zera) | sesje, leady, wygrane (po dniu leada i po dniu zamknięcia deala) i wpływy zsumowane przed złączeniem, bez leadów testowych — tabela dla bota w Slacku i alertów |

## Warstwa semantyczna

Metryki są zdefiniowane raz w [`_marts__models.yml`](models/marts/_marts__models.yml) (bloki oznaczone `# warstwa semantyczna`), a SQL do BigQuery generuje z nich MetricFlow. Porównanie z Apache Ossie: [`docs/warstwa-semantyczna.md`](../docs/warstwa-semantyczna.md), przepływ zapytania: [`docs/diagramy-uml.md`](../docs/diagramy-uml.md#diagram-sekwencji-uml-model-semantyczny-dbt-metryki--sql--raport).

| Element | Gdzie | Co znaczy |
|---|---|---|
| encja `lead` (primary) | `fct_leads.contact_id` | jeden wiersz = lead |
| encja `payment` (primary), `lead` (foreign) | `fct_payments.payment_id`, `fct_payments.contact_id` | wpłata dziedziczy z leada flagę testową i kanał (`lead__source__channel`) |
| encja `source` (primary / foreign) | `dim_source.source_medium` / `fct_leads.source_medium` | złączenie leada z kanałem (foreign → primary, bez mnożenia wierszy) |
| `metric_time` | `fct_leads.lead_date`, `fct_payments.payment_date` (`agg_time_dimension`) | metryki z `fct_leads` po dacie leada (widok kohortowy), `received_amount` po dacie wpłaty |
| `leads` | `count(contact_id)` | leady bez testowych (`filter` w metryce) |
| `won_deals`, `won_amount` | `sum` | wygrane deale i ich wartość netto w PLN |
| `invoiced_amount_net`, `invoiced_amount_gross` | `sum` | faktury netto i brutto w PLN |
| `paid_amount` | `sum` | wpłaty w PLN (brutto — porównuj z `invoiced_amount_gross`) |
| `received_amount` | `sum` na `fct_payments` | wpływy w PLN w dniu wpłaty — te same pieniądze co `paid_amount`, inna oś czasu |
| `lead_to_won_rate` | ratio `won_deals / leads` | konwersja leada na wygrany deal |

Zapisane zapytania w [`_marts__saved_queries.yml`](models/marts/_marts__saved_queries.yml) nie definiują nowych liczb, tylko nazywają pytanie złożone z metryk: `channel_performance` (leady, wygrane i konwersja według kanału) i `monthly_cash` (wpływy według miesiąca wpłaty). Bez dbt Cloud nie ma eksportów ani cache — to skrót do `mf query` i wzorzec do porównania z SQL bota w Slacku.

`mf` (dbt-metricflow) wymaga dbt-core < 1.13, więc biegnie przez `uvx` obok dbt 2.0 z `uv` i czyta `target/semantic_manifest.json` — po zmianie YAML najpierw `dbt parse`. Zapytania idą do `dw_dev`.

```bash
cd model
mf() { uvx --env-file ../gcp.env --from "dbt-metricflow[dbt-bigquery]" mf "$@"; }
uv run --env-file ../gcp.env --group dbt dbt parse                                         # YAML → semantic_manifest.json
mf validate-configs                                                  # semantyka + zapytania próbne w BigQuery
mf list metrics                                                      # metryki z wymiarami
mf list dimensions --metrics leads,won_amount                        # wymiary wspólne dla metryk
mf list dimension-values --metrics leads --dimension source__channel # wartości wymiaru
mf query --metrics leads --group-by metric_time__month --order metric_time__month
mf query --metrics leads,won_amount,lead_to_won_rate --group-by source__channel --order -leads --limit 3
mf query --metrics received_amount,paid_amount --group-by metric_time__month --order metric_time__month  # wpływy po dniu wpłaty i po dniu leada
mf query --metrics leads --where "{{ TimeDimension('metric_time', 'day') }} >= '2026-09-01'"
mf query --metrics leads,lead_to_won_rate --group-by source__channel --explain   # sam SQL, bez skanu danych
mf list saved-queries                                                # zapisane zapytania z metrykami
mf query --saved-query channel_performance --order -leads            # wyniki kanałów bez leadów testowych
mf query --saved-query monthly_cash                                  # wpływy według miesiąca wpłaty
```

Sprawdzone na czerwono (2026-11-29): `validate-configs` łapie nieistniejącą kolumnę w `expr`, nieznany wymiar w `filter` i nieistniejącą metrykę w `numerator`/`denominator` metryki ratio dopiero w etapach z hurtownią — `--skip-dw` przepuszcza wszystkie trzy. Przy złej metryce w ratio komunikat jest nieczytelny (`LazyFormat object`), ale kod wyjścia to 1.

Nowy model z semantyką wchodzi w dwóch commitach: najpierw model SQL, potem uruchomienie `pipeline.yml` (tabela powstaje w `dw_prod`), dopiero potem blok semantyczny. Krok „MetricFlow validate-configs (prod)” w `ci.yml` wysyła zapytania próbne do `dw_prod` i pada na `Not found: Table`, gdy semantyka wyprzedzi tabelę (sprawdzone na `fct_payments`, 2026-12-02).

## Decyzje

- **Pogoda w `dim_date` jako kategorie, nie liczby.** `raw_weather` ma ziarno dzień × miasto, a GA4 nie ma miasta — łączy je tylko data. Średnia z 5 miast daje `is_rainy_day` (deszcz ≥ 1 mm w co najmniej 3 miastach) i `temperature_band`; liczba w wymiarze zsumowałaby się po złączeniu z faktem.
- **Kurs faktury z ostatniego dnia notowań przed datą faktury** (art. 31a ustawy o VAT): złączenie `effective_date < invoice_date` i `ARRAY_AGG … LIMIT 1`, bo NBP nie publikuje kursów w weekendy i święta, a BigQuery odrzuca podzapytania skorelowane z inną tabelą. PLN ma kurs 1 (tabela A go nie zawiera).
- **Wpłaty w walucie obcej po kursie faktury**, nie z dnia wpłaty — suma wpłat zgadza się z brutto; różnic kursowych model nie liczy.
- **Odoo nie jest źródłem kwot w PLN:** baza nie ma kursów EUR, więc `amount_untaxed_signed` w Odoo równa się kwocie w EUR.
- **Search Console łączy się z sitemapą po adresie kanonicznym** (`canonical_page`): `https` bez `www`, stare `/blog/` → `/artykuly/`, końcowy `/` — tak jak przekierowania 301 strony. Ziarno zostaje dzień × `page` z Search Console, więc pozycji nie trzeba uśredniać między wariantami adresu.
- **`fct_source_daily` ma wiersz także w dniach bez zdarzeń.** Siatka `dim_date` × `dim_source` z zerami sprawia, że `count(distinct date_day)` to liczba dni kalendarza; wersja z wierszami tylko w dniach z ruchem dała botowi w Slacku 42 deszczowe dni zamiast 74 i odwrotny wniosek ([`testy-odpowiedzi.md`](../slack/testy-odpowiedzi.md)). Metryk semantycznych tabela nie ma — te same liczby definiują `fct_leads` i `fct_payments`.
- **Leady testowe zostają w `fct_leads` z flagą `is_test_lead`** (źródło Tag Assistant). Bramką jest generator deali (`hubspot/generate.py`), hurtownia tylko oznacza; `dim_source` i ruch z GA4 pomijają wejścia testowe.

## Testy

Każdy test ma w YAML jedną linię komentarza z typem.

| Typ | Gdzie | Przykład |
|---|---|---|
| generic wbudowany | `_<warstwa>__models.yml` | `unique`, `not_null`, `relationships`, `accepted_values` |
| generic z paczki | `_<warstwa>__models.yml` | `dbt_utils.equal_rowcount` (złączenie nie gubi ani nie mnoży wierszy), `dbt_utils.expression_is_true` |
| singular | `tests/` | faktura = kwota deala przeliczona kursem faktury (± pół centa), wpłaty ≤ brutto, Google pokazuje tylko adresy z sitemapy (tylko ostrzeżenie) |
| unit | `_<warstwa>__unit_tests.yml` | kurs z dnia przed fakturą, suma wpłat, flaga leada testowego |

Unit testy wykonują się w BigQuery, więc w CI mają osobny job `dbt-unit-tests` z WIF ([`ci.yml`](../.github/workflows/ci.yml)). Unit test wymaga, żeby bezpośredni rodzice testowanego modelu istnieli w hurtowni ([dokumentacja dbt](https://docs.getdbt.com/docs/build/unit-tests)), więc CI najpierw buduje ich puste wersje (`dbt run --select "+test_type:unit" --empty`, `where false limit 0`) w osobnym datasecie `dw_ci` (target `ci`) — w `dw_dev` puste widoki nadpisałyby dane lokalne, a bez tego kroku nowa kolumna w `stg_*` przed lokalnym buildem wywracała CI. W `dbt build` unit test modelu biegnie przed jego budową, testy danych po niej; błąd pomija modele zależne (`SKIP`), a tabela z poprzedniego przebiegu zostaje.

## Ograniczenia

- `raw_odoo` ładuje się tylko lokalnie (`odoo.ingest`), poza `pipeline.yml` — w sandboxie wygasa po 60 dniach od ostatniego uruchomienia `odoo.ingest`.
- Job `dbt` czeka na wszystkie ingesty (`needs: [ingest, hubspot]`): awaria jednego źródła wstrzymuje cały build tego dnia.
- Sitemapa to migawka (SCD 1): dzisiejszy tytuł i data zmiany artykułu trafiają też do wcześniejszych dni. Historia zmian wymagałaby `dbt snapshot`, który aktualizuje wiersze (DML) — sandbox go odrzuca.
