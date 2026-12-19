# Z80 Skills

![Версия 0.11.1](https://img.shields.io/badge/version-0.11.1-2F855A)
![Лицензия MIT](https://img.shields.io/badge/license-MIT-blue)
![Skills 11](https://img.shields.io/badge/skills-11-informational)
![Хосты](https://img.shields.io/badge/hosts-Codex%20%7C%20Claude%20Code%20%7C%20Gemini%20%7C%20Grok-444)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)

**Языки:** [English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · **Русский** · [中文](README.zh-CN.md) · [日本語](README.ja.md)

Набор агентных skills для проектов под Z80, прежде всего для программ ZX
Spectrum и ZX Spectrum Next на ассемблере, C или их сочетании с z88dk и SDCC.
Все четыре поддерживаемых хоста — Codex, Claude Code, Gemini / Antigravity и
Grok Build — работают из одного общего локального репозитория.

Пакет (`0.11.1`) объединяет одиннадцать skills: переносимый адаптивный
`workflow`, компактный маршрутизатор Z80, восемь профильных инженеров и
защищённую передачу файлов через BridgeZX. Также в состав входит опциональный
автономный оптимизатор размера [`shrink-agent`](tools/shrink-agent/README.ru.md).

## Содержание

- [Почему Z80 Skills](#почему-z80-skills)
- [Архитектура](#архитектура)
- [Поддерживаемые хосты](#поддерживаемые-хосты)
- [Быстрый старт](#быстрый-старт)
- [Установка](#установка)
- [Какой skill выбрать](#какой-skill-выбрать)
- [Использование](#использование)
- [Принцип работы](#принцип-работы)
- [Опционально: shrink-agent](#опционально-shrink-agent)
- [Рекомендуемые артефакты](#рекомендуемые-артефакты)
- [Безопасность и ограничения](#безопасность-и-ограничения)
- [Структура репозитория](#структура-репозитория)
- [Разработка и проверка](#разработка-и-проверка)
- [Лицензия](#лицензия)

## Почему Z80 Skills

- **Факты вместо домыслов:** любые замечания и оценки по байтам или тактам
  опираются на текущий код и свежие артефакты сборки (`.map`, `.sym`, `.lst`,
  бинарные файлы); доказанная экономия, оценки и гипотезы строго разделены.
- **Удобно без глубокого знания ASM:** `shrink-z80` и `optimize-z80` применяют
  трёхуровневое автообнаружение — триггеры preflight (`[auto_triggers]`),
  автоматическое расширение только для чтения от безопасных проходов к
  глубоким каталогам при застое и понятный запрос подтверждения перед рискованными
  приёмами.
- **Переносимое делегирование:** независимый уровень `workflow` сопоставляет
  роли `explorer`, `executor` и `verifier` с абстрактными уровнями моделей
  (`standard`, `strong`, `max-standard`) на Codex, Claude Code, Gemini /
  Antigravity и Grok Build.
- **Только чтение по умолчанию:** анализ не изменяет основное рабочее дерево;
  сборки и эксперименты выполняются в изолированных git worktree.

## Архитектура

```mermaid
flowchart LR
    U["Запрос Z80 / ZX на естественном языке"] --> R["route-z80"]
    R -->|"1 выбранный специалист"| S["audit / shrink / optimize / debug / develop / organize / document / port / send"]
    R -->|"обычная ограниченная задача"| W["workflow (Light / Medium / Heavy)"]
    S --> W
    W --> E["Свежие .map / .sym / .lst + временный worktree"]
```

## Поддерживаемые хосты

Все хосты читают одно и то же каноническое дерево `skills/`. Ручное копирование
не требуется (Codex создаёт собственную версионированную копию при `codex
plugin add`).

| Хост | Установка | Явный вызов | Неявные точки входа | Статус |
|---|---|---|---|---|
| Codex | Плагин личного маркетплейса | `$route-z80`, `$debug-z80`, … | `route-z80`, `workflow` | Полный; поведенческие тесты запускаются здесь |
| Claude Code | Junctions (Windows) или симлинки (macOS, Linux) | `/route-z80`, `/debug-z80`, … | Все одиннадцать | Полный |
| Grok Build | `[skills].paths` в `~/.grok/config.toml` | Через каталог skills Grok | Использует каталог Grok; ограничения Codex могут не действовать | Полная загрузка skills |
| Gemini / Antigravity | `~/.gemini/config/plugins.json` через `scripts/install-for-gemini.ps1` | Естественный язык или каталог | `route-z80`, `workflow` | Полная загрузка skills и схема делегирования |

На любом хосте можно описать задачу обычным языком — `route-z80` выберет
специалиста. Делегирование в режиме Heavy адаптируется к примитиву субагентов
и каталогу моделей хоста (см. [Адаптивное и мультиагентное
выполнение](#адаптивное-и-мультиагентное-выполнение)).

## Быстрый старт

1. Клонируйте репозиторий один раз в домашний каталог:

   ```sh
   git clone https://github.com/IgnacioMonge/z80-skills.git ~/plugins/z80-skills
   cd ~/plugins/z80-skills
   ```

2. Зарегистрируйте его в нужном хосте (подробности в [Установка](#установка)):

   | Хост | Команда |
   |---|---|
   | Codex | `python3 scripts/install_personal_marketplace.py`, затем `codex plugin add z80-skills@personal` |
   | Claude Code, Windows | `pwsh -File .\scripts\install-for-claude.ps1` |
   | Claude Code, macOS или Linux | `sh scripts/install-for-claude.sh` |
   | Grok Build | `pwsh -File .\scripts\install-for-grok.ps1` |
   | Gemini / Antigravity | `pwsh -File .\scripts\install-for-gemini.ps1` |

3. Откройте **новую** задачу или сессию. Каталоги загружаются при старте и не
   обновляются в уже открытой сессии.

4. Проверьте установку и тестовый Z80-запрос:

   ```text
   route-z80 version
   ```

   ```text
   Используй route-z80, чтобы выбрать нужного специалиста: сборка 128K падает
   после возврата из ISR.
   ```

## Установка

### Требования

- Поддерживаемый хост: Codex, Claude Code, Gemini / Antigravity или Grok Build.
- Git для клонирования и обновления репозитория.
- Python 3.9+ для встроенных утилит (`optimize-z80` требует 3.11+ для TOML;
  доставка по BridgeZX требует 3.10+; `shrink-agent` требует 3.11+). В Windows
  используйте `python` или `py` вместо `python3`.
- PowerShell (`pwsh`) в Windows для установщиков Claude Code, Grok Build и
  Gemini / Antigravity.
- z88dk, SDCC, `sjasmplus` или `z88dk-ticks` только если проект или локальные
  замеры их используют. Компиляторы и эмуляторы в репозиторий не входят.

### Codex

```sh
cd ~/plugins/z80-skills
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

`install_personal_marketplace.py` создаёт или обновляет
`~/.agents/plugins/marketplace.json`, направляя запись `z80-skills` на текущий
репозиторий без удаления остальных записей. Затем Codex устанавливает плагин
со всеми одиннадцатью skills.

Неявно вызываются только `route-z80` и `workflow`. Девять специалистов доступны
явно как `$send-bridgezx`, `$develop-z80`, `$document-z80`, `$port-spectranext`,
`$debug-z80`, `$audit-z80`, `$organize-z80`, `$shrink-z80` и `$optimize-z80`.
После маршрутизации `route-z80` загружает только выбранного специалиста.

Не храните дубликаты, симлинки или junctions в `~/.agents/skills/<name>` или
`~/.codex/skills/<name>`: они перекрывают плагин и теряют общие скрипты вроде
`scripts/run_in_worktree.py`. Не редактируйте `~/.codex/plugins/cache` вручную.

### Claude Code

```powershell
pwsh -File .\scripts\install-for-claude.ps1
```

```sh
sh scripts/install-for-claude.sh
```

Оба установщика связывают `~/.claude/skills/<name>` с `skills/<name>` для всех
одиннадцати skills, а также `~/.claude/scripts` и `~/.claude/tools`, чтобы
разрешались ссылки `../../scripts/...` и `../../tools/...`. Скрипты идемпотентны:
устаревшие ссылки заменяются, а реальные каталоги не удаляются.

Claude Code может сам загрузить любой из одиннадцати навыков. Их можно вызвать
и напрямую: `/develop-z80`, `/optimize-z80` и т. д.

### Grok Build

```powershell
pwsh -File .\scripts\install-for-grok.ps1
```

Добавляет `<repo>/skills` в `[skills].paths` файла `~/.grok/config.toml` и
удаляет устаревшие копии одиннадцати skills из `~/.grok/skills` и
`~/.claude/skills`, не затрагивая сторонние skills.

Если на этой же машине используется Claude Code, передайте `-SkipClaudeCleanup`:

```powershell
pwsh -File .\scripts\install-for-grok.ps1 -SkipClaudeCleanup
```

### Gemini / Antigravity

```powershell
pwsh -File .\scripts\install-for-gemini.ps1
```

Регистрирует этот репозиторий в `~/.gemini/config/plugins.json` (сохраняя
существующие `entries` и `inherits`), чтобы Antigravity загружал все одиннадцать
skills напрямую без копирования. Так как Language Server Antigravity пропускает
Windows junctions в `~/.gemini/config/plugins`, скрипт отвязывает старую
junction (`-ReplaceCopy` также удаляет старую статическую копию). Репозиторий
содержит `gemini-extension.json`, а `workflow` сопоставляет делегирование с
`invoke_subagent` (см. [roles](skills/workflow/references/roles.md#host-adapters)).

### Обновление

```sh
cd ~/plugins/z80-skills
git pull --ff-only
```

Claude Code, Grok Build и Gemini / Antigravity сразу читают обновлённые файлы.
Codex кэширует версионированную копию, поэтому после выхода новой версии
выполните заново:

```sh
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

Затем откройте новую задачу или сессию в каждом хосте.

## Какой skill выбрать

| Skill | Когда применять | Результат |
|---|---|---|
| [workflow](skills/workflow/SKILL.md) | Любая инженерная задача (Z80 или нет), где объём работы должен соответствовать риску. | Прямое выполнение Light/Medium либо плоская координация Heavy с ограниченными воркерами. |
| [route-z80](skills/route-z80/SKILL.md) | Любой запрос Z80 на естественном языке, даже очевидный; пропускайте лишь при явном имени специалиста. | Один выбранный специалист или обычный `workflow` для стандартного исправления. |
| [send-bridgezx](skills/send-bridgezx/SKILL.md) | Передача указанных файлов или каталогов на ZX или Next через BridgeZX. | Безопасная отправка на устройство с проверкой MAC-адреса или на известный IP. |
| [develop-z80](skills/develop-z80/SKILL.md) | Явная продуктовая инициатива или активное досье SDD (не для мелких правок). | Концепция, спецификация, план, бэклог, реализация и доказательства по критериям. |
| [document-z80](skills/document-z80/SKILL.md) | Создание, перестройка, проверка или языковая синхронизация публичной документации. | Проверенные README и структура документации, согласованная между языками. |
| [port-spectranext](skills/port-spectranext/SKILL.md) | Портирование существующей программы ZX на картридж Spectranext (не Spectrum Next). | Канонический приём, границы consumer-слоя, проверка артефактов и передача на железо. |
| [debug-z80](skills/debug-z80/SKILL.md) | Наблюдаемый сбой с неизвестной причиной, противоречивыми фактами или регрессией. | Фальсифицируемое причинное объяснение и, по запросу, минимальное исправление. |
| [audit-z80](skills/audit-z80/SKILL.md) | Превентивный аудит корректности, риск диффа (`diff`) или оценка качества (`craft` / `craft diff`). | Отчёт только для чтения по критичности/уверенности или замеры качества с вердиктом. |
| [organize-z80](skills/organize-z80/SKILL.md) | Картирование или миграция владения модулями, зависимостей, банков или оверлеев. | Соразмерная карта, архитектура, обратимый шаг миграции или отказ от лишних правок. |
| [shrink-z80](skills/shrink-z80/SKILL.md) | Уменьшение размера на диске, слинкованного кода, RAM, BSS/стека, банков или оверлеев. | Чистая экономия по уровню риска и доказательности, включая ASM outlining. |
| [optimize-z80](skills/optimize-z80/SKILL.md) | Баланс размера, скорости, RAM, рендера и задержек (включая ZX Spectrum Next / Z80N). | До трёх ранжированных экспериментов с эффектом, риском, откатом и проверкой. |

### Служебные команды пакета (`version` / `changelog`)

`route-z80`, `shrink-z80`, `optimize-z80` и `audit-z80` поддерживают режимы
`version` и `changelog` через `scripts/bundle_info.py`. Вызов `route-z80 version`
или `route-z80 changelog` показывает установленную версию (`0.11.1`), ревизию
git (если есть) и последние записи [`CHANGELOG.md`](CHANGELOG.md) без загрузки
специалистов.

## Использование

Укажите цель, метрику и доступные артефакты. Упоминайте skills текстом, как
`$name` в Codex или `/name` в Claude Code.

### Версия и журнал изменений

```text
route-z80 version
```

```text
route-z80 changelog
```

Из командной строки в корне репозитория:

```sh
python3 scripts/bundle_info.py --version
python3 scripts/bundle_info.py --changelog --limit 10
```

### Адаптивный workflow

```text
Используй workflow в режиме auto, чтобы выполнить это изменение с минимальным
достаточным уровнем исполнения и сохранить существующие контракты.
```

### Маршрутизация Z80

```text
Используй route-z80, чтобы выбрать одного подходящего специалиста для этой
задачи Z80, или workflow, если контракт доказательств Z80 не нужен.
```

### Передача через BridgeZX

```text
Используй send-bridgezx, чтобы отправить build/game.nex на мой Spectrum Next по
последнему известному IP BridgeZX в каталог GAMES/DEMO.
```

### Документация репозитория

```text
Используй document-z80, чтобы перестроить README как входную страницу, проверить
все команды сборки и аппаратные утверждения и синхронизировать все языки.
```

### Разработка по спецификациям

```text
Используй develop-z80, чтобы провести эту идею игры для ZX Spectrum Next от
концепции до проверенной реализации; спрашивай лишь при нехватке продуктовых решений.
```

### Портирование на картридж Spectranext

```text
Используй port-spectranext, чтобы продолжить порт этой программы ZX на картридж
Spectranext. Начни с канонической проверки и сохрани границу потребителя.
```

### Причинная отладка

```text
Используй debug-z80, чтобы выяснить, почему сборка 128K падает после возврата из
ISR. Сначала найди виновника одной различающей проверкой перед правками.
```

### Аудит

```text
Используй audit-z80 в режиме auto для проверки смешанного проекта ASM/C
(приоритет ABI, ISR и память) с завершающим craft-обзором.
```

```text
Используй audit-z80 в режиме diff относительно main, чтобы проверить, не ломают ли
изменения C/ASM сохраняемые регистры, общее состояние и карту памяти.
```

```text
Используй audit-z80 в режиме craft для src/overlay и asm/overlay: измерь потери,
покажи идиоматичный вариант Z80/SDCC и вынеси вердикт.
```

### Организация кода

```text
Используй organize-z80 в режиме design, чтобы картировать владение и банки памяти и
предложить лишь минимально оправданное изменение границ.
```

```text
Используй organize-z80 в режиме apply только для этого одобренного этапа, сохраняя
области видимости символов, карты, ABI и точку отката.
```

### Уменьшение размера

```text
Используй shrink-z80 в режиме scan. Нужно освободить минимум 512 байт CODE/DATA
без изменения поведения, отделив точные байты от оценок.
```

```text
Используй shrink-z80 в режиме compress, чтобы сравнить экономию и пик RAM при
распаковке для ZX0/Salvador, TramaZX, ZX1, ZX2, Exomizer 3 и UPKR.
```

[TramaZX](tools/tramazx/README.md) сжимает данные на ПК и распаковывает их
на ассемблере Z80. В руководстве описано, когда оставить ZX0, выбрать Compact или использовать общий словарь.
Чтобы уменьшить общий словарь, попробуйте `--train-best` с меньшим лимитом байтов.
Для итоговых ресурсов попробуйте более медленный поиск `--train-max` и передайте предыдущий словарь через `--dict`.

### Многокритериальная оптимизация

```text
Используй optimize-z80 в режиме Triage, чтобы найти реальное узкое место (включая
Z80N / Spectrum Next при необходимости) и выдать три лучших эксперимента.
```

```text
Используй optimize-z80 в режиме Measurement для чистого базового замера в
временном worktree без изменений в основном дереве.
```

## Принцип работы

### Локальные факты важнее фольклора

- Находки и выигрыши в байтах/тактах подтверждаются только актуальным кодом и
  свежими артефактами той же ревизии.
- `.map`, `.sym`, `.lst`, сгенерированный ASM и бинарники действительны лишь при
  совпадении ревизии, флагов и цели.
- Сканеры, внешний поиск и субагенты выдвигают кандидатов, но не заменяют
  локальную проверку.
- Устаревшие артефакты явно понижают уверенность (`NEEDS BUILD`, `SPECULATIVE`).
- В многоцелевых проектах изменение принимается лишь при выполнении ограничений
  всех целей (`resident_ceiling`, `stack_gap_floor`).

### Автоматическое обнаружение и понятное подтверждение

Пользователи без глубокого опыта в ASM не теряют важные рычаги оптимизации:

1. **Триггеры preflight:** `shrink-z80` (`preflight_scan.py`, `[auto_triggers]`)
   и `optimize-z80` (`preflight.py`, `recommended_references`) сами выявляют
   прагмы z88dk CRT/clib, флаги SDCC, пути Z80N Next и сжимаемые данные.
2. **Эскалация при застое:** проход начинается с безопасных методов (`SAFE`);
   если экономии недостаточно, skill автоматически переходит в режиме чтения к
   расширенным каталогам (`size-playbook-extended.md`, `size-blackbook.md`,
   `asm-micro.md`, `demoscene-math.md`, `generated-rendering.md`).
3. **Понятное согласие:** приёмы с пометками `AGGRESSIVE`, `DANGEROUS`,
   `EXPERIMENTAL` или рисками (`undocumented`, `smc`, `sp_abuse`,
   `interrupt_windows`, `rom_dependency`) не применяются без ясного объяснения
   выгоды, риска и требуемых тестов.

### Прогрессивная загрузка

Каждый `SKILL.md` остаётся компактным диспетчером. Агент подгружает жёсткий
контракт и лишь те справки, которые относятся к наблюдаемой проблеме.

### Детерминированные инструменты

Входящие Python-анализаторы (в основном на стандартной библиотеке) профилируют
проект, разбирают карты z88dk/SDCC, находят семейства экономии и повторяющиеся
последовательности ASM (`winner_census.py` `[outline_candidates]`), проверяют
ABI, свежесть сборок и метаданные пакета (`bundle_info.py`).

### Адаптивное и мультиагентное выполнение

Независимый skill `workflow` управляет глубиной и параллелизмом:

| Уровень | Стратегия |
|---|---|
| **Light** | Основной поток выполняет ограниченную задачу напрямую. |
| **Medium** | Основной поток последовательно ведёт многошаговую задачу. |
| **Heavy** | Основной поток координирует независимых воркеров в плоской топологии. |

Перед запуском `workflow` классифицирует каждую область как `primary-tree
read-only`, `disposable-worktree-only` или `authorized primary-tree mutation`.
Heavy сопоставляет роли `explorer`, `executor` и `verifier` с уровнями
`standard`, `strong` и `max-standard` через живую схему хоста ([адаптеры
хостов](skills/workflow/references/roles.md#host-adapters)). См. также [политику
авторизации](skills/workflow/references/authorization.md).

### Целевой внешний поиск

Включается лишь когда локальный код и артефакты оставляют существенную неясность
(ошибки компилятора, недокументированное железо, тонкости ABI/прошивки или
кодеков). Запросы строятся по минимальным нормализованным сигнатурам без
публикации приватного кода, а финалисты проверяются локально.

## Опционально: shrink-agent

[`tools/shrink-agent`](tools/shrink-agent/README.ru.md) — автономный
исполнительный компаньон `shrink-z80` для проектов на z88dk. В отдельной ветке
временного worktree он по одной предлагает уменьшения подпрограмм через
выбранного провайдера LLM (`anthropic`, `openai` или `openai-compatible`),
пересобирает все цели, проверяет общий размер и тесты, при настройке прогоняет
детерминированные векторы в `z88dk-ticks` (`[[verify.ticks]]`) и требует
независимого ревью перед обратимым коммитом на каждую удачную рутину.

Требует Python 3.11+, собственной установки (`python3 tools/shrink-agent/install.py`
или конфигурации `[agent]`) и лимита `--max-usd` (по умолчанию `$2`). Команда
`/shrink-z80 agent` сначала запускает ценз и спрашивает подтверждение.

## Рекомендуемые артефакты

| Артефакт | Ценность |
|---|---|
| `.asm`, `.s`, `.c`, `.h` | Актуальная семантика, границы ABI, паттерны и достижимость. |
| `.map`, `.sym` | Секции, банки памяти, подтягивания библиотек, символы и запас стека. |
| `.lst` или сгенерированный ASM | Реальный код SDCC/sccz80 и стоимость генерации. |
| Бинарники, `.tap`, `.nex`, ресурсы | Точный размер в байтах, сжимаемость и подтверждение дельт. |
| Скрипты и флаги сборки | Воспроизводимость и активные переключатели компилятора. |
| Бюджеты и политики целей | Потолки памяти, запрещённые приёмы и веса ранжирования. |

## Безопасность и ограничения

- По умолчанию все анализы работают только на чтение; сборки и эксперименты
  изолируются во временных git worktree.
- `workflow` никогда не расширяет права, заданные профильным skill или политикой
  проекта.
- `develop-z80`, `organize-z80`, `debug-z80`, `document-z80` и
  `port-spectranext` разрешают правки основного дерева строго по своим правилам.
- `send-bridgezx` не повторяет сомнительную передачу и проверяет целевую машину
  по Wi-Fi MAC перед отправкой.
- Локальные анализаторы работают без сети (кроме явного внешнего поиска или API-
  запросов `shrink-agent`).
- Пакет не заменяет компилятор, потактовый профайлер или тест на реальном
  железе; SMC, трюки со стеком `SP`, окна `DI`/`EI` и недокументированные опкоды
  требуют меток риска и проверки на целевом устройстве.

## Структура репозитория

- `skills/<name>/`: `SKILL.md`, метаданные, справочники и анализаторы.
- `scripts/`: установщики для хостов, `bundle_info.py`, `run_in_worktree.py`,
  `validate_skills.py`, `run_behavior_evals.py` и тесты.
- `tools/shrink-agent/`: опциональный мультипровайдерный цикл оптимизации и
  `verify_ticks.py`.
- `evals/`: наборы routing, evidence и policy с фикстурами; результаты в
  `evals/results/` игнорируются git.
- `agent_docs/`: выборочный контекст проекта по правилам [AGENTS.md](AGENTS.md).
- `.codex-plugin/plugin.json`, `plugin.json`, `gemini-extension.json`: единые
  манифесты версии `0.11.1`.

См. [карту репозитория](agent_docs/project_structure.md) и
[CHANGELOG.md](CHANGELOG.md).

## Разработка и проверка

Установите зависимости для валидации и тестов:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r scripts/requirements-validation.txt pytest
```

В Windows PowerShell активируйте `.venv\Scripts\Activate.ps1` и используйте
`python`.

Запустите полные локальные проверки из корня репозитория:

```sh
python3 scripts/validate_skills.py
python3 -m pytest -q
python3 skills/audit-z80/scripts/smoke_test.py
python3 skills/shrink-z80/tests/run_smoke.py
python3 scripts/bundle_info.py --version
```

`validate_skills.py` проверяет все одиннадцать skills без изменения файлов.
`pytest` прогоняет тесты `scripts/`, `optimize-z80`, `send-bridgezx`,
`shrink-agent`, паритет документации (`scripts/test_docs_parity.py`) и
`bundle_info.py`.

### Поведенческие оценки (только Codex)

Поведенческие проверки запускают изолированные read-only сессии Codex CLI
отдельно от `pytest`:

```sh
python3 scripts/run_behavior_evals.py --dry-run
python3 scripts/run_behavior_evals.py --check-installed
python3 scripts/run_behavior_evals.py --suite evals/routing.jsonl
python3 scripts/run_behavior_evals.py --suite evals/evidence.jsonl
python3 scripts/run_behavior_evals.py --suite evals/policy.jsonl --dry-run
```

Живые прогоны требуют совпадения установленного плагина и хэшей с
`.codex-plugin/plugin.json`. См. [оценку политик](evals/POLICY.md).
`evals/baseline.json` хранит только исторические результаты.

Раннер автоматически находит включённую установку `z80-skills` в любом
маркетплейсе. Если включено несколько, выберите одну через
`--plugin z80-skills@имя-маркетплейса`.

## Лицензия

Проект распространяется по [лицензии MIT](LICENSE).

Copyright © 2026 M. Ignacio Monge García.
