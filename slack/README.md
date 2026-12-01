# slack — pytania o dane w Slacku (n8n lokalnie)

Pytanie w języku naturalnym na kanale Slack → workflow n8n (instancja z repo `n8n-runtime`, Docker na Macu) → AI Agent pisze SQL na martach `dw_prod` → odpowiedź z liczbami w wątku. Później alerty z tych samych martów. Jak biegnie jedno pytanie: [`uml-diagram.md`](../uml-diagram.md#diagram-sekwencji-uml-pytania-o-dane-w-slacku-n8n-lokalnie-polling).

## Założenia

| Element | Ustalenie | Powód |
|---|---|---|
| Odbiór wiadomości | n8n co minutę pobiera nowe wiadomości z kanału (Slack: Channel → History) | lokalny n8n nie ma publicznego adresu, więc Slack nie wyśle do niego webhooka; porównanie z tunelem ngrok pod diagramem |
| Dostęp do BigQuery | osobne konto usługi `slack-reader`: odczyt tylko `dw_prod` + `bigquery.jobUser` | bezpieczeństwo z IAM, nie z promptu — agent nie zmieni danych i nie widzi `raw_*` |
| Zapytania | AI Agent pisze SQL na `fct_*` i `dim_*`, opisy tabel z `persist_docs` dbt | elastyczność bez listy gotowych zapytań |
| Model LLM | Claude Haiku 5.5 (`claude-haiku-5-5`), osobny klucz API w Console | tani do testów; model zmienia się w jednym nodzie |
| Sekrety | token bota, klucz `slack-reader`, klucz Anthropic — tylko w credentialach n8n | nic z sekretami w repo |
