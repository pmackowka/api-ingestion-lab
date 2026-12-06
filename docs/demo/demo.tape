Require uv
Require uvx
Require bq

Set Shell "zsh"
Set Width 1920
Set Height 1080
Set FontSize 24
Set Padding 40
Set Theme "Catppuccin Mocha"
Set TypingSpeed 45ms
Set Framerate 24

Hide
Type "PROMPT='$ ' && RPROMPT='' && clear"
Enter
Sleep 1s
Show

Sleep 1s
Type "uv run python -m nbp.ingest --project api-ingestion-lab-bq --lookback-days 7"
Sleep 500ms
Enter
Sleep 12s
Type@15ms "bq query --project_id api-ingestion-lab-bq --nouse_legacy_sql --format=pretty 'select count(*) as wiersze from raw_nbp.exchange_rates_a'"
Sleep 500ms
Enter
Sleep 8s
Type "uv run python -m nbp.ingest --project api-ingestion-lab-bq --lookback-days 7"
Sleep 500ms
Enter
Sleep 12s
Type@15ms "bq query --project_id api-ingestion-lab-bq --nouse_legacy_sql --format=pretty 'select count(*) as wiersze from raw_nbp.exchange_rates_a'"
Sleep 500ms
Enter
Sleep 8s

Hide
Type "clear && cd model"
Enter
Sleep 1s
Show
Sleep 1s
Type "uv run --group dbt dbt build"
Sleep 500ms
Enter
Sleep 32s
Sleep 4s

Hide
Type "clear"
Enter
Sleep 1s
Show
Sleep 1s
Type@20ms 'uvx --from "dbt-metricflow[dbt-bigquery]" mf query --saved-query channel_performance --order -leads'
Sleep 500ms
Enter
Sleep 20s
Sleep 4s
