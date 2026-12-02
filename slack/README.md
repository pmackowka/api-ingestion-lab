# slack — pytania o dane w Slacku (n8n lokalnie)

Pytanie w języku naturalnym na kanale Slack → workflow n8n (instancja z repo `n8n-runtime`, Docker na Macu) → AI Agent pisze SQL na martach `dw_prod` → odpowiedź z liczbami w wątku. Później alerty z tych samych martów. Jak biegnie jedno pytanie: [`uml-diagram.md`](../uml-diagram.md#diagram-sekwencji-uml-pytania-o-dane-w-slacku-n8n-lokalnie-polling).

![Workflow n8n: Co minutę → Ustal oldest → Pobierz nowe wiadomości (Slack) → Filtruj nowe pytania → Opisy martów (BigQuery) → Agent danych z modelem OpenRouter i narzędziem Zapytanie do dw_prod → Odpowiedz w wątku (Slack)](../docs/img/n8n-slack-workflow.png)

## Założenia

| Element | Ustalenie | Powód |
|---|---|---|
| Odbiór wiadomości | n8n co minutę pobiera nowe wiadomości z kanału (Slack: Channel → History) | lokalny n8n nie ma publicznego adresu, więc Slack nie wyśle do niego webhooka; porównanie z tunelem ngrok pod diagramem |
| Dostęp do BigQuery | osobne konto usługi `slack-reader`: odczyt tylko `dw_prod` + `bigquery.jobUser` | bezpieczeństwo z IAM, nie z promptu — agent nie zmieni danych i nie widzi `raw_*` |
| Zapytania | AI Agent pisze SQL na `fct_*` i `dim_*`, opisy tabel z `persist_docs` dbt | elastyczność bez listy gotowych zapytań |
| Model LLM | `openai/gpt-oss-120b` przez OpenRouter (darmowy) | 10 z 11 pytań testowych poprawnych, 1 z dobrymi liczbami i niepełną odpowiedzią, więc płatny model nie ma czego poprawić w liczbach; model zmienia się w jednym nodzie |
| Prompt agenta | reguły biznesowe (bez leadów testowych, netto i brutto), ziarno tabel (każdy fakt agregowany osobno, średnia na dzień kalendarzowy), kontekst liczb, „brak danych” zamiast zgadywania | bez reguł ziarna bot dzielił przez wiersze zamiast dni i mnożył leady w złączeniu |
| Sekrety | token bota, klucz `slack-reader`, klucz OpenRouter — tylko w credentialach n8n | nic z sekretami w repo |

## Ograniczenia

- Bot czyta tylko wiadomości wysłane na kanał `#dane`. Pytanie zadane w wątku zostaje bez odpowiedzi, bo Slack → Channel → History nie zwraca odpowiedzi w wątkach.
- Odpowiedź przychodzi po 1–2 minutach: n8n sprawdza kanał co minutę, a agent potrzebuje kilkudziesięciu sekund na zapytania do BigQuery.
- Bot widzi tylko 4 marty `dw_prod` (`fct_leads`, `fct_traffic_daily`, `dim_date`, `dim_source`). Artykułów, Search Console i kosztów reklam nie ma, więc na takie pytania odpowiada „brak danych”.

## Testy

Pytania testowe, wzorcowe odpowiedzi i wyniki bota przed i po poprawkach promptu: [`testy-odpowiedzi.md`](testy-odpowiedzi.md).
