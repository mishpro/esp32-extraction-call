# Пошаговый план MVP (S0 → S3)

Операционный порядок для агента-исполнителя. Каждый шаг: команда → ожидаемый результат → критерий «шаг закрыт».
Сервер и приложение — без VPS: стенд на станции, телефон ходит по LAN-IP.

---

## S0 — Окружение и железо

| # | Шаг | Команда / действие | Ожидаемый результат |
|---|---|---|---|
| 0.1 | JDK 17 | `sudo apt install -y openjdk-17-jdk-headless` | `java -version` → 17.x |
| 0.2 | Права на порт | `sudo usermod -aG dialout mish` + перелогин | `groups` содержит `dialout` |
| 0.3 | venv для железа | `uv venv .venv-tools && uv pip install esptool mpremote` | `.venv-tools/bin/esptool --help` |
| 0.4 | Подключить плату | USB → `ls -l /dev/ttyUSB*` | `/dev/ttyUSB0` (CP2102) |
| 0.5 | Опрос железа | `.venv-tools/bin/esptool --port /dev/ttyUSB0 chip_id` / `flash_id` | чип ESP32, размер флеша; результат → `plan/hardware-probe.md` |
| 0.6 | Прошивка uV 1.29.0 | скачать `ESP32_GENERIC-20260824-v1.29.0.bin` → `esptool --port /dev/ttyUSB0 erase-flash` → `esptool --port /dev/ttyUSB0 --baud 460800 write-flash 0x1000 <bin>` | плата перезагружается в REPL |
| 0.7 | REPL | `.venv-tools/bin/mpremote connect /dev/ttyUSB0 repl` | баннер MicroPython 1.29.0 |
| 0.8 | I²C-скан | скрипт: `I2C(0, sda=Pin(21), scl=Pin(22)).scan()` | видит `0x3c` |
| 0.9 | Экран | `ssd1306.py` (вендоренный) + `framebuf` → текст | на OLED видно строку |
| 0.10 | Кнопка | `Pin(4, Pin.IN, Pin.PULL_UP)` → чтение | LOW при нажатии |
| 0.11 | WiFi | скрипт подключения по SSID/PSK из `config.py` | `wlan.isconnected()` → True |

**S0 закрыт, когда:** REPL живой, экран рисует текст, кнопка читается, WiFi поднимается. Результаты — в `plan/hardware-probe.md`.

---

## S1 — Сервер

| # | Шаг | Что делаем | Проверка |
|---|---|---|---|
| 1.1 | Каркас | `server/pyproject.toml` (fastapi, uvicorn[standard], pydantic, pytest, pytest-asyncio, httpx, ruff) + `uv sync` | `uv run ruff check .` чисто |
| 1.2 | Модели | `app/models.py` по `plan/schema/messages.schema.json` | `pytest` на валидные/битые сообщения |
| 1.3 | Реестр | `app/registry.py`: `devices`/`apps`, сессии, last_seen | тест: две сессии разных ролей |
| 1.4 | Логи | `app/log.py`: JSON-строки, токен не пишем | тест: в логах нет `token` |
| 1.5 | Состояние | `app/state.py`: `last_press`/`last_status` → JSON-файл, атомарно | тест: перезапуск сервера сохраняет `last_press` |
| 1.6 | `/ws` | `app/main.py`: upgrade, hello-таймаут 10 с, лимит 4096, close 4400/4401/1011, ping 15 с, дедуп `seq` | тесты `test_hello`, `test_ping`, `test_dedupe` |
| 1.7 | Роутинг | `app/router.py`: press → ack(server) → партнёру → ack(delivered); status при смене живости | `test_press_flow` |
| 1.8 | Диагностика | `GET /api/status`, `GET /healthz` | `curl localhost:8000/api/status` → JSON |
| 1.9 | Симулятор | `tools/fake_device.py` (CPython, `websockets`): hello → press по таймеру → печать кадров | запустить против сервера, в логах `press` |

**S1 закрыт, когда:** `pytest` зелёный, `fake_device` подключается, получает `hello_ok`, шлёт `press`, сервер логирует и отвечает `ack`.

---

## S2 — Кнопка

| # | Шаг | Что делаем | Проверка |
|---|---|---|---|
| 2.1 | `frames.py` | чистые `build_frame`/`parse_frame`: маскирование, длины 7/16/64, сборка фрагментов, ping/pong | тест на CPython (`pytest`), без uV-импортов в ядре |
| 2.2 | `ws_client.py` | handshake + проверка `101`/`Sec-WebSocket-Accept` **до** чтения кадра; select.poll; reconnect §6 | подключается к серверу, шлёт `hello` |
| 2.3 | `proto.py` | сборка/разбор сообщений | round-trip тест |
| 2.4 | `button.py` | BTN1 GPIO4, pull-up, debounce 30–50 мс | нажатие даёт одно событие |
| 2.5 | `display.py` | один экран: статус-бар `WS:OK APP:ON 12:34:56` + `STATE:` + метка времени | текст на OLED |
| 2.6 | `state.py` | BOOT/OFFLINE/ARMED/SENT/WAIT_ETA/NO APP/AUTH FAIL | переходы видно на экране |
| 2.7 | `main.py` | wifi → ws → цикл: читаем кнопку, шлём `press`, ждём `ack` | — |
| 2.8 | Заливка | `mpremote fs cp` для всех модулей + `config.py` | нажатие → `press` в логах сервера, экран `SENT` |

**S2 закрыт, когда:** реальная плата шлёт `press`, получает `ack`, экран показывает `SENT`/`WAIT ETA`, статус-бар отражает живость WS и приложения.

**Прогресс (2026-11-26): S2 закрыт.** `frames.py`, `proto.py`, `ws_client.py`, `button.py`, `display.py`, `state.py`, `net.py`, `main.py` — 232 теста на CPython. На реальной плате: WiFi 2.4 ГГц, handshake, `hello_ok`, `press → ack(server) → ack(delivered)`, экран 128×64 показывает `WAIT ETA`, `pong` держит сессию. Грабли uV 1.29 — в `hardware-probe.md`.

---

## S3 — Приложение

| # | Шаг | Что делаем | Проверка |
|---|---|---|---|
| 3.1 | Каркас | `app/` Gradle wrapper, AGP 9.6, Kotlin, Compose, minSdk 26, target/compile 36, OkHttp 5.5.1 | `./gradlew assembleDebug` |
| 3.2 | Хранилище | `SecureStore`: `app_id` (8 hex), токен — `EncryptedSharedPreferences` | значение переживает перезапуск |
| 3.3 | Протокол | `Protocol.kt` — разбор/сборка по схеме | unit-тест на примерах |
| 3.4 | WS-клиент | `WsClient`: `hello` первым кадром, `pong` на `ping`, reconnect §6 (макс 60 с) | подключается к `ws://<LAN-IP>:8000/ws` |
| 3.5 | Сервис | `SignalService` (foreground), WS внутри, наружу `StateFlow` | сервис живёт при сворачивании |
| 3.6 | Уведомления | каналы `signals` (HIGH) и `status` (LOW), `POST_NOTIFICATIONS` | уведомление появляется |
| 3.7 | UI | статус WS, статус кнопки (`online/state`), список нажатий (метка сервера + кнопка) | нажатие видно в списке |
| 3.8 | Сборка на телефон | `./gradlew installDebug` (adb) | приложение на телефоне |

**S3 закрыт, когда:** нажатие кнопки → уведомление на телефоне, приложение шлёт `ack(delivered)`, кнопка показывает `WAIT ETA`.

**Прогресс (2026-11-26): 3.1–3.8 готовы, MVP S0–S3 замкнут.** 52 JVM-теста. Эмулятор API 36 и реальный CMF Phone 1 (`A015`, Android 16): `WS: connected`, сервис `specialUse` (`isForeground=true`, `types=0x40000000`), уведомление `signals` при нажатии в фоне и с погашенным экраном, `ack(delivered)` в логе сервера. На телефоне: `POST_NOTIFICATIONS`, Doze-whitelist, 8 нажатий при `Dozing` — все подтверждены. Дальше S4 (timer/cancel) и S6 (FCM).

---

## S4 — обратный путь: timer / cancel

**Прогресс (2026-11-26): S4 закрыт.** Сервер: `timer`/`cancel` с `deadline_t`, дедуп `seq`, `ack(server)` → `ack(delivered)`, `remaining_s`, персистенция `last_timer`, `asyncio`-задача `COUNTDOWN → ARRIVED` по дедлайну (кнопка сама о прибытии не сообщает) и восстановление отсчёта при реконнекте. Кнопка: `COUNTDOWN`/`ARRIVED`, `LEFT HH:MM:SS`, дедлайн в NVS (`store.py`, переживает перезагрузку), нажатие в `COUNTDOWN` игнорируется, в `ARRIVED` — новый вызов. Приложение: пресеты 15/30/60 мин + поле минут, ожидание `ack` 10 с, «Cancel timer», локальный тик и «Time is up.». Проверено на эмуляторе API 36 и реальной плате (`fw 0.2.0-s4`). Тесты: сервер **67**, кнопка **222**, приложение **66**.

---

## S6 — FCM: вызов при убитом приложении

**Прогресс (2026-11-27): S6 закрыт.** Протокол v1.1: §4.10 `register_push` (идемпотентно, без `seq`/`ack`), `press` дублируется FCM data-сообщением (`device_id` вместо зарезервированного `from`). Сервер: токен в `state.json` (не логируется), `UNREGISTERED` удаляет регистрацию, отправка всегда параллельно с WS (at-least-once), ошибка FCM не влияет на `ack`; без `FCM_CREDENTIALS` — WS-only; FCM HTTP v1: JWT-bearer через `httpx` + `google-auth` (без Admin SDK и `requests`). Приложение: `PushService`, общий `PressHandler` с WS (дедуп `(from, seq, t_epoch)`), `AckQueue` для `ack(delivered)` после пробуждения, `ensureStarted` без перезапуска живой сессии. Проверено на эмуляторе API 36: убитое приложение → push → уведомление → `ack(delivered)` за ~1.45 с. Тесты: сервер **76**, приложение **72**. Ограничение платформы: `force-stop` блокирует FCM.

---

## S5 — провижининг по SoftAP: QR + приложение

**Решение (ADR-0024):** вместо BLE — точка доступа на плате, QR с `WIFI:`-payload на OLED и один HTTP-эндпоинт; приложение — HTTP-клиент. Captive portal не делаем: единственный клиент — наше приложение, браузерный сценарий вне рамок.

### Поток

1. BTN1 удержана 1.5–2 с при подаче питания → setup-режим: AP `NC-<device_id>` (WPA2, пароль на сессию), на OLED — QR и PIN.
2. QR сканируется **системной камерой** телефона → телефон подключается к AP (пароль вводить не нужно).
3. Приложение: `GET http://192.168.4.1/` → форма (домашний SSID, PSK, host, port, token, PIN) → `POST /config`.
4. Плата: валидация, атомарная запись `config.json` (temp + rename), `SAVED`, ребут.
5. Обычная загрузка: STA + WS; AP и HTTP-сервер не подняты. Протокол WS не меняется.

### Прошивка

| Компонент | Содержание |
|---|---|
| boot | `button.setup_requested()`: BTN1 удержана 1.5 с при старте → setup; иначе обычный режим |
| `setup.py` | `network.AP_IF` (WPA2), пароль 8 символов из `os.urandom`, PIN 6 цифр, HTTP-сервер, таймаут 5 мин → ребут |
| `qr.py` | порт QR-энкодера Nayuki (MIT): byte mode, версии 1–10, ECC L/M/Q/H; 675 матриц сверены с эталоном |
| `config_store.py` | валидация + атомарная запись `config.json` (temp + rename), fallback на `config.py` |
| HTTP | `GET /` → `{device_id, fw, configured, timeout_s}`; `POST /config` → PIN, валидация (SSID 1…32, PSK 8…63, порт 1…65535, токен 1…128), тело ≤ 2 КБ, 3 попытки PIN |
| экран | QR v3-M + PIN справа (`x=8`, quiet zone 8 px), `0xD5=0xF0`; текстовая страница по BTN1 |
| версия | `0.3.0-s5` |

### QR — риск снят (ADR-0025)

Payload 37 байт (`WIFI:T:WPA;S:NC-64f5f24c;P:<8>;;`) → QR v3-M, 29×29 модулей, 58×58 px при 2 px на модуль.

Spike на живой плате: 8 конфигураций (v2-L 50×50 / v3-M 58×58 × контраст `0x8F`/`0x40` × частота развёртки `0xD5` `0x80`/`0xF0`). Распознались **только** варианты с `0xF0`; контраст и версия символа не влияли. Тёмный (инвертированный) QR не читается вообще.

**Итог:** setup-экран выставляет `0xD5 = 0xF0` (максимальная частота развёртки), светлый фон, QR v3-M с PIN справа. QR — основной путь, текстовая страница (SSID, пароль, IP, PIN) — fallback по BTN1 на 30 с.

### Приложение

- Экран «Setup button»: `GET http://192.168.4.1/` с коротким таймаутом; если ответил — «Кнопка в режиме настройки», иначе инструкция про BTN1 и QR.
- Форма: SSID текстом (сканирование сетей не делаем — лишние разрешения), PSK, адрес сервера (префилл из поля/BuildConfig), токен (из `SecureStore`), PIN.
- `POST /config` через OkHttp, прогресс и результат, подсказка вернуть домашний WiFi.
- Новых разрешений нет: QR читает системная камера, приложение только ходит по HTTP.

### Тесты

- CPython: валидация конфига, PIN-попытки, парсер HTTP, атомарная запись.
- Ноутбук: `nmcli` → AP платы, `curl` GET/POST, проверка `config.json` через `mpremote`, ребут → `hello_ok` в логе сервера.
- Телефон: QR камерой, приложение, сохранение, ребут и возврат в домашний WiFi — **выполнено 2026-12-01**; отдельный E2E на точку доступа телефона не понадобился.
- Негатив: неверный PIN, короткий PSK, битый/огромный JSON, обрыв питания посреди записи, таймаут.
- Регрессия: обычная загрузка, нажатие, таймер, память.

### Риски

| Риск | Митигация |
|---|---|
| ~~QR не читается с OLED~~ | **Снят**: `0xD5=0xF0` + светлый фон, проверено камерой CMF Phone 1 (ADR-0025); текстовая страница — fallback |
| Android не переключается на сеть без интернета | QR через камеру сработал; в приложении — подсказка и повтор; `bindProcessToNetwork` не понадобился |
| ~~Камера Nothing OS не понимает `WIFI:`~~ | **Снят**: камера/Google-объектив распознаёт `WIFI:T:WPA;…` |
| ~~`network.AP_IF` в прошивке 1.29~~ | **Снят**: WPA2-точка работает на 1.29.0 |
| Потеря конфига при обрыве питания | temp + rename, старый файл остаётся |
| Точка висит без присмотра | пароль и PIN на сессию, 3 попытки PIN, таймаут 5 мин → ребут со старым конфигом |

**DoD:** конфиг меняется без USB; после сохранения кнопка сама поднимает домашний WiFi и подключается к серверу; обычный режим не изменился.

**Проверено 2026-12-01 (CMF Phone 1, реальная плата):** удержание BTN1 при подаче питания → AP + QR; QR считан камерой с первого раза, текстовый fallback не понадобился; `GET /` → форма → `POST /config` → `SAVED`; плата перезагрузилась, `hello_ok` с `fw=0.3.0-s5` через ~5 с; тестовое нажатие → уведомление и запись в списке; `ack(delivered)` за 175 мс. Тесты: сервер 76, кнопка 290 (+1 skipped), приложение 85, схема 14/14.

---

## Порядок и правила

1. S1 → S2 → S3 строго: каждый следующий этап проверяет предыдущий на стенде.
2. Перед коммитом — `code-review`; коммит с обоснованием — `contextual-commits`.
3. Скиллы по этапам — `plan/skills.md`.
4. Секреты (SSID/PSK/токены) — только локально, в `.gitignore`: `secrets.json`, `*.secret`, `device/config.py`.
5. Всё, что выходит за рамки MVP (`timer`, провижининг, FCM, питание), — S4…S8, отдельными шагами.

## Вне MVP (не делаем сейчас)

Питание и deep sleep; кнопка «стоп»; домен/TLS; авторизация включением. Провижининг по SoftAP — S5 (запланирован), FCM — S6 (закрыт 2026-11-27).
