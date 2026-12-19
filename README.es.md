# Z80 Skills

![Versión 0.11.1](https://img.shields.io/badge/version-0.11.1-2F855A)
![Licencia MIT](https://img.shields.io/badge/license-MIT-blue)
![Skills 11](https://img.shields.io/badge/skills-11-informational)
![Hosts](https://img.shields.io/badge/hosts-Codex%20%7C%20Claude%20Code%20%7C%20Gemini%20%7C%20Grok-444)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)

**Idiomas:** [English](README.md) · **Español** · [Français](README.fr.md) · [Deutsch](README.de.md) · [Русский](README.ru.md) · [中文](README.zh-CN.md) · [日本語](README.ja.md)

Skills de agente para proyectos Z80, especialmente software de ZX Spectrum y ZX
Spectrum Next escrito en ensamblador, C o ambos con z88dk o SDCC. Los cuatro
hosts compatibles — Codex, Claude Code, Gemini / Antigravity y Grok Build — se
ejecutan desde un único checkout compartido.

El paquete (`0.11.1`) incluye once skills: un `workflow` adaptativo y portable, un
selector Z80 ligero, ocho especialistas de ingeniería y envío protegido mediante
BridgeZX. También incluye una herramienta opcional de reducción de tamaño
desatendida, [`shrink-agent`](tools/shrink-agent/README.es.md).

## Índice

- [Por qué Z80 Skills](#por-qué-z80-skills)
- [Arquitectura](#arquitectura)
- [Hosts compatibles](#hosts-compatibles)
- [Inicio rápido](#inicio-rápido)
- [Instalación](#instalación)
- [¿Qué skill necesito?](#qué-skill-necesito)
- [Uso](#uso)
- [Cómo funciona](#cómo-funciona)
- [Opcional: shrink-agent](#opcional-shrink-agent)
- [Artefactos recomendados](#artefactos-recomendados)
- [Seguridad y limitaciones](#seguridad-y-limitaciones)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Desarrollo y validación](#desarrollo-y-validación)
- [Licencia](#licencia)

## Por qué Z80 Skills

- **Evidencia antes que mitos:** cada hallazgo y ranking de bytes o ciclos debe
  anclarse en el código actual y artefactos recientes (`.map`, `.sym`, `.lst`,
  binarios), separando ahorros medidos, estimaciones e hipótesis.
- **Accesible sin experiencia profunda en ASM:** `shrink-z80` y `optimize-z80`
  aplican descubrimiento automático en tres niveles — disparadores en preflight
  (`[auto_triggers]`), escalado automático de solo lectura desde carriles
  seguros hacia catálogos profundos al estancarse, y explicación clara antes de
  pedir confirmación para técnicas arriesgadas.
- **Delegación agnóstica al host:** el plano de control `workflow` asigna sus
  roles (`explorer`, `executor`, `verifier`) a niveles de capacidad abstractos
  (`standard`, `strong`, `max-standard`) entre Codex, Claude Code, Gemini /
  Antigravity y Grok Build.
- **Solo lectura por defecto:** el análisis nunca modifica tu árbol principal;
  las compilaciones y experimentos se ejecutan en worktrees git desechables.

## Arquitectura

```mermaid
flowchart LR
    U["Petición Z80 / ZX en lenguaje natural"] --> R["route-z80"]
    R -->|"1 especialista elegido"| S["audit / shrink / optimize / debug / develop / organize / document / port / send"]
    R -->|"tarea acotada ordinaria"| W["workflow (Light / Medium / Heavy)"]
    S --> W
    W --> E["Artefactos .map / .sym / .lst recientes + worktree desechable"]
```

## Hosts compatibles

Todos los hosts leen los mismos árboles canónicos de `skills/`. No hace falta
copiar nada manualmente (Codex mantiene su propia copia versionada al ejecutar
`codex plugin add`).

| Host | Instalación | Invocación explícita | Entradas implícitas | Estado |
|---|---|---|---|---|
| Codex | Plugin del marketplace personal | `$route-z80`, `$debug-z80`, … | `route-z80`, `workflow` | Completo; las evals de comportamiento se ejecutan aquí |
| Claude Code | Junctions (Windows) o enlaces simbólicos (macOS, Linux) | `/route-z80`, `/debug-z80`, … | Los once skills | Completo |
| Grok Build | `[skills].paths` en `~/.grok/config.toml` | Mediante el catálogo de skills de Grok | Sigue el catálogo de Grok; las restricciones de Codex pueden no aplicarse | Carga completa de skills |
| Gemini / Antigravity | `~/.gemini/config/plugins.json` mediante `scripts/install-for-gemini.ps1` | Lenguaje natural o catálogo | `route-z80`, `workflow` | Carga completa de skills y mapeo de delegación |

En cualquier host puedes describir la tarea en lenguaje natural para que
`route-z80` elija al especialista. La delegación multiagente Heavy se adapta a la
primitiva de subagentes y catálogo de cada host (véase [Ejecución adaptativa y
multiagente](#ejecución-adaptativa-y-multiagente)).

## Inicio rápido

1. Clona el repositorio una sola vez bajo tu directorio personal:

   ```sh
   git clone https://github.com/IgnacioMonge/z80-skills.git ~/plugins/z80-skills
   cd ~/plugins/z80-skills
   ```

2. Regístralo en tu host (detalles en [Instalación](#instalación)):

   | Host | Orden |
   |---|---|
   | Codex | `python3 scripts/install_personal_marketplace.py` y después `codex plugin add z80-skills@personal` |
   | Claude Code, Windows | `pwsh -File .\scripts\install-for-claude.ps1` |
   | Claude Code, macOS o Linux | `sh scripts/install-for-claude.sh` |
   | Grok Build | `pwsh -File .\scripts\install-for-grok.ps1` |
   | Gemini / Antigravity | `pwsh -File .\scripts\install-for-gemini.ps1` |

3. Abre una tarea o sesión **nueva**. Los catálogos se cargan al inicio y no se
   refrescan dentro de una sesión ya abierta.

4. Comprueba la instalación y prueba una petición Z80:

   ```text
   route-z80 version
   ```

   ```text
   Usa route-z80 para elegir al especialista adecuado para esta petición: el
   build de 128K se cuelga al volver de la ISR.
   ```

## Instalación

### Requisitos

- Un host compatible: Codex, Claude Code, Gemini / Antigravity o Grok Build.
- Git, para clonar y actualizar el repositorio.
- Python 3.9 o posterior para los helpers incluidos (`optimize-z80` requiere
  3.11+ para políticas TOML; el envío por BridgeZX requiere 3.10+;
  `shrink-agent` requiere 3.11+). En Windows, usa `python` o `py` donde los
  ejemplos dicen `python3`.
- PowerShell (`pwsh`) en Windows para los instaladores de Claude Code, Grok
  Build y Gemini / Antigravity.
- z88dk, SDCC, `sjasmplus` o `z88dk-ticks` solo cuando tu proyecto o medición
  local los necesiten. Este repositorio no incluye compiladores, emuladores ni
  profilers.

### Codex

```sh
cd ~/plugins/z80-skills
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

`install_personal_marketplace.py` crea o actualiza
`~/.agents/plugins/marketplace.json`, apunta la entrada `z80-skills` a este
checkout y conserva las demás entradas. Después, Codex instala el plugin con
los once skills.

Solo `route-z80` y `workflow` se invocan de forma implícita. Los nueve
especialistas permanecen disponibles explícitamente como `$send-bridgezx`,
`$develop-z80`, `$document-z80`, `$port-spectranext`, `$debug-z80`,
`$audit-z80`, `$organize-z80`, `$shrink-z80` y `$optimize-z80`. Tras enrutar,
`route-z80` carga únicamente al especialista elegido para mantener ligero el
contexto.

No mantengas copias, enlaces simbólicos ni junctions duplicadas en
`~/.agents/skills/<nombre>` ni `~/.codex/skills/<nombre>`. Ocultan al plugin y
pierden scripts del paquete como `scripts/run_in_worktree.py`. No edites
`~/.codex/plugins/cache` directamente.

### Claude Code

```powershell
pwsh -File .\scripts\install-for-claude.ps1
```

```sh
sh scripts/install-for-claude.sh
```

Ambos instaladores enlazan `~/.claude/skills/<nombre>` con `skills/<nombre>`
para los once skills, además de `~/.claude/scripts` y `~/.claude/tools` para que
resuelvan `../../scripts/...` y `../../tools/...`. Son idempotentes: reemplazan
enlaces obsoletos e informan sin borrar directorios reales existentes.

Claude Code puede cargar por sí solo cualquiera de los once skills. También se
invocan directamente con `/develop-z80`, `/optimize-z80`, etc.

### Grok Build

```powershell
pwsh -File .\scripts\install-for-grok.ps1
```

Añade `<repo>/skills` a `[skills].paths` en `~/.grok/config.toml` para que Grok
Build lea los árboles directamente. También limpia copias obsoletas de los once
skills en `~/.grok/skills` y `~/.claude/skills` sin tocar skills personales.

Si también usas Claude Code en la misma máquina, pasa `-SkipClaudeCleanup`:

```powershell
pwsh -File .\scripts\install-for-grok.ps1 -SkipClaudeCleanup
```

### Gemini / Antigravity

```powershell
pwsh -File .\scripts\install-for-gemini.ps1
```

Registra este checkout en `~/.gemini/config/plugins.json` (conservando
`entries` e `inherits` previas) para que Antigravity cargue los once skills en
vivo sin copiar archivos. El Language Server de Antigravity omite las directory
junctions de Windows bajo `~/.gemini/config/plugins`, por lo que el instalador
desvincula cualquier junction previa allí (`-ReplaceCopy` además borra una
copia estática anterior). El repositorio incluye `gemini-extension.json`, y
`workflow` asigna los roles de delegación a `invoke_subagent` (véase
[roles](skills/workflow/references/roles.md#host-adapters)).

### Actualización

```sh
cd ~/plugins/z80-skills
git pull --ff-only
```

Claude Code, Grok Build y Gemini / Antigravity leen directamente los árboles
actualizados. Codex guarda una copia versionada en caché, así que tras hacer
pull de una nueva versión vuelve a ejecutar:

```sh
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

Abre una tarea o sesión nueva en cada host para recargar los metadatos.

## ¿Qué skill necesito?

| Skill | Úsalo cuando | Obtienes |
|---|---|---|
| [workflow](skills/workflow/SKILL.md) | Cualquier tarea de ingeniería, Z80 o no, donde el esfuerzo deba ajustarse al riesgo. | Ejecución directa Light o Medium, o coordinación Heavy plana con workers acotados. |
| [route-z80](skills/route-z80/SKILL.md) | Cualquier petición Z80 en lenguaje natural, aunque parezca obvia; omítelo solo si nombras un especialista. | Un especialista seleccionado, o `workflow` para cambios acotados ordinarios. |
| [send-bridgezx](skills/send-bridgezx/SKILL.md) | Haya que enviar archivos o carpetas concretas a un ZX o Next por BridgeZX. | Transferencia protegida a una máquina verificada por MAC o a la IP conocida. |
| [develop-z80](skills/develop-z80/SKILL.md) | Exista una iniciativa explícita de producto o un dossier SDD activo (no arreglos rutinarios). | Brief, especificación, plan, backlog, implementación y evidencia por criterio. |
| [document-z80](skills/document-z80/SKILL.md) | La documentación pública necesite creación, reestructuración, revisión o paridad de idiomas. | READMEs basados en evidencia y documentación alineada entre idiomas. |
| [port-spectranext](skills/port-spectranext/SKILL.md) | Portar un programa ZX existente al cartucho Spectranext (no Spectrum Next). | Admisión canónica, límites de capa consumidor, puertas de artefactos y entrega física. |
| [debug-z80](skills/debug-z80/SKILL.md) | Exista un fallo observado de causa desconocida, evidencia conflictiva o regresión. | Una explicación causal falsable y, bajo petición, el arreglo mínimo verificado. |
| [audit-z80](skills/audit-z80/SKILL.md) | Auditoría preventiva de corrección, riesgo de cambio (`diff`) o revisión artesanal (`craft` / `craft diff`). | Hallazgos de solo lectura ordenados por severidad/confianza o deltas medidos con veredicto. |
| [organize-z80](skills/organize-z80/SKILL.md) | Haya que mapear o migrar propiedad de módulos, dependencias, bancos u overlays. | Mapa proporcional, diseño, paso reversible de migración o decisión explícita de no cambiar. |
| [shrink-z80](skills/shrink-z80/SKILL.md) | Haya que reducir almacenamiento, código enlazado, RAM residente, BSS/pila, bancos u overlays. | Reducciones netas ordenadas por seguridad y evidencia, incluido outlining ASM. |
| [optimize-z80](skills/optimize-z80/SKILL.md) | Compitan tamaño, velocidad, RAM, renderizado o latencia (incluido ZX Spectrum Next / Z80N). | Hasta tres experimentos priorizados con impacto, riesgo, rollback y validación. |

### Comandos de utilidad del paquete (`version` / `changelog`)

`route-z80`, `shrink-z80`, `optimize-z80` y `audit-z80` exponen los modos
`version` y `changelog` respaldados por `scripts/bundle_info.py`. Ejecutar
`route-z80 version` o `route-z80 changelog` muestra la versión instalada
(`0.11.1`), la revisión git (si existe) y las últimas entradas de
[`CHANGELOG.md`](CHANGELOG.md) sin cargar especialistas.

## Uso

Describe el objetivo, la métrica y los artefactos disponibles. Nombra los skills
en prosa, como `$nombre` en Codex o como `/nombre` en Claude Code.

### Versión y registro de cambios

```text
route-z80 version
```

```text
route-z80 changelog
```

Desde terminal dentro de la raíz del repositorio:

```sh
python3 scripts/bundle_info.py --version
python3 scripts/bundle_info.py --changelog --limit 10
```

### Workflow adaptativo

```text
Usa workflow en modo auto para implementar este cambio con el nivel mínimo
suficiente y preservar los contratos actuales del repositorio.
```

### Enrutamiento Z80

```text
Usa route-z80 para elegir el único especialista adecuado para esta petición del
repositorio Z80, o usa workflow si no requiere contrato de evidencia Z80.
```

### Envío por BridgeZX

```text
Usa send-bridgezx para enviar build/game.nex a mi Spectrum Next usando la
última IP conocida de BridgeZX, en GAMES/DEMO.
```

### Documentación del repositorio

```text
Usa document-z80 para reestructurar el README como entrada principal, verificar
cada orden de compilación y hardware, y mantener todos los idiomas alineados.
```

### Desarrollo dirigido por especificaciones

```text
Usa develop-z80 para llevar esta idea de juego para ZX Spectrum Next desde el
concepto hasta la implementación verificada. Avanza las fases SDD y pregunta
solo ante decisiones de producto esenciales.
```

### Portado al cartucho Spectranext

```text
Usa port-spectranext para retomar el port de este programa ZX al cartucho
Spectranext. Empieza por la puerta canónica y preserva la capa consumidor.
```

### Depuración causal

```text
Usa debug-z80 para aislar por qué este build 128K se cuelga al volver de la
ISR. Identifica al causante con una comprobación discriminante antes de editar.
```

### Auditoría

```text
Usa audit-z80 en modo auto para revisar este proyecto mixto ASM/C (prioriza ABI,
ISR y memoria) y terminar con una pasada craft.
```

```text
Usa audit-z80 en modo diff contra main para comprobar si estos cambios en C/ASM
rompen registros preservados, estado compartido o mapa de memoria.
```

```text
Usa audit-z80 en modo craft sobre src/overlay y asm/overlay. Mide el despilfarro,
propón la alternativa experta Z80/SDCC y emite veredicto.
```

### Organización

```text
Usa organize-z80 en modo design para mapear propiedad y bancos, y proponer solo
el cambio de frontera mínimo justificado.
```

```text
Usa organize-z80 en modo apply solo para esta fase aprobada; conserva símbolos,
mapas, ABI y punto de retorno.
```

### Reducción de tamaño

```text
Usa shrink-z80 en modo scan. Necesito recuperar al menos 512 bytes de CODE/DATA
sin cambiar el comportamiento, separando ahorros medidos de estimados.
```

```text
Usa shrink-z80 en modo compress para comparar ahorro neto y pico de RAM al
descomprimir con ZX0/Salvador, TramaZX, ZX1, ZX2, Exomizer 3 y UPKR.
```

[TramaZX](tools/tramazx/README.es.md) comprime en el PC y descomprime en
ASM Z80. La guía explica cuándo conservar ZX0, usar Compact o compartir un diccionario.
Para reducir el diccionario compartido, baja el límite de bytes con `--train-best`.
Para los recursos finales, prueba la búsqueda más lenta de `--train-max` y reutiliza un diccionario anterior con `--dict`.

### Optimización multiobjetivo

```text
Usa optimize-z80 en modo Triage para localizar el cuello de botella (incluidas
rutas Z80N / Spectrum Next si aplica) y devolver los tres mejores experimentos.
```

```text
Usa optimize-z80 en modo Measurement para obtener una línea base limpia en un
worktree desechable sin tocar el árbol principal.
```

## Cómo funciona

### Evidencia local antes que folclore

- Solo el código actual y artefactos recientes correspondientes a la misma
  revisión confirman un hallazgo o mejora.
- Los archivos `.map`, `.sym`, `.lst`, ASM generado y binarios cuentan únicamente
  si proceden de la misma revisión, flags y objetivo.
- Escáneres, investigación externa y subagentes generan candidatos; nunca son
  prueba por sí solos.
- Artefactos desactualizados limitan explícitamente la confianza (`NEEDS BUILD`,
  `SPECULATIVE`).
- En proyectos multiobjetivo, un cambio solo se promueve si cada objetivo cumple
  sus límites (`resident_ceiling`, `stack_gap_floor`).

### Descubrimiento automático y confirmación clara

Los usuarios sin experiencia en ASM nunca deben perder palancas útiles solo por
no nombrar pragmas o modos expertos:

1. **Disparadores en preflight:** `shrink-z80` (`preflight_scan.py` con
   `[auto_triggers]`) y `optimize-z80` (`preflight.py` con
   `recommended_references`) detectan pragmas CRT/clib de z88dk, opciones
   ABI/tamaño de SDCC, rutas Z80N Next y objetivos comprimibles.
2. **Escalado al estancarse:** las pasadas empiezan por carriles `SAFE`; si el
   ahorro o margen no basta, escalan automáticamente en solo lectura a catálogos
   profundos (`size-playbook-extended.md`, `size-blackbook.md`, `asm-micro.md`,
   `demoscene-math.md`, `generated-rendering.md`).
3. **Opt-in en lenguaje claro:** las técnicas `AGGRESSIVE`, `DANGEROUS`,
   `EXPERIMENTAL` o arriesgadas (`undocumented`, `smc`, `sp_abuse`,
   `interrupt_windows`, `rom_dependency`) nunca se aplican en silencio; antes
   se explican ganancia, riesgo y verificación requerida.

### Carga progresiva

Cada `SKILL.md` es un despachador compacto. El agente carga primero el contrato
duro y solo las referencias pertinentes al problema observado, sin saturar la
ventana de contexto.

### Herramientas deterministas

Los analizadores Python incluidos (casi todos en biblioteca estándar) perfilan
proyectos, interpretan mapas z88dk/SDCC, clasifican familias ganadoras y
candidatos de outlining en ASM (`winner_census.py` `[outline_candidates]`),
detectan patrones, auditan fronteras ABI y verifican frescura de artefactos y
metadatos (`bundle_info.py`).

### Ejecución adaptativa y multiagente

El skill independiente `workflow` actúa como plano de control compartido:

| Nivel | Estrategia |
|---|---|
| **Light** | El hilo principal ejecuta directamente una tarea acotada. |
| **Medium** | El hilo principal ejecuta un flujo ordenado multipaso. |
| **Heavy** | El hilo principal coordina workers acotados independientes en topología plana. |

Antes de despachar, `workflow` clasifica cada superficie como
`primary-tree read-only`, `disposable-worktree-only` o
`authorized primary-tree mutation`. La delegación Heavy mapea `explorer`,
`executor` y `verifier` entre los niveles `standard`, `strong` y `max-standard`
mediante el esquema vivo de cada host ([adaptadores de
host](skills/workflow/references/roles.md#host-adapters)). Consulta también la
[política de autorización](skills/workflow/references/authorization.md).

### Investigación externa dirigida

Se activa solo cuando código y artefactos locales mantienen una duda material
(fallos de compilador, hardware no documentado, ABI/firmware o arqueología de
codecs). Formula firmas mínimas normalizadas — sin subir código privado ni
identificadores del proyecto — y valida cada candidato localmente.

## Opcional: shrink-agent

[`tools/shrink-agent`](tools/shrink-agent/README.es.md) es el complemento
aplicador y desatendido de `shrink-z80` para proyectos z88dk. En una rama de
worktree desechable propone reducciones de tamaño rutina a rutina mediante el
proveedor LLM configurado (`anthropic`, `openai` o `openai-compatible`),
recompila todos los objetivos, valida tamaño y tests, opcionalmente compara
vectores deterministas en `z88dk-ticks` (`[[verify.ticks]]`) y exige revisión
independiente antes de crear un commit reversible por rutina aceptada.

Requiere Python 3.11+, su propia configuración (`python3
tools/shrink-agent/install.py` para Anthropic o tabla `[agent]` para endpoints
compatibles con OpenAI) y tope `--max-usd` (`$2` por defecto). `/shrink-z80 agent`
ejecuta el censo primero y pide confirmación antes de lanzarlo.

## Artefactos recomendados

| Evidencia | Utilidad |
|---|---|
| `.asm`, `.s`, `.c`, `.h` | Semántica actual, fronteras ABI, patrones y alcanzabilidad. |
| `.map`, `.sym` | Secciones, bancos, arrastres de librería, símbolos y stack gap. |
| `.lst` o ASM generado | Comportamiento real de SDCC/sccz80 y coste generado. |
| Binarios, `.tap`, `.nex`, assets | Tamaño exacto en bytes, compresibilidad y deltas reales. |
| Scripts y flags de compilación | Reproducibilidad y switches activos del compilador. |
| Límites y políticas por objetivo | Techos de memoria, técnicas prohibidas y pesos de ranking. |

## Seguridad y limitaciones

- Los análisis son de solo lectura por defecto; las compilaciones y pruebas
  usan worktrees git desechables.
- `workflow` nunca amplía los permisos declarados por un skill o política.
- `develop-z80`, `organize-z80`, `debug-z80`, `document-z80` y
  `port-spectranext` restringen ediciones al árbol principal según sus puertas.
- `send-bridgezx` nunca reintenta transferencias dudosas y valida la máquina por
  MAC Wi-Fi antes de enviar datos.
- Los analizadores locales no acceden a la red (salvo investigación externa
  explícita o llamadas API de `shrink-agent`).
- No sustituye compilador, perfilador exacto por ciclo ni verificación en
  hardware real; SMC, abuso de `SP`, ventanas `DI`/`EI` y opcodes no
  documentados requieren etiqueta de riesgo y validación en máquina real.

## Estructura del repositorio

- `skills/<nombre>/`: `SKILL.md`, metadatos, referencias y analizadores.
- `scripts/`: instaladores de hosts, `bundle_info.py`, `run_in_worktree.py`,
  `validate_skills.py`, `run_behavior_evals.py` y suites de tests.
- `tools/shrink-agent/`: herramienta opcional multiproveedor de reducción de
  tamaño y `verify_ticks.py`.
- `evals/`: suites de routing, evidencia y política con fixtures; resultados bajo
  `evals/results/` permanecen ignorados.
- `agent_docs/`: contexto selectivo regido por [AGENTS.md](AGENTS.md).
- `.codex-plugin/plugin.json`, `plugin.json`, `gemini-extension.json`:
  manifiestos de host alineados en la versión `0.11.1`.

Consulta el [mapa del repositorio](agent_docs/project_structure.md) y
[CHANGELOG.md](CHANGELOG.md).

## Desarrollo y validación

Instala las dependencias de validación y tests:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r scripts/requirements-validation.txt pytest
```

En Windows PowerShell, activa con `.venv\Scripts\Activate.ps1` y usa `python`.

Ejecuta las comprobaciones completas desde la raíz del repositorio:

```sh
python3 scripts/validate_skills.py
python3 -m pytest -q
python3 skills/audit-z80/scripts/smoke_test.py
python3 skills/shrink-z80/tests/run_smoke.py
python3 scripts/bundle_info.py --version
```

`validate_skills.py` valida los once skills sin alterar archivos. `pytest`
ejecuta los tests de `scripts/`, `optimize-z80`, `send-bridgezx`,
`shrink-agent`, paridad de documentación (`scripts/test_docs_parity.py`) y
`bundle_info.py`.

### Evals de comportamiento (solo Codex)

Las evaluaciones de comportamiento usan sesiones aisladas de solo lectura de
Codex CLI aparte de `pytest`:

```sh
python3 scripts/run_behavior_evals.py --dry-run
python3 scripts/run_behavior_evals.py --check-installed
python3 scripts/run_behavior_evals.py --suite evals/routing.jsonl
python3 scripts/run_behavior_evals.py --suite evals/evidence.jsonl
python3 scripts/run_behavior_evals.py --suite evals/policy.jsonl --dry-run
```

Las ejecuciones reales exigen que la versión y hashes instalados coincidan con
`.codex-plugin/plugin.json`. Consulta [evaluación de políticas](evals/POLICY.md).
`evals/baseline.json` conserva únicamente resultados históricos.

El runner detecta automáticamente la instalación habilitada de `z80-skills` en
cualquier marketplace. Si hay varias habilitadas, elige una con
`--plugin z80-skills@nombre-del-marketplace`.

## Licencia

Este proyecto está licenciado bajo la [Licencia MIT](LICENSE).

Copyright © 2026 M. Ignacio Monge García.
