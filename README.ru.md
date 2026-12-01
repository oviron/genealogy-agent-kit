<div align="center">

<img src="assets/hero-banner.png" alt="genealogy-agent-kit — Превратите любого ИИ-агента в строгого архивного исследователя" width="100%" />

<br />
<br />

[English](README.md) &nbsp;|&nbsp; **Русский**

<br />

[![Release](https://img.shields.io/badge/release-v0.2.5-c89b3c?style=for-the-badge)](CHANGELOG.md)
[![CI](https://img.shields.io/github/actions/workflow/status/oviron/genealogy-agent-kit/ci.yml?branch=main&style=for-the-badge&label=CI)](https://github.com/oviron/genealogy-agent-kit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-38b2ac?style=for-the-badge)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero%20(stdlib)-2e7d32?style=for-the-badge)](pyproject.toml)

[![Любой ИИ-клиент](https://img.shields.io/badge/ИИ--клиенты-Claude%20%C2%B7%20Codex%20%C2%B7%20Antigravity%20%C2%B7%20Kimi%20%C2%B7%20Qwen%20%C2%B7%20Local-1e293b?style=flat-square)](skills/research-team/SKILL.md)
[![Любая страна](https://img.shields.io/badge/География-Любая%20страна%20%2B%20паки-1e293b?style=flat-square)](skills/genealogy-research/packs/PACK_TEMPLATE.md)
[![GEDCOM 5.5.1](https://img.shields.io/badge/Экспорт-GEDCOM%205.5.1%20%C2%B7%20HTML%20%C2%B7%20Markdown-1e293b?style=flat-square)](skills/genealogy-records/SKILL.md)
[![Приватность](https://img.shields.io/badge/Приватность---public%20редакция-1e293b?style=flat-square)](skills/genealogy-research/reference/access-and-privacy.md)
[![Веб-атлас](https://img.shields.io/badge/Веб--атлас-genealogy--atlas-8e3b2e?style=flat-square)](https://github.com/oviron/genealogy-atlas)

</div>

---

**`genealogy-agent-kit`** — открытый инструментарий, **независимый от конкретной ИИ-модели и страны**, который превращает любого кодинг-агента в дисциплинированного архивного исследователя с доказательным подходом.

Проект вырос из разбора реальной 16-часовой мультиагентной архивной сессии (7 800+ ходов, 37 компакций контекста, ~1 ГБ сканов в чате) и прошёл обкатку в 6 боевых исследовательских спринтах. Вместо хрупких промптов «на честном слове» он даёт **механические предохранители**, **CLI без единой внешней зависимости (`genkit`)**, модульные **Agent Skills** и **подключаемые региональные паки архивов**.

Инструмент не ограничивается датами «родился — женился — умер»: он системно **ищет новые, неизвестные заранее источники за пределами готовых паков** (газеты, справочники, музеи, учебные и заводские фонды, некрополи) и собирает **полную биографию человека** — адреса, переезды, работу, учёбу, службу, награды, упоминания в прессе, фотографии, могилу и круг общения (**FAN club** — свидетели, восприемники, коллеги, соседи).

---

## Почему обычный чат с ИИ ломается в генеалогии

| Типичная поломка в обычном чате | Как это решает `genealogy-agent-kit` |
|---|---|
| **Взрыв контекста от сканов:** главный агент читает сотни полных листов → десятки компакций и сгоревшие токены | **Контекстный файрвол:** Fetcher складывает кадры (`genkit intake`), дешёвый **слепой чтец** просеивает полосы, Судья смотрит только кропы (`genkit crop`), а хуки Claude механически блокируют чтение сырых сканов. |
| **Туннельное зрение:** одна удачная плёнка съедает 10 часов, остальные 5 веток семьи стоят мёртвым грузом | **Портфельная доска анти-туннелирования:** `genkit next` держит таймбокс по каждой ветке, очередь `ready_queue`, блокеры, а `log-search --minutes` возвращает `rotation_required` с жёстким порогом `1.5×`. |
| **Ложные «не найдено» и склейка однофамильцев:** совпадение ФИО объявляется фактом, пустой OCR — доказательством | **Доказательные ворота (GPS):** `genkit validate` требует `verified_by != found_by` для ключевых выводов, точные границы кадров для отрицательных поисков и ≥2 независимых признака (`link_basis`) для прессы и справочников. |
| **Только «сухие даты» и только известные сайты:** агент ходит по одному списку порталов за метриками | **Source Discovery и полная биография:** 8-уровневая лестница хранителей для поиска новых баз вне `packs/`, 12 фасетов биографии через `genkit add-event` и аудит `genkit coverage --fan`. |
| **Рассинхрон 6 файлов и битый GEDCOM:** ручная правка `people.md`, `STATUS.md`, `tree.ged`, `tree.html` плодит битые ссылки | **Единый канон в JSON → детерминированная сборка:** правки идут только в `data/` через `genkit`; `tree.ged` (GEDCOM 5.5.1), интерактивный `tree.html`, `people.md`, `sources.md` и `BOARD.md` собираются командой `genkit build`. |
| **Утечка данных живых родственников:** при публикации древа случайно утекают живые люди или свежие сканы | **Приватность по умолчанию (`--public`):** скрывает живых и людей со статусом `unknown` без подтверждённой смерти, вырезает приватные заметки и недавние (<100 лет) записи с непривязанными третьими лицами, не включает `BOARD.md` и `sources.md`. |

---

## Архитектура и командная работа

```mermaid
flowchart LR
    U["Стартовые факты<br/>и батч логинов"] --> B["Общая доска<br/>BOARD.md · data/board.json"]
    B -->|"genkit next"| D["Source Discovery<br/>Лестница хранителей<br/>(вне packs/)"]
    D -->|"add-source --status candidate"| F["Fetcher (браузер)<br/>или Open Scout"]
    F -->|"genkit intake"| R["Слепой чтец<br/>(дешёвый vision / HTR)<br/>просеивает полосы"]
    R -->|"структурный текст"| J["Судья (Оркестратор)<br/>только зум-кропы<br/>add-entry · add-event"]
    J -->|"H-NNNN + кропы"| P["Партнёр в чистом контексте<br/>(Codex / Claude / любой CLI)<br/>verified_by != found_by"]
    P -->|"слепая пакетная сверка"| V{"genkit validate<br/>0 ошибок?"}
    V -->|"ок"| E["genkit build<br/>tree.ged · tree.html<br/>people.md · BOARD.md"]
    E -->|"genkit coverage --fan"| B
```

### Работает в любой связке моделей

| Конфигурация | Как устроена работа |
|---|---|
| **Claude Code / Desktop + Codex** | Claude Opus/Sonnet — Судья, Haiku — субагент `scan-reader`, Codex CLI — read-only разведчик и слепой верификатор по кропам (`partner-run.sh --fresh --image ...`). |
| **Codex + Claude Code** | Роли свободно меняются местами: Codex ведёт доску, Claude в `--permission-mode plan` выступает независимым партнёром. |
| **Kimi / Qwen / DeepSeek / OpenCode / локальные модели** | Подключите `skills/*/SKILL.md` к любому агенту и задайте `GENKIT_PARTNER_CMD` для `adapters/generic/partner-run.sh`. |
| **Одна модель (без второго провайдера)** | Независимая проверка запускается в чистом субагенте/сессии, куда передаются только `H-NNNN.json`, `E-NNNN.json` и кроп `*_crop.jpg` (`verified_by: "clean-context-review"`). |

---

## Быстрый старт за 2 минуты

### 1. Установите `genkit` (Python 3.10+, без внешних зависимостей)

```sh
git clone https://github.com/oviron/genealogy-agent-kit.git
cd genealogy-agent-kit

# Установка в editable-режиме (или изолированно через uv):
pip install -e .
# или: uv tool install .
```

*(Опционально: `ffmpeg` нужен только для склейки полос `genkit intake --make-strips` и обрезки `genkit crop`.)*

### 2. Попробуйте на синтетическом демо-проекте (без реальных ФИО)

```sh
genkit validate --project examples/synthetic-family
genkit next --project examples/synthetic-family
genkit coverage --project examples/synthetic-family --fan
genkit build --project examples/synthetic-family --public --out-dir /tmp/demo-public
```

Откройте `/tmp/demo-public/tree.html` в браузере — увидите интерактивное однофайловое древо с карточками биографии (`Timeline & Biography`) и скрытыми живыми персонами.

### 3. Создайте (или мигрируйте) своё исследование

```sh
genkit init --project ~/my-family --title "Моя родословная"

# Один раз сохраните страны, паки и вашу связку моделей в project.json:
genkit configure --project ~/my-family \
  --regions "Russia,Estonia" --packs ru-empire,ru-soviet,estonia \
  --primary-client claude-code --primary-model claude-opus-5-5 \
  --subagents true --reader-model haiku \
  --partner-engine codex --partner-mode persistent_thread \
  --browser isolated_profile --complete-onboarding

# Опционально: импорт существующего GEDCOM и папки со сканами
genkit import-gedcom ./legacy/tree.ged --project ~/my-family
genkit import-scans ./legacy/sources --project ~/my-family

genkit doctor --project ~/my-family
```

> **Ищете предков в стране, для которой ещё нет пака?** Просто укажите `--regions "Germany,Poland"` (или `"India"`, `"USA"` и т.д.) без `--packs`. Вся методика, лестница хранителей, 12 фасетов биографии, календари и CLI полностью работают без привязки к стране.

### 4. Скопируйте первый промпт своему агенту

```text
Прочитай скиллы `genealogy-research`, `genealogy-records` и `research-team`, проверь
`genkit doctor --project ~/my-family`. Проведи первичный онбординг (если ещё не завершён),
запиши мои исходные семейные сведения дословно как `user_reported`, разбей работу на
независимые линии в `data/board.json`, сделай 20-минутный Source Discovery за пределами
готовых паков по каждой ветке и проверяй все ключевые выводы в чистом контексте.
```

---

## Интерактивный веб-атлас (родственный проект)

Команда `genkit build` собирает автономный однофайловый `tree.html`. Для полноценной визуальной работы — жёсткого разделения отцовской и материнской ветвей с режимом **«Прямые предки»**, интерактивной **карты переездов (Leaflet + OpenStreetMap)**, линий жизни на таймлайне, лайтбокса для чтения рукописных сканов рядом с расшифровками и клиентского публичного режима — используйте отдельный проект **[`oviron/genealogy-atlas`](https://github.com/oviron/genealogy-atlas)** ([**Live Demo**](https://oviron.github.io/genealogy-atlas/)):

- **100% в браузере:** просто перетащите папку проекта `genkit` (`data/` + `sources/`), `.zip`, `tree.ged` или `tree.html` в окно браузера — данные и сканы не покидают ваш компьютер.
- **Прямое подключение при локальном исследовании:**
  ```sh
  GENKIT_WORKSPACE=~/my-family npm run dev
  ```

---

## Подключение под ваш ИИ-клиент

<details>
<summary><b>Claude Code и Claude Desktop (рекомендуется: хуки + закреплённые модели субагентов)</b></summary>

1. Подключите 3 скилла симлинками в `~/.claude/skills/` (или `~/.agents/skills/`):
   ```sh
   mkdir -p ~/.claude/skills
   ln -s "$(pwd)/skills/genealogy-research" ~/.claude/skills/genealogy-research
   ln -s "$(pwd)/skills/genealogy-records"  ~/.claude/skills/genealogy-records
   ln -s "$(pwd)/skills/research-team"      ~/.claude/skills/research-team
   ```
2. Установите 3 защитных хука (блокировка чтения сырых сканов в главном агенте, запрет ручной правки генерируемых файлов, автоинжекция `BOARD.md` после компакции) и 3 агента (`scan-reader`, `archive-scout`, `evidence-adversary`) — работает **и в Claude Code, и в Claude Desktop** без `--plugin-dir`:
   ```sh
   genkit install-adapter --client claude-code --project ~/my-family
   genkit doctor --project ~/my-family
   ```
   *(Если запускаете Claude из родительской папки, укажите `--claude-dir /путь/к/родителю/.claude` и переменную `GENKIT_PROJECT=/путь/к/my-family`.)*

</details>

<details>
<summary><b>OpenAI Codex CLI</b></summary>

1. Подключите `skills/*` симлинками в `~/.agents/skills/` или `~/.codex/skills/`.
2. Добавьте правила из [`adapters/codex/AGENTS.snippet.md`](adapters/codex/AGENTS.snippet.md) в ваш `AGENTS.md`.
3. При желании подключите Claude как read-only партнёра через `adapters/generic/partner-run.sh --engine claude`.

</details>

<details>
<summary><b>Antigravity</b></summary>

1. Подключите `skills/*` в `~/.agents/skills/` (или подключите репозиторий как плагин через корневой [`plugin.json`](plugin.json)).
2. Скопируйте [`adapters/antigravity/rules-snippet.md`](adapters/antigravity/rules-snippet.md) в `.agents/rules/genealogy.md`.

</details>

<details>
<summary><b>Kimi, Qwen, DeepSeek, OpenCode, Cursor, Gemini CLI или локальные LLM</b></summary>

1. Скопируйте или прокиньте симлинками `skills/*` в `~/.agents/skills/` (либо дайте агенту прочитать `skills/*/SKILL.md`).
2. Для второго агента-партнёра задайте `GENKIT_PARTNER_CMD`:
   ```sh
   GENKIT_PARTNER_CMD="kimi" adapters/generic/partner-run.sh \
     --workspace ~/my-family --brief team/tasks/T-0001.md --out team/out/T-0001.md --engine custom
   ```

</details>

---

## Региональные паки (и как добавить свою страну)

Ядро и CLI полностью универсальны. Региональные паки лежат в [`skills/genealogy-research/packs/`](skills/genealogy-research/packs/) и подгружаются агентом только под нужную страну:

| Пак | Охват | Что внутри |
|---|---|---|
| [`ru-empire`](skills/genealogy-research/packs/ru-empire/) | Российская империя (до 1918) | Юлианский календарь, приходские и консисторские метрики, ревизские сказки, исповедные росписи, FamilySearch и региональные архивы |
| [`ru-soviet`](skills/genealogy-research/packs/ru-soviet/) | Россия / СССР XX века | Домовые книги, книги захоронений, РНБ «Весь Ленинград» (`oglav.php`), «Память народа»/ОБД, Яндекс Архив периодики, запросы в ЗАГС / РГАЛИ / ЦАМО |
| [`estonia`](skills/genealogy-research/packs/estonia/) | Эстония и Нарва | Rahvusarhiiv Read&Search (Transkribus HTR), Saaga (`_purl` / `badshort`), пресса и справочники DIGAR/DEA, реестр кладбищ |
| **Ваша страна!** | Любой регион мира | По шаблону [`PACK_TEMPLATE.md`](skills/genealogy-research/packs/PACK_TEMPLATE.md) и [`CONTRIBUTING.md`](CONTRIBUTING.md) — чистый Markdown, без кода на Python. |

---

## Шпаргалка по CLI `genkit`

<details>
<summary><b>Развернуть структуру рабочей папки и список команд</b></summary>

### Структура проекта исследования

```text
my-family/
├── project.json               # Страны, паки, связка моделей и агентов
├── data/                      # Каноническая база (редактируется через `genkit`)
│   ├── people.json            # Персоны, события биографии (12 фасетов), медиа
│   ├── families.json          # Двунаправленные браки и связи родители–дети
│   ├── places.json            # Исторические названия мест и юрисдикции
│   ├── sources.json           # Источники + статус открытия (candidate/in_use/exhausted/unavailable)
│   ├── board.json             # Портфельная доска веток, таймбоксы и очереди
│   ├── searches.jsonl         # Журнал всех поисков и Source Discovery
│   ├── entries/E-0001.json    # Выписки из документов + дословные упоминания FAN
│   └── hypotheses/H-0001.json # Конкурирующие гипотезы и независимые проверки
├── sources/                   # Локальные сканы и кропы *_crop
├── requests/                  # Черновики запросов в архивы и ЗАГС
├── team/{tasks,out}/          # Брифы и отчёты субагентов/партнёров
└── (генерируется командой `genkit build` — руками не править):
    ├── tree.ged               # Валидный GEDCOM 5.5.1 (UTF-8, строки ≤255 байт)
    ├── tree.html              # Интерактивное древо + хронология биографии
    ├── people.md              # Хронологические биографии с цитатами E-ID
    ├── sources.md             # Только локально: реестр источников и журнал поисков
    ├── BOARD.md               # Только локально: доска веток и открытые гипотезы
    └── sources/README.md      # Индекс приложенных сканов
```

### Основные команды

| Группа | Команды |
|---|---|
| **Старт и диагностика** | `genkit init`, `genkit configure`, `genkit install-adapter`, `genkit status`, `genkit doctor` |
| **Доска и покрытие** | `genkit next` (`--reset-cycle`), `genkit board-update` (`--push-step`, `--remove-step`, `--clear-queue`, `--reset-block`), `genkit coverage` (`--person`, `--line`, `--fan`, `--gap-years`) |
| **Данные и биография** | `genkit add-person` (безопасное слияние), `genkit add-source` (`--status`, `--kind`, `--coverage-*`, `--discovered-via`), `genkit add-entry` (именованный `--mention` + проверка возраста), `genkit update-entry` (`--append-transcript`, `--verified-by`, `--add-mention`, `--add-file`), `genkit add-event` (12 фасетов, проверка цитат) |
| **Гипотезы и поиски** | `genkit add-hypothesis`, `genkit update-hypothesis` (`--add-*` / `--remove-*`), `genkit verify-hypothesis`, `genkit log-search` (`--purpose`, `--person`, `--facet`, `--found-source`, `--minutes`) |
| **Сканы и миграция** | `genkit intake` (поиск пропусков/дублей MD5 + полосы), `genkit crop` (доли кадра `0..1`), `genkit import-gedcom`, `genkit import-scans` |
| **Проверка, сборка и ретро** | `genkit validate`, `genkit build` (`--public`, `--strict`, `--check`), `genkit log-friction`, `genkit report-telemetry` (`--since <ISO>`) |

</details>

---

## Приватность, правила архивов и телеметрия

- **Защита живых людей:** `genkit build --public` скрывает всех живых и людей с `living: "unknown"` (без подтверждённой смерти) в GEDCOM, HTML и Markdown; вырезает `bio_notes`, `events[].note`, события с участием живых и недавние (<100 лет) записи с непривязанными упоминаниями третьих лиц; и не выгружает внутренние `BOARD.md` и `sources.md`.
- **Уважение к правилам архивов:** в проекте **нет** парсеров-скрейперов, обхода капч, кражи куки, поиска по утекшим базам и сторонних корневых сертификатов. Всегда проверяйте правила архива перед скачиванием или отправкой сканов во внешние модели.
- **Телеметрия без персональных данных:** `genkit` пишет только структурные метрики (счётчики команд, реальное время отдельно от параллельных минут по акторам, срабатывания хуков, коды ошибок валидации, доли Source Discovery и пустых поисков, баланс открытия/закрытия гипотез и заметки `log-friction` — без ФИО и текстов) в локальный `.genkit/telemetry.jsonl` (вне git). Команда `genkit report-telemetry --since <ISO> --json` даёт готовое инженерное ретро после каждого спринта.

---

## Участие в проекте и лицензия

Будем рады PR — особенно новым региональным пакам для других стран и архивов! Подробности в [CONTRIBUTING.md](CONTRIBUTING.md) и [CHANGELOG.md](CHANGELOG.md).

Распространяется под лицензией [MIT](LICENSE).
