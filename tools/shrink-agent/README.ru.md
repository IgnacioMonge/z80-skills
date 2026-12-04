# shrink-agent

**Языки:** [English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · **Русский** · [中文](README.zh-CN.md) · [日本語](README.ja.md)

[← Назад к README Z80 Skills](../../README.ru.md)

Автономное сокращение размера бинарников для проектов z88dk, управляемое
проверками доказательности и настраиваемым LLM-провайдером (Anthropic или
OpenAI-совместимые API). Это активное дополнение к read-only skill
`shrink-z80`: skill находит и ранжирует экономию, а инструмент по одной пробует
править подпрограммы и оставляет лишь изменения, прошедшие все фильтры.

## Как проходит запуск

1. Создаёт временный git worktree в новой ветке `shrink/auto-<timestamp>`.
   Основная рабочая копия не затрагивается.
2. Собирает каждую настроенную цель и фиксирует её слинкованный размер
   (`size_symbol - origin` из map-файла или размер файлов для оверлеев/банков).
3. Сортирует редактируемые рутины по размеру из map-файла первой цели
   (`code_compiler` и `code_user`, а также `.map` оверлеев при настройке).
4. Для не более чем `--iterations` рутин (по умолчанию `5`; остановка до
   превышения `--max-usd`, по умолчанию `2`):
   - Настроенный предлагающий провайдер (`proposer_model`, Anthropic или
     OpenAI-совместимый) получает исходный код, дизассемблирование (`z88dk-dis`
     при заданном `binary`), правила проекта и заметки `shrink-z80` /
     `optimize-z80`, после чего возвращает точный патч или отказывается.
   - Применяет правку и пересобирает **все** цели.
   - Последовательно проверяет фильтры: собираются все цели; суммарный размер
     падает и ни одна цель не растёт; проходят `tests`; совпадают опциональные
     детерминированные векторы `[[verify.ticks]]` в `z88dk-ticks`; независимый
     вызов проверки (`reviewer_model`) отвечает `EQUIVALENT`.
   - Успех: отдельный коммит на рутину с дельтами в байтах и пометкой `HW
     PENDING`. Неудача: откат worktree и обратная связь до `max_rounds` раундов.
5. Удаляет worktree по завершении. Ветка сохраняет принятые коммиты (или
   удаляется при отсутствии принятых), без автоматического `push` или `merge`.

Ревью моделью является эвристическим фильтром, а не формальным доказательством.
Один коммит на рутину позволяет быстро выполнить bisect или откат при проблемах
на реальном оборудовании.

## Настройка

### Anthropic (`agent.provider = "anthropic"` по умолчанию)

- Выполните `python3 tools/shrink-agent/install.py` (нужен Python 3.11+ для
  venv; при необходимости `--python ПУТЬ`). Скрипт создаёт `~/.z80-skills/venv`,
  запрашивает `ANTHROPIC_API_KEY` (и опционально `ANTHROPIC_WORKSPACE_ID`),
  сохраняет `~/.z80-skills/.env` вне репозитория и проверяет ключ.

  ```text
  ANTHROPIC_API_KEY=sk-ant-...
  ANTHROPIC_WORKSPACE_ID=wrkspc_...   # опционально
  ```

### OpenAI-совместимые провайдеры (`"openai"` / `"openai-compatible"`)

Укажите секцию `[agent]` в TOML-конфиге проекта для работы с OpenAI, OpenAI-
точками Gemini, DeepSeek, Grok или локальными Ollama / LM Studio только на
стандартной библиотеке Python (`agent.base_url`, `agent.api_key_env`):

```toml
[agent]
provider = "openai-compatible"
base_url = "https://api.openai.com/v1"
api_key_env = "OPENAI_API_KEY"
proposer_model = "gpt-5"
reviewer_model = "gpt-5"
```

Сохраните ключ (например `OPENAI_API_KEY=...`) в `~/.z80-skills/.env`. Локальные
адреса `localhost` работают без API-ключа.

- Убедитесь, что `z88dk` (`zcc`, `z88dk-z80asm`, `z88dk-dis`) и инструменты
  сборки проекта есть в `PATH` (а также `sjasmplus` и `z88dk-ticks`, если
  используете `[[verify.ticks]]`).

## Использование

На любом поддерживаемом хосте внутри проекта z88dk вызовите `shrink-z80 agent`
(сначала выполнится `winner_census.py`, затем спросит подтверждение). Запуск
вручную:

```powershell
$py = "$HOME/.z80-skills/venv/Scripts/python.exe"   # macOS/Linux: ~/.z80-skills/venv/bin/python
cd C:\dev\z80-skills\tools\shrink-agent

# Базовые размеры и список кандидатов; без API-запросов и ветки.
& $py shrink_agent.py --config examples/bitstream.toml --dry-run

# Штатный запуск: 5 рутин, остановка до $2.
& $py shrink_agent.py --config examples/bitstream.toml

# Расширенный прогон.
& $py shrink_agent.py --config examples/bitstream.toml --iterations 20 --max-usd 5

# Только выбранные рутины.
& $py shrink_agent.py --config examples/bitstream.toml --routine format_size --routine u32_to_dec
```

Журналы сохраняются в `~/.z80-skills/shrink-runs/<project>-<timestamp>/`:

- `shrink.log`: одна строка на рутину (исход, байты, стоимость, итог).
- `events.jsonl`: полные предложения, ревью и выводы проверок.

Исходы: `ACCEPT`, `DECLINE`, `BADEDIT`, `NOBUILD`, `NOGAIN`, `TESTFAIL`,
`TICKS-DIFF`, `REVIEW-DIFFERENT`, `REVIEW-UNSURE`, `SKIP`, `ERROR`.

Изучите принятые коммиты и проверьте их на железе перед слиянием:

```powershell
git -C C:\dev\BitStream log --stat main..shrink/auto-<timestamp>
```

### Контроль через вашего агента

Попросите агента запускать `shrink-agent` в фоне и периодически читать лишь
`shrink.log` вместо полного вывода. Программа сама останавливается по бюджету,
`max_consecutive_failures` или исчерпании кандидатов; прерывайте вручную при
сериях `NOBUILD` из-за сломанного окружения.

## Конфигурация

См. [`examples/template.toml`](examples/template.toml) и
[`examples/bitstream.toml`](examples/bitstream.toml). Основные поля:

| Поле | Назначение |
|---|---|
| `project.root` | Основной репозиторий только для чтения (по умолчанию каталог конфига). |
| `project.editable` | Glob-маски редактируемых файлов; исключайте критичные по таймингу драйверы. |
| `project.python` | Интерпретатор для `{python}`, если сборке нужны внешние пакеты. |
| `project.rules`, `project.toolchain` | Правила и описание тулчейна для моделей. |
| `project.path_map` | Перезапись префиксов путей из map для генерируемых копий. |
| `project.tests` | Дополнительные тесты после выигрыша по размеру до ревью (`{python}` подставляется). |
| `[[targets]]` | Измеряемые цели (`build`, `map`, `size_symbol`, `origin`, опционально `binary`). Пустой `build` берёт прошлую сборку; `files = "build/*.OVL"` следит за оверлеями, `maps` предлагает их рутины. |
| `agent.provider` | `"anthropic"` (по умолчанию), `"openai"` или `"openai-compatible"`. |
| `agent.base_url` | Базовый URL OpenAI-совместимого API (напр. `http://localhost:11434/v1`). |
| `agent.api_key_env` | Имя переменной из `--env` (по умолчанию `ANTHROPIC_API_KEY` или `OPENAI_API_KEY`; необязательно для localhost). |
| `agent.*_model` | Идентификаторы моделей; цены можно переопределить в `[prices]`. |
| `[[verify.ticks]]` | Опциональная детерминированная проверка чистых ASM leaf-рутин через `sjasmplus` + `z88dk-ticks` (`routine`, `vectors`, `check_regs`, `flag_mask`, `max_cycles`, `harness_org`). |
| `agent.max_rounds` | Раундов предложения и исправления на рутину. |
| `agent.max_attempts_per_routine` | Лимит попыток на одну рутину за запуск. |

## Ограничения

- Границы рутин берутся из карт линковщика (включая встроенные данные и
  локальные метки до следующего символа); для тулчейнов вне sccz80 сначала
  проверьте `--dry-run`.
- Подпрограммы длиннее 400 строк пропускаются.
- `[[verify.ticks]]` предназначен для автономных чистых ASM leaf-рутин; ревью
  модели не доказывает эквивалентность на реальном оборудовании.
- Цели собираются последовательно; общее время зависит от длительности сборки.

## Тесты

```powershell
& $py -m pytest -q tools/shrink-agent
```

Набор тестов использует фиктивные проекты, сценарного агента и опциональные
проверки ассемблера/эмулятора с автопропуском при отсутствии утилит.
