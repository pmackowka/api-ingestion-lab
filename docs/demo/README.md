# Demo wideo

Materiały do filmu o repozytorium (ok. 2:50, lektor AI, obraz bez dźwięku). Wideo nie leży w repo.

| Plik | Co to |
|---|---|
| [`scenariusz.md`](scenariusz.md) | tabela ujęć (obraz, napis na ekranie, źródło nagrania), tekst lektora i liczby w filmie |
| [`napisy.srt`](napisy.srt) | napisy lektora wypalane w filmie (czasy z eksportu Vids z 2026-12-06; po zmianie lektora wygeneruj je od nowa) |
| [`demo.tape`](demo.tape) | nagranie terminala w [VHS](https://github.com/charmbracelet/vhs): ujęcie 2 (ingest NBP dwa razy z `count(*)`), 4 (`dbt build`) i 6 (`mf query`) w jednym pliku |

Ujęcia 1, 3, 5 i 8 to nagrania publicznych stron (README, przebieg `Pipeline` w GitHub Actions, dbt Docs, tabela „Połączenia”), a ujęcie 7 to Slack z odpowiedzią agenta. Żadne z nich nie ma pliku w repo.

## Ponowne nagranie terminala

Z korzenia repo, z działającym ADC (`docs/konfiguracja.md`):

```bash
set -a; . ./gcp.env; set +a
export GOOGLE_CLOUD_PROJECT=api-ingestion-lab-bq CLOUDSDK_COMPONENT_MANAGER_DISABLE_UPDATE_CHECK=1
vhs docs/demo/demo.tape -o demo-ujecia-terminal.mp4
```

Całość trwa ok. 2 minut i ma na początku ok. 10 s pustego ekranu. Segmenty: ujęcie 2 od ok. 0:10 do 0:54, ujęcie 4 od ok. 0:56 do 1:32, ujęcie 6 od ok. 1:38 do końca. `demo.tape` czeka stałe czasy (`Sleep`), bo `Wait` w VHS 0.12 nie widzi całego ekranu; przy dłuższym `dbt build` zwiększ `Sleep` w ujęciu 4. Ujęcie 4 przebudowuje `dw_dev`, ujęcie 2 przepisuje zakres `raw_nbp.exchange_rates_a` (idempotentnie), a ujęcie 6 czyta `target/semantic_manifest.json`, więc `dbt build` musi wyprzedzać `mf query`.

## Liczby w filmie

Stan na 2026-12-06. Sesje i leady rosną z każdym nocnym przebiegiem `pipeline.yml`, więc przy ponownym nagraniu lektora poprawiasz pod nowy wynik.

| Liczba w filmie | Skąd |
|---|---|
| 20 leadów, 3 wygrane transakcje, 27 600 zł netto; wyniki kanałów (Direct 7 leadów i 0 wygranych, Organic Social 5 i 8 000 zł, AI Assistant i Owned po 1 leadzie i 1 wygranej) | `mf query --saved-query channel_performance --order -leads` w `model/`, kontrola: `fct_leads` bez `is_test_lead` w `dw_prod` |
| Organic Search 5 leadów z 42 sesji (11,9%), AI Assistant 1 z 3 sesji (33%) | `sum(leads) / sum(sessions)` po `dim_source.channel` z `fct_source_daily`; odpowiedź agenta w ujęciu 7 jest niedeterministyczna, więc sprawdź ją z tym zapytaniem |
| 21 modeli, 130 testów, 6 testów jednostkowych (158 z 158) | podsumowanie `dbt build` w `model/` |
| sześć ingestów równolegle, 2–3 minuty | `.github/workflows/pipeline.yml` (macierz `ingest`) i czas ostatnich przebiegów: `gh run list --workflow pipeline.yml` |

Dane GA4, Search Console i sitemapy są prawdziwe, leady, deale, faktury i wpłaty syntetyczne (README w korzeniu, tabela „Połączenia”).
