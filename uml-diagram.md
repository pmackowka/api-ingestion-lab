# Diagram sekwencji UML: API → BigQuery → dbt → Slack

Przykład: nocny przebieg o 1:41, faktury uruchamiane ręcznie na Macu i pytanie do bota na Slacku. Opis projektu: [README](README.md).

```mermaid
sequenceDiagram
    actor A as Analityk
    participant O as :Orkiestrator
    participant IAM as :GoogleIAM
    participant I as :Ingest
    participant NBP as :APINBP
    participant OM as :OpenMeteo
    participant GA as :GA4DataAPI
    participant SC as :SearchConsoleAPI
    participant ND as :NagerDate
    participant PM as :pmdata.pl
    participant HG as :GeneratorHubSpot
    participant H as :HubSpot
    participant OG as :GeneratorOdoo
    participant OD as :Odoo
    participant BQ as :BigQuery
    participant D as :dbt
    participant AL as :Alert
    participant S as :Slack
    participant N as :n8n
    participant L as :OpenRouter
    actor U as UżytkownikSlacka

    Note over A,U: Etap 1: sześć ingestów, równolegle

    O-)O: cron 1:41 Europe/Warsaw albo ręczne uruchomienie
    Note over O: GitHub Actions (pipeline.yml), te same kroki ma DAG pipeline w Airflow
    O->>IAM: token konta ingest-runner (WIF, w Airflow ADC)
    IAM--)O: krótkotrwały token
    par kursy walut
        O->>I: nbp.ingest, ostatnie 7 dni
        I->>NBP: GET tabela A, okna do 93 dni
        NBP--)I: notowania albo 404
        opt są notowania
            I->>BQ: podmień zakres dat w raw_nbp
            BQ--)I: zapisano
        end
        I--)O: kod wyjścia
    and pogoda
        O->>I: weather.ingest, ostatnie 7 dni
        I->>OM: GET archiwum dla 5 miast
        OM--)I: pogoda dzienna
        I->>BQ: podmień zakres dat w raw_weather
        BQ--)I: zapisano
        I--)O: kod wyjścia
    and ruch
        O->>I: ga4.ingest, ostatnie 7 dni
        I->>GA: POST runReport (2 raporty, paginacja offset)
        GA--)I: ruch i kliknięcia w kontakt
        opt raport ma wiersze
            I->>BQ: podmień zakres dat w raw_ga4
            BQ--)I: zapisano
        end
        I--)O: kod wyjścia
    and wyszukiwanie
        O->>I: search_console.ingest, ostatnie 7 dni
        I->>SC: POST searchAnalytics/query (2 raporty, paginacja startRow)
        SC--)I: kliknięcia, wyświetlenia, pozycje
        opt raport ma wiersze
            I->>BQ: podmień zakres dat w raw_search_console
            BQ--)I: zapisano
        end
        I--)O: kod wyjścia
    and święta
        O->>I: holidays.ingest, ostatnie 7 dni
        I->>ND: GET święta PL, pełne lata
        ND--)I: święta
        I->>BQ: podmień pełne lata w raw_holidays
        BQ--)I: zapisano
        I--)O: kod wyjścia
    and artykuły
        O->>I: sitemap.ingest
        I->>PM: GET sitemapy i strony
        PM--)I: adresy, lastmod, JSON-LD
        I->>BQ: przeładuj raw_sitemap.pages
        BQ--)I: zapisano
        I--)O: kod wyjścia
    end

    Note over A,U: Etap 2: CRM, leady z kliknięć w kontakt

    O->>HG: hubspot.generate
    HG->>BQ: odczytaj kliknięcia w kontakt z raw_ga4
    BQ--)HG: dzień × źródło × zdarzenie
    HG->>H: utwórz właściwości, upsert kontaktów i deali
    H--)HG: ID rekordów
    HG->>H: powiąż deale z kontaktami
    H--)HG: powiązano
    HG--)O: kod wyjścia
    O->>I: hubspot.ingest
    I->>H: GET kontakty i deale (paginacja kursorem)
    H--)I: kontakty i deale z powiązaniami
    I->>BQ: przeładuj raw_hubspot.contacts, raw_hubspot.deals
    BQ--)I: zapisano
    I--)O: kod wyjścia

    Note over A,U: Etap 3: ERP, uruchamiany ręcznie na Macu (poza pipeline.yml)

    A->>OG: python -m odoo.generate
    OG->>BQ: odczytaj wygrane deale z raw_hubspot
    BQ--)OG: deal_key, kwota, data zamknięcia, e-mail
    OG->>OD: utwórz brakujących klientów, faktury i należne płatności
    OD--)OG: ID faktur i płatności
    OG--)A: podsumowanie
    A->>I: python -m odoo.ingest
    I->>OD: search_read faktur i płatności (paginacja offset)
    OD--)I: faktury i płatności
    I->>BQ: przeładuj raw_odoo.invoices, raw_odoo.payments
    BQ--)I: zapisano
    I--)A: liczba faktur i płatności

    Note over A,U: Etap 4: model i raport dnia

    opt ingesty i oba kroki HubSpot bez błędów
        O->>D: dbt build --target prod
        D->>BQ: odczytaj raw_*, zbuduj stg_*, int_*, dim_*, fct_*, uruchom testy
        BQ--)D: tabele, widoki, wyniki testów
        D--)O: kod wyjścia
        O->>D: dbt source freshness --target prod
        D->>BQ: sprawdź wiek danych w raw_*
        BQ--)D: wiek danych
        D--)O: kod wyjścia
    end
    O->>AL: slack.alert z listą jobów bez sukcesu
    alt któryś job nie skończył się sukcesem
        AL->>S: POST webhook: alarm z linkiem do przebiegu
        S--)AL: 200
    else wszystkie joby udane
        AL->>BQ: sumy z fct_source_daily za wczoraj
        BQ--)AL: sesje, leady, wygrane, wpływy albo brak wiersza
        alt jest wiersz za wczoraj
            AL->>S: POST webhook: raport dnia
            S--)AL: 200
        else brak wiersza
            AL->>S: POST webhook: alarm o braku danych
            S--)AL: 200
        end
    end
    AL--)O: kod wyjścia

    Note over A,U: Etap 5: pytanie o dane

    U-)S: pytanie na kanale #dane
    N-)N: harmonogram: co minutę
    N->>S: conversations.history od ostatniej wiadomości
    S--)N: nowe wiadomości
    opt jest nowe pytanie człowieka
        N->>BQ: opisy tabel i kolumn martów
        BQ--)N: opis schematu
        N->>L: pytanie, opis schematu
        L--)N: wywołanie narzędzia z zapytaniem SELECT
        N->>BQ: SELECT na dw_prod (konto tylko do odczytu)
        BQ--)N: wiersze
        N->>L: wynik zapytania
        L--)N: odpowiedź po polsku
        N->>S: chat.postMessage w wątku pytania
        S--)N: ok
        S-)U: odpowiedź z liczbami w wątku
    end
```
