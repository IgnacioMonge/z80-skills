# shrink-agent

**Idiomas:** [English](README.md) · **Español** · [Français](README.fr.md) · [Deutsch](README.de.md) · [Русский](README.ru.md) · [中文](README.zh-CN.md) · [日本語](README.ja.md)

[← Volver al README de Z80 Skills](../../README.es.md)

Reducción desatendida del tamaño binario para proyectos z88dk gobernada por
puertas de evidencia y dirigida por un proveedor LLM (Anthropic o endpoints
compatibles con OpenAI). Es el complemento aplicador del skill de solo lectura
`shrink-z80`: el skill descubre y clasifica ahorros; esta herramienta intenta
aplicarlos rutina a rutina y conserva solo los cambios que superan todas las
puertas configuradas.

## Cómo funciona una ejecución

1. Crea un worktree git desechable del proyecto en una rama nueva
   `shrink/auto-<timestamp>`. Nunca toca tu checkout principal.
2. Compila cada objetivo configurado y registra su tamaño enlazado
   (`size_symbol - origin` desde el mapa, o tamaño de archivo en overlays/bancos).
3. Ordena las rutinas editables por tamaño desde el mapa del primer objetivo
   (`code_compiler` y `code_user`, más archivos `.map` de overlays si se
   configuran).
4. Hasta `--iterations` rutinas (por defecto `5`; comprueba `--max-usd`, por
   defecto `2`, antes de cada petición de generación):
   - El modelo proponente (`proposer_model`, Anthropic o compatible con OpenAI)
     recibe la fuente de la rutina, su desensamblado (`z88dk-dis` si se
     configura `binary`), las reglas del proyecto y la guía de `shrink-z80` /
     `optimize-z80`, devolviendo un reemplazo exacto o declinando.
   - Aplica la edición y recompila **todos** los objetivos.
   - Evalúa las puertas en orden: compilan todos los objetivos; baja el tamaño
     total y ningún objetivo crece; pasan los `tests` configurados; pasan los
     vectores deterministas `[[verify.ticks]]` en `z88dk-ticks` (si hay); una
     llamada independiente de revisión (`reviewer_model`) responde `EQUIVALENT`.
   - Si pasa: crea un commit por rutina registrando los deltas por objetivo y
     `HW PENDING`. Si falla: reinicia el worktree y devuelve el detalle del fallo
     hasta `max_rounds` rondas de reparación.
5. Elimina el worktree al terminar. La rama conserva los commits aceptados (o se
   borra si queda vacía). No hace `push` ni `merge` automáticamente.

La revisión por modelo es un filtro heurístico, no una demostración formal. Un
commit por rutina facilita revertir o hacer bisect ante fallos en hardware.

Las ediciones resuelven su destino real antes de escribir. Se rechazan, sin
aplicar el lote, los enlaces que salen del worktree, los alias a archivos no
editables y los archivos con varios enlaces duros.

El presupuesto usa los precios configurados. Antes de cada propuesta, revisión,
reparación o recordatorio reserva la estimación de entrada más un 10 % y 1024
tokens de margen a la tarifa de entrada más alta aplicable, y el coste máximo de
salida. Las peticiones a Anthropic usan el recuento de tokens del proveedor; las
compatibles con OpenAI usan como cota superior el tamaño UTF-8 de la petición
serializada. Si el presupuesto restante no cubre la reserva, la ejecución se
detiene y descarta el candidato pendiente. Las peticiones de generación no se
reintentan automáticamente; una respuesta incierta de la API detiene la
ejecución. Los recuentos de tokens y los precios configurados son estimaciones,
así que no es un límite de facturación aplicado por el proveedor. Mantén los
precios al día y usa los controles de gasto del proveedor si necesitas un límite
estricto. Consulta
[token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting).

## Configuración

### Anthropic (por defecto `agent.provider = "anthropic"`)

- Ejecuta `python3 tools/shrink-agent/install.py` (requiere Python 3.11+ para el
  entorno virtual; usa `--python RUTA` si hace falta). Crea `~/.z80-skills/venv`,
  solicita `ANTHROPIC_API_KEY` (y opcionalmente `ANTHROPIC_WORKSPACE_ID`),
  escribe `~/.z80-skills/.env` fuera del repositorio y verifica la clave.

  ```text
  ANTHROPIC_API_KEY=sk-ant-...
  ANTHROPIC_WORKSPACE_ID=wrkspc_...   # opcional
  ```

### Proveedores compatibles con OpenAI (`"openai"` / `"openai-compatible"`)

Configura `[agent]` en el TOML de tu proyecto para usar OpenAI, endpoints OpenAI
de Gemini, DeepSeek, Grok o servidores locales Ollama / LM Studio usando solo la
biblioteca estándar de Python (`agent.base_url`, `agent.api_key_env`):

```toml
[agent]
provider = "openai-compatible"
base_url = "https://api.openai.com/v1"
api_key_env = "OPENAI_API_KEY"
proposer_model = "gpt-5"
reviewer_model = "gpt-5"
```

Guarda la clave indicada (por ejemplo `OPENAI_API_KEY=...`) en
`~/.z80-skills/.env`. Los endpoints en `localhost` funcionan sin exigir clave API.

- Asegúrate de tener `z88dk` (`zcc`, `z88dk-z80asm`, `z88dk-dis`) y las
  herramientas de compilación del proyecto en `PATH` (además de `sjasmplus` y
  `z88dk-ticks` si activas `[[verify.ticks]]`).

## Uso

Desde cualquier host compatible dentro de un proyecto z88dk, invoca
`shrink-z80 agent` (ejecuta `winner_census.py` primero, muestra los ganadores
estructurales y pregunta antes de lanzar `shrink-agent`). Manualmente desde
terminal:

```powershell
$py = "$HOME/.z80-skills/venv/Scripts/python.exe"   # macOS/Linux: ~/.z80-skills/venv/bin/python
cd C:\dev\z80-skills\tools\shrink-agent

# Tamaños base y lista de candidatas; sin llamadas API ni rama nueva.
& $py shrink_agent.py --config examples/bitstream.toml --dry-run

# Ejecución real por defecto: 5 rutinas, parar antes de gastar $2.
& $py shrink_agent.py --config examples/bitstream.toml

# Ejecución más larga.
& $py shrink_agent.py --config examples/bitstream.toml --iterations 20 --max-usd 5

# Solo rutinas concretas.
& $py shrink_agent.py --config examples/bitstream.toml --routine format_size --routine u32_to_dec
```

Cada ejecución guarda registros en
`~/.z80-skills/shrink-runs/<proyecto>-<timestamp>/`:

- `shrink.log`: una línea por rutina (resultado, bytes, coste, totales).
- `events.jsonl`: propuestas, revisiones y salidas completas de cada puerta.

Resultados posibles: `ACCEPT`, `DECLINE`, `BADEDIT`, `NOBUILD`, `NOGAIN`,
`TESTFAIL`, `TICKS-DIFF`, `REVIEW-DIFFERENT`, `REVIEW-UNSURE`, `SKIP`, `ERROR`.

Inspecciona los commits aceptados y pruébalos en hardware real antes de fusionar:

```powershell
git -C C:\dev\BitStream log --stat main..shrink/auto-<timestamp>
```

### Supervisión desde tu agente de código

Pide a tu agente que lance `shrink-agent` en segundo plano y lea `shrink.log`
periódicamente en lugar de volcar todo el registro. La herramienta ya se detiene
al agotar presupuesto, alcanzar `max_consecutive_failures` o quedarse sin
candidatas; detén la ejecución si aparecen `NOBUILD` repetidos por un problema
del entorno.

## Opciones de configuración

Consulta [`examples/template.toml`](examples/template.toml) y
[`examples/bitstream.toml`](examples/bitstream.toml). Campos principales:

| Campo | Significado |
|---|---|
| `project.root` | Checkout principal en solo lectura (por defecto el directorio del archivo TOML). |
| `project.editable` | Patrones glob que el proponente puede editar; excluye drivers críticos de tiempo. |
| `project.python` | Intérprete sustituido para `{python}` si el build necesita paquetes externos al venv. |
| `project.rules`, `project.toolchain` | Reglas y cadena de herramientas pasadas al proponente y al revisor. |
| `project.path_map` | Reescritura de prefijos en rutas del mapa para copias generadas (ej. `{ "build/generated/" = "" }`). |
| `project.tests` | Comandos extra tras lograr ahorro, antes de revisar (`{python}` expande al Python activo). |
| `[[targets]]` | Unidades medidas (`build`, `map`, `size_symbol`, `origin`, opcional `binary`). `build` vacío reutiliza la compilación previa. `files = "build/*.OVL"` vigila overlays/bancos; `maps` opcional propone sus rutinas. |
| `agent.provider` | `"anthropic"` (por defecto), `"openai"` o `"openai-compatible"`. |
| `agent.base_url` | URL base para proveedores compatibles con OpenAI (ej. `http://localhost:11434/v1`). |
| `agent.api_key_env` | Nombre de variable leída de `--env` (`ANTHROPIC_API_KEY` o `OPENAI_API_KEY`; opcional en localhost). |
| `agent.*_model` | IDs de modelo para proponente y revisor; precios editables bajo `[prices]`. |
| `[[verify.ticks]]` | Verificación determinista opcional para rutinas hoja ASM mediante `sjasmplus` + `z88dk-ticks` (`routine`, `vectors`, `check_regs`, `flag_mask`, `max_cycles`, `harness_org`). |
| `agent.max_rounds` | Rondas de propuesta y reparación por rutina. |
| `agent.max_attempts_per_routine` | Máximo de intentos por rutina en una misma ejecución. |

## Límites

- Las fronteras de cada rutina salen del mapa del enlazador (datos inline y
  etiquetas locales hasta el siguiente símbolo cuentan en ella); revisa antes
  `--dry-run` en toolchains distintos de sccz80.
- Se omiten rutinas de más de 400 líneas.
- `[[verify.ticks]]` aplica a rutinas hoja ASM autocontenidas; la revisión por
  modelo no demuestra equivalencia en hardware real.
- Los objetivos se compilan en serie; el tiempo total depende de tu compilación.

## Tests

```powershell
& $py -m pytest -q tools/shrink-agent
```

La suite utiliza proyectos ficticios, agentes simulados y comprobaciones reales
de ensamblador/emulador que se saltan automáticamente si faltan herramientas.
