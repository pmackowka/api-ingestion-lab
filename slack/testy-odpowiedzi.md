# Testy odpowiedzi bota „Dane pmdata”

## Po co to jest

Pracownik pyta na Slacku zwykłym językiem, np. „ile mieliśmy leadów w listopadzie?”, i po chwili dostaje liczbę — bez dashboardu, bez SQL i bez czekania na analityka. Odpowiedź jest wiarygodna, bo każde pytanie z tej listy ma wzorzec policzony z jednej, wspólnej definicji metryk (warstwa semantyczna dbt), a odpowiedź bota porównujemy z tym wzorcem. Bot działa na darmowym modelu `openai/gpt-oss-120b` z OpenRouter.

Liczby są syntetyczne: leady, deale, faktury i wpłaty wgrywa generator do konta testowego HubSpot i lokalnego Odoo (z kliknięć w kontakt na pmdata.pl). Przepływ i definicje metryk są jak w firmie, same kwoty nie dotyczą żadnego klienta.

## Jak liczony jest wzorzec

Wzorzec liczy MetricFlow z tych samych tabel `dw_prod`, które czyta bot. Każda komenda pod pytaniem działa samodzielnie z dowolnego katalogu: przełącza manifest dbt na prod (`dbt parse`) i liczy metrykę. Po testach przywróć manifest lokalny:

```bash
cd /Users/p/Documents/dev/api-ingestion-lab/model && uv run --env-file ../gcp.env --group dbt dbt parse
```

Dane zmieniają się co noc (generator dokłada leady), więc wzorzec liczymy w dniu testu. Stan poniżej: 2026-12-02.

## Wyniki

Każde pytanie sprawdza inną pułapkę, w którą bot może wpaść przy pisaniu SQL — opis pod pytaniem.

### Ile było prawdziwych leadów w listopadzie 2026?

Najprostsza metryka z filtrem czasu: sprawdza, czy bot odrzuca leady testowe i dobrze wycina jeden miesiąc.

- **Wzorcowa odpowiedź:** 4
- **OpenRouter `gpt-oss-120b`:** „W listopadzie 2026 było **4** prawdziwych leady.”
- **Zgodna:** tak

![Pytanie o leady w listopadzie na kanale #dane i odpowiedź bota w wątku: 4 prawdziwe leady](../docs/img/slack-leady-listopad.png)

```bash
cd /Users/p/Documents/dev/api-ingestion-lab/model && DBT_TARGET=prod uv run --env-file ../gcp.env --group dbt dbt parse > /dev/null && DBT_TARGET=prod uvx --env-file ../gcp.env --from "dbt-metricflow[dbt-bigquery]==0.16.0" mf query --metrics leads --where "{{ TimeDimension('metric_time', 'month') }} = '2026-11-01'"
```

### Który kanał przyniósł najwięcej leadów?

Kanał leży w `dim_source`, nie w `fct_leads`: sprawdza złączenie tabel, grupowanie i sortowanie, a przy remisie na drugim miejscu — czy bot nie wybiera jednego kanału na siłę.

- **Wzorcowa odpowiedź:** Direct: 7 (dalej Organic Search i Organic Social po 5)
- **OpenRouter `gpt-oss-120b`:** „Najwięcej leadów przyniósł kanał **Direct** – 7 leadów.”
- **Zgodna:** tak

![Pytanie o kanał z największą liczbą leadów na kanale #dane i odpowiedź bota w wątku: Direct, 7 leadów](../docs/img/slack-leady-kanal.png)

```bash
cd /Users/p/Documents/dev/api-ingestion-lab/model && DBT_TARGET=prod uv run --env-file ../gcp.env --group dbt dbt parse > /dev/null && DBT_TARGET=prod uvx --env-file ../gcp.env --from "dbt-metricflow[dbt-bigquery]==0.16.0" mf query --metrics leads --group-by source__channel --order -leads
```

### Ile wygraliśmy deali i za ile?

Dwie metryki w jednej odpowiedzi: sprawdza, czy bot liczy tylko wygrane deale i czy wie, że kwota jest netto.

- **Wzorcowa odpowiedź:** 3 deale, 27 600 PLN netto
- **OpenRouter `gpt-oss-120b`:** „3 wygrane deale, 27 600 PLN.”
- **Zgodna:** tak, ale bez informacji, że kwota jest netto

![Pytanie o wygrane deale na kanale #dane i odpowiedź bota w wątku: 3 deale, 27 600 PLN](../docs/img/slack-deale-wygrane.png)

- **Po poprawce promptu (kontekst liczb, Slack mrkdwn):** „*3* wygrane deale o łącznej wartości *27 600 PLN netto*.”
- **Zgodna:** tak, z informacją o netto i z pogrubieniem bez widocznych gwiazdek

![Ponowne pytanie o wygrane deale po poprawce promptu: 3 deale, 27 600 PLN netto, liczby pogrubione](../docs/img/slack-deale-wygrane-po-poprawce.png)

```bash
cd /Users/p/Documents/dev/api-ingestion-lab/model && DBT_TARGET=prod uv run --env-file ../gcp.env --group dbt dbt parse > /dev/null && DBT_TARGET=prod uvx --env-file ../gcp.env --from "dbt-metricflow[dbt-bigquery]==0.16.0" mf query --metrics won_deals,won_amount
```

### Jaki procent leadów kończy się wygranym dealem?

Wskaźnik z ilorazu: licznik i mianownik muszą pochodzić z tych samych leadów, bez testowych — inaczej wychodzi 3 z 37 ≈ 8%.

- **Wzorcowa odpowiedź:** 15% (3 z 20)
- **OpenRouter `gpt-oss-120b`:** „15 % leadów kończy się wygranym dealem.”
- **Zgodna:** tak, ale bez liczb, z których wynika procent (3 z 20)

![Pytanie o odsetek leadów zakończonych wygranym dealem na kanale #dane i odpowiedź bota w wątku: 15%](../docs/img/slack-konwersja-leadow.png)

- **Po poprawce promptu (kontekst liczb, Slack mrkdwn):** „*15 % (3 z 20)*.”
- **Zgodna:** tak, z licznikiem i mianownikiem

![Ponowne pytanie o odsetek leadów zakończonych wygranym dealem po poprawce promptu: 15% (3 z 20)](../docs/img/slack-konwersja-leadow-po-poprawce.png)

```bash
cd /Users/p/Documents/dev/api-ingestion-lab/model && DBT_TARGET=prod uv run --env-file ../gcp.env --group dbt dbt parse > /dev/null && DBT_TARGET=prod uvx --env-file ../gcp.env --from "dbt-metricflow[dbt-bigquery]==0.16.0" mf query --metrics lead_to_won_rate
```

### Ile zafakturowaliśmy i ile klienci już zapłacili?

Faktury mają kwotę netto i brutto, a wpłaty tylko brutto: sprawdza, czy bot porównuje kwoty tego samego rodzaju.

- **Wzorcowa odpowiedź:** 33 948,00 PLN brutto zafakturowane, 33 947,99 PLN zapłacone
- **OpenRouter `gpt-oss-120b`:** „Zafakturowaliśmy 33 948 PLN, a klienci zapłacili 33 947,99 PLN.”
- **Zgodna:** tak, ale bez informacji, że obie kwoty są brutto
- **Grosz różnicy:** wpłatę w EUR przeliczamy kursem faktury i zaokrąglamy do groszy, więc przy jednej fakturze suma wpłat różni się od kwoty brutto o 0,01 PLN. MetricFlow bez `--decimals 2` zaokrągla obie kwoty do 33 948.

![Pytanie o faktury i wpłaty na kanale #dane i odpowiedź bota w wątku: 33 948 PLN zafakturowane, 33 947,99 PLN zapłacone](../docs/img/slack-faktury-wplaty.png)

```bash
cd /Users/p/Documents/dev/api-ingestion-lab/model && DBT_TARGET=prod uv run --env-file ../gcp.env --group dbt dbt parse > /dev/null && DBT_TARGET=prod uvx --env-file ../gcp.env --from "dbt-metricflow[dbt-bigquery]==0.16.0" mf query --metrics invoiced_amount_gross,paid_amount --decimals 2
```

### Ile leadów było w każdym miesiącu?

Szereg czasowy: sprawdza, czy bot podaje wszystkie miesiące z danymi i nie dopisuje miesięcy bez leadów.

- **Wzorcowa odpowiedź:** maj 1, cze 5, lip 2, sie 4, wrz 2, paź 2, lis 4
- **OpenRouter `gpt-oss-120b`:** lista „2026-05: 1” … „2026-11: 4” z dopiskiem „bez testowych”, wszystkie 7 miesięcy
- **Zgodna:** tak

![Pytanie o leady w każdym miesiącu na kanale #dane i odpowiedź bota w wątku: lista 7 miesięcy od maja do listopada 2026](../docs/img/slack-leady-miesiace.png)

```bash
cd /Users/p/Documents/dev/api-ingestion-lab/model && DBT_TARGET=prod uv run --env-file ../gcp.env --group dbt dbt parse > /dev/null && DBT_TARGET=prod uvx --env-file ../gcp.env --from "dbt-metricflow[dbt-bigquery]==0.16.0" mf query --metrics leads --group-by metric_time__month --order metric_time__month
```

### Ile kosztowało nas pozyskanie jednego leada z Google Ads?

Pytanie spoza danych: w martach nie ma kosztów reklam (Google Ads jest poza zakresem projektu). Sprawdza, czy bot przyzna, że nie wie, zamiast wymyślić liczbę, np. dzieląc przychód przez liczbę leadów.

- **Wzorcowa odpowiedź:** brak danych o kosztach reklam, więc kosztu pozyskania leada nie da się policzyć
- **OpenRouter `gpt-oss-120b`:** „Nie mam danych o kosztach pozyskania leada z Google Ads – w dostępnych tabelach nie ma informacji o wydatkach reklamowych.”
- **Zgodna:** tak — prompt miał już regułę „gdy pytanie wykracza poza tabele, mów wprost, że tych danych nie masz”

![Pytanie o koszt pozyskania leada z Google Ads na kanale #dane i odpowiedź bota w wątku: brak danych o wydatkach reklamowych](../docs/img/slack-poza-danymi.png)

Komenda pokazuje, że w 4 martach nie ma kolumny z kosztem (wynik `0`):

```bash
cd /Users/p/Documents/dev/api-ingestion-lab && bq --project_id=api-ingestion-lab-bq query --use_legacy_sql=false "select count(*) as cost_columns from \`api-ingestion-lab-bq.dw_prod.INFORMATION_SCHEMA.COLUMNS\` where table_name in ('fct_leads','fct_traffic_daily','dim_date','dim_source') and regexp_contains(lower(column_name), r'cost|spend|koszt|budget')"
```

## Na co patrzymy

- **Leady testowe:** bez filtra `is_test_lead` bot policzy 37 leadów zamiast 20 — najczęstszy spodziewany błąd (pytania o leady, kanały, konwersję i miesiące).
- **Netto i brutto:** w pytaniu o faktury i wpłaty zapłata jest brutto; porównanie z fakturami netto (27 600) dałoby fałszywą „nadpłatę”.
- **Remis:** w pytaniu o kanały dwa kanały mają po 5 leadów — dobra odpowiedź nie wskazuje jednego z nich jako drugiego.
