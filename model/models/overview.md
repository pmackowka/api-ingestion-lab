{% docs __overview__ %}
# api-ingestion-lab — model lead-to-cash

Model dbt w BigQuery od ruchu na stronie do pieniędzy na koncie: sesja w GA4 → lead w HubSpot → deal → faktura w Odoo → wpłata w PLN, z kontekstem dnia (pogoda, święta, kurs NBP). Ingest z 7 API i sitemapy, orkiestrację i bota w Slacku opisuje [README w repozytorium](https://github.com/pmackowka/api-ingestion-lab). Ta strona mówi, jak czytać dane.

## Od czego zacząć

Tabela dla pytań o kanały i dni to `fct_source_daily`: wiersz = dzień × `source / medium`, także z zerami. Kolumny sumujesz wprost, bez złączeń z innymi faktami. Pozostałe fakty (`fct_leads`, `fct_payments`, `fct_traffic_daily`) i wymiary (`dim_date`, `dim_source`) znajdziesz w **Models**, a metryki MetricFlow w **Metrics** i **Saved queries**. Skąd model bierze dane, pokazuje sekcja **Lineage** na stronie modelu.

## Warstwy

| Prefiks | Materializacja | Co robi |
|---|---|---|
| `stg_*` | widok | nazwy, typy i strefa czasowa `Europe/Warsaw` dla jednej tabeli `raw_*`, bez złączeń |
| `int_*` | widok | złączenia między źródłami i przeliczenie walut |
| `dim_*`, `fct_*` | tabela w `dw_prod` | wymiary i fakty, z których korzysta bot w Slacku i raport dnia |

GA4, Search Console i sitemapa to prawdziwe dane pmdata.pl. Leady, deale, faktury i wpłaty są syntetyczne: generator wgrywa je do konta testowego HubSpot i lokalnego Odoo.

---

Autor: Piotr Maćkówka · [pmdata.pl](https://pmdata.pl/?utm_source=dbt_docs&utm_medium=referral) · [licencja MIT](https://github.com/pmackowka/api-ingestion-lab/blob/main/LICENSE)
{% enddocs %}
