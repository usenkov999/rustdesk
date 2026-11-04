# Сборка RustDesk под rd.usenkov.net

Ветка `usenkov` = upstream master + наши правки:

| где | что |
|---|---|
| `libs/hbb_common` → форк `usenkov999/hbb_common`, ветка `usenkov` | `RENDEZVOUS_SERVERS = rd.usenkov.net`, `RS_PUB_KEY` = ключ hbbs |
| `src/common.rs` `get_api_server_` | API по умолчанию `https://rdadm.usenkov.net` (админка тоже там; rd.usenkov.net внутри сети смотрит на Synology) |
| `src/common.rs` `read_custom_client` | `custom.txt` проверяется НАШИМ ключом подписи |
| `src/common.rs` `do_check_software_update` | проверка обновлений у rustdesk.com выключена |
| `.github/workflows/usenkov-build.yml` | генерируется `res/usenkov/gen-workflow.py`: Windows x64 + macOS |

Сборка: Actions → «usenkov: build Windows + macOS clients» → Run workflow.
Результат — релиз `usenkov` в этом репозитории.

Обновление от upstream: перебазировать ветку `usenkov` обоих репозиториев на
свежий upstream, обновить указатель подмодуля, перезапустить gen-workflow.py.
