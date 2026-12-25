# slack — pytania o dane w Slacku (n8n lokalnie)

Pytanie w języku naturalnym na kanale Slack → workflow n8n (instancja z repo `n8n-runtime`, Docker na Macu) → AI Agent pisze SQL na martach `dw_prod` → odpowiedź z liczbami w wątku. Osobno, bez n8n: raport dnia i alarm o nieudanym pipeline z `pipeline.yml` (sekcja „Alerty”). Jak biegnie jedno pytanie: [`uml-diagram.md`](../docs/diagramy-uml.md#diagram-sekwencji-uml-pytania-o-dane-w-slacku-n8n-lokalnie-polling).

![Workflow n8n: Co minutę → Ustal oldest → Pobierz nowe wiadomości (Slack) → Filtruj nowe pytania → Opisy martów (BigQuery) → Agent danych z modelem OpenRouter i narzędziem Zapytanie do dw_prod → Odpowiedz w wątku (Slack)](../docs/img/n8n-slack-workflow.png)

## Założenia

| Element | Ustalenie | Powód |
|---|---|---|
| Odbiór wiadomości | n8n co minutę pobiera nowe wiadomości z kanału (Slack: Channel → History) | lokalny n8n nie ma publicznego adresu, więc Slack nie wyśle do niego webhooka; porównanie z tunelem ngrok pod diagramem |
| Dostęp do BigQuery | osobne konto usługi `slack-reader`: odczyt tylko `dw_prod` + `bigquery.jobUser` | bezpieczeństwo z IAM, nie z promptu — agent nie zmieni danych i nie widzi `raw_*` |
| Zapytania | AI Agent pisze SQL na `fct_*` i `dim_*`, opisy tabel z `persist_docs` dbt | elastyczność bez listy gotowych zapytań |
| Model LLM | `openai/gpt-oss-120b` przez OpenRouter (darmowy) | 11 z 11 pytań testowych poprawnych po zmianach promptu, więc płatny model nie ma czego poprawić w liczbach; model zmienia się w jednym nodzie |
| Prompt agenta | reguły biznesowe (bez leadów testowych, netto i brutto), ziarno tabel (każdy fakt agregowany osobno, średnia na dzień kalendarzowy), kontekst liczb, „brak danych” zamiast zgadywania, w rankingu zwycięzca tylko z mianownikiem co najmniej 30 | bez reguł ziarna bot dzielił przez wiersze zamiast dni i mnożył leady w złączeniu |
| Sekrety | token bota, klucz `slack-reader`, klucz OpenRouter — tylko w credentialach n8n | nic z sekretami w repo |

## Ograniczenia

- Bot czyta tylko wiadomości wysłane na kanał `#dane`. Pytanie zadane w wątku zostaje bez odpowiedzi, bo Slack → Channel → History nie zwraca odpowiedzi w wątkach.
- Odpowiedź przychodzi po 1–2 minutach: n8n sprawdza kanał co minutę, a agent potrzebuje kilkudziesięciu sekund na zapytania do BigQuery.
- Bot widzi tylko 5 martów `dw_prod` (`fct_source_daily`, `fct_leads`, `fct_traffic_daily`, `dim_date`, `dim_source`); pytania o kanał i dzień liczy z `fct_source_daily`. Artykułów, Search Console i kosztów reklam nie ma, więc na takie pytania odpowiada „brak danych”.

## Konfiguracja

Jednorazowo, przed pierwszym uruchomieniem:

1. **Slack:** aplikacja wewnętrzna w workspace z zakresami bota `channels:history`, `channels:read`, `chat:write`; zainstaluj ją w workspace i zaproś bota na kanał (`/invite @<bot>`) — bez tego Channel → History zwraca `not_in_channel`. ID kanału: szczegóły kanału w Slacku, na dole okna.
2. **BigQuery:** konto usługi `slack-reader` z prawem `READER` tylko w datasecie `dw_prod` i rolą `bigquery.jobUser` w projekcie. Uprawnienie do datasetu nadaje się przez edycję jego listy dostępu (`bq add-iam-policy-binding -d` wymaga u Google dodania projektu do allowlisty):

   ```bash
   SA=slack-reader@api-ingestion-lab-bq.iam.gserviceaccount.com
   gcloud iam service-accounts create slack-reader --project=api-ingestion-lab-bq
   bq show --format=prettyjson api-ingestion-lab-bq:dw_prod > dw_prod.json   # dopisz do "access": {"role": "READER", "userByEmail": "<SA>"}
   bq update --source dw_prod.json api-ingestion-lab-bq:dw_prod && rm dw_prod.json
   gcloud projects add-iam-policy-binding api-ingestion-lab-bq --member=serviceAccount:$SA --role=roles/bigquery.jobUser --condition=None
   gcloud iam service-accounts keys create slack-reader.json --iam-account=$SA   # wklej do credentialu n8n, potem usuń plik
   ```

3. **n8n — credentiale:** Slack API (token bota `xoxb-…`) jako „Slack lab bot”, Google Service Account (klucz `slack-reader`) jako „BigQuery slack-reader”, OpenRouter (klucz API) jako „OpenRouter account”.
4. **n8n — workflow:** nowy workflow → menu `⋯` → **Import from File** → [`workflow.json`](workflow.json). W nodach „Pobierz nowe wiadomości” i „Odpowiedz w wątku” wstaw ID kanału w miejsce `<slack-channel-id>` i wybierz credentiale (plik ma tylko ich nazwy, bez ID i sekretów).

## Uruchomienie

- **Włączenie:** **Publish** w edytorze workflowu. Od tej chwili n8n co minutę sprawdza kanał, a pytanie wysłane na kanał (nie w wątku) dostaje odpowiedź w wątku po 1–2 minutach. Wyniki uruchomień: zakładka **Executions**.
- **Test bez publikacji:** pytanie na kanale, potem w ciągu 5 minut **Execute workflow**. Nieopublikowany workflow nie zapisuje znacznika ostatniej wiadomości, więc bierze wszystko z ostatnich 5 minut — pytanie zadane wcześniej w tym oknie dostanie drugą odpowiedź.
- **Wyłączenie:** strzałka obok **Publish** → **Unpublish** (albo `Cmd` + `U`). Stan na 2026-12-02: workflow wyłączony; sekrety zostają w credentialach n8n, więc pełne sprzątanie to usunięcie credentiali, klucza `slack-reader` i aplikacji Slacka.

## Pokaz na żywo

Workflow zostaje w n8n wyłączony, z podpiętymi credentialami. Przed pokazem:

1. Sprawdź, czy marty mają świeże dane: przepisuje je `pipeline.yml`, a w sandboxie BigQuery tabele wygasają po 60 dniach od zapisu. Harmonogram jest wstrzymany, więc włącz workflow i uruchom go ręcznie (`gh workflow enable pipeline.yml && gh workflow run pipeline.yml`), a po pokazie wyłącz (`gh workflow disable pipeline.yml`). Konto usługi bota też jest wyłączone: `gcloud iam service-accounts enable slack-reader@api-ingestion-lab-bq.iam.gserviceaccount.com --project=api-ingestion-lab-bq`.
2. Uruchom Docker Desktop i n8n: w repo `n8n-runtime` `docker compose up -d`, edytor na `http://localhost:5678`.
3. Włącz workflow (**Publish**) i odczekaj minutę: pierwszy przebieg odpowiada na pytania zadane od ostatniej publikacji i przesuwa znacznik ostatniej wiadomości w static data — od tej chwili każde pytanie dostaje jedną odpowiedź.
4. Zadaj na kanale `#dane` pytanie z [`testy-odpowiedzi.md`](testy-odpowiedzi.md), np. „Który kanał ma najlepszą konwersję sesji na leady?”, i pokaż wątek z odpowiedzią oraz przebieg w zakładce **Executions**.
5. Po pokazie: **Unpublish**.

Bez publikacji (**Execute workflow** w edytorze) kolejność jest odwrotna: najpierw pytanie na `#dane`, potem kliknięcie — wykonanie testowe biegnie raz i bierze pytania, które już są na kanale. Static data nie zapisuje się w wykonaniach testowych ([dokumentacja n8n](https://github.com/n8n-io/n8n-docs/blob/main/docs/build/code-in-n8n/cookbook/built-in-methods-and-variables-examples/getworkflowstaticdata.md)), więc każde kliknięcie zaczyna od znacznika z ostatniego opublikowanego przebiegu (bez znacznika: od 5 minut wstecz) i odpowiada ponownie na wszystkie pytania od tego momentu. Do pojedynczych testów to wystarcza; do pokazu — publikacja.

Darmowy model w OpenRouter może zniknąć z oferty — wtedy w nodzie „OpenRouter Chat Model” wybierz inny darmowy model i powtórz kilka pytań testowych.

## Alerty

Job `alert` w [`pipeline.yml`](../.github/workflows/pipeline.yml) biegnie po `ingest`, `generate-leads`, `hubspot` i `dbt`, także gdy któryś padł, i uruchamia [`alert.py`](alert.py):

| Wynik jobów | Wiadomość na `#dane` |
|---|---|
| wszystkie `success` | raport za wczoraj z `fct_source_daily`: sesje, leady, deale wygrane tego dnia (po dacie zamknięcia, netto), wpływy (brutto) |
| któryś `failure` albo `skipped` | alarm z nazwami jobów i linkiem do przebiegu — liczby w martach mogą być nieaktualne |
| wczorajszego dnia nie ma w marcie | alarm o braku danych |

- **GitHub Actions, nie n8n:** n8n stoi na Macu, więc nocny alert przyszedłby tylko przy włączonym komputerze; `pipeline.yml` biegnie w chmurze i zna wynik każdego joba (`needs.<job>.result`).
- **Awaria z wyników jobów, nie z dat w danych:** przy kilku sesjach dziennie dzień bez ruchu wygląda w danych jak dzień bez ingestu.
- **Bez progów odchyleń:** przy 0–7 sesjach i pojedynczych leadach alarm „spadek o X%” odpalałby się bez powodu; raport podaje liczby, ocenę zostawia człowiekowi.
- **Incoming Webhook zamiast tokenu bota:** sekret `SLACK_WEBHOOK_URL` w GitHub pozwala tylko pisać na jeden kanał. Bot n8n pomija te wiadomości (`bot_id` w „Filtruj nowe pytania”).
- **Konfiguracja:** w aplikacji „Dane pmdata” → Incoming Webhooks → Add New Webhook to Workspace → `#dane`; adres jako sekret repo `SLACK_WEBHOOK_URL` ([dokumentacja Slacka](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)).

```bash
uv run --env-file gcp.env python -m slack.alert --project api-ingestion-lab-bq --dry-run                 # raport za wczoraj bez wysyłki
uv run --env-file gcp.env python -m slack.alert --project api-ingestion-lab-bq --day 2026-10-15 --dry-run  # dzień z wpłatą
uv run python -m slack.alert --project x --failed-jobs ingest,dbt --run-url https://example.invalid --dry-run  # treść alarmu
```

## Testy

Pytania testowe, wzorcowe odpowiedzi i wyniki bota przed i po poprawkach promptu: [`testy-odpowiedzi.md`](testy-odpowiedzi.md).
