# Сборка RustDesk под rd.usenkov.net

Ветка `usenkov` = upstream master + наши правки:

| где | что |
|---|---|
| `libs/hbb_common` → форк `usenkov999/hbb_common`, ветка `usenkov` | `RENDEZVOUS_SERVERS = rd.usenkov.net`, `RS_PUB_KEY` = ключ hbbs |
| `src/common.rs` `get_api_server_` | API по умолчанию `https://rdadm.usenkov.net` (админка тоже там; rd.usenkov.net внутри сети смотрит на Synology) |
| `src/common.rs` `read_custom_client` | `custom.txt` проверяется НАШИМ ключом подписи |
| `src/common.rs` `do_check_software_update` | проверка обновлений у rustdesk.com выключена |
| `src/common.rs` `load_usenkov_settings` | только постоянный пароль (`verification-method`), без кнопки «Принять» (`approve-mode=password`), смена пароля запрещена |
| `src/common.rs` `ensure_agent_password`, `src/hbbs_http/sync.rs` | агент при первом запуске сам задаёт случайный пароль (24 символа) и шлёт h1 = sha256(пароль+соль) в sysinfo полем `usenkov_password_hash`; rdweb кладёт его в книги админов — вход в один клик |
| `.github/workflows/usenkov-build.yml` | генерируется `res/usenkov/gen-workflow.py`: Windows x64 + macOS + Linux x64 |

Сборка: Actions → «usenkov: build Windows + macOS + Linux clients» → Run workflow.
Результат — релиз `usenkov` в этом репозитории.

Обновление от upstream: перебазировать ветку `usenkov` обоих репозиториев на
свежий upstream, обновить указатель подмодуля, перезапустить gen-workflow.py.
