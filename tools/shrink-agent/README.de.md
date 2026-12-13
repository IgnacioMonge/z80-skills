# shrink-agent

**Sprachen:** [English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · **Deutsch** · [Русский](README.ru.md) · [中文](README.zh-CN.md) · [日本語](README.ja.md)

[← Zurück zur Z80-Skills-README](../../README.de.md)

Unbeaufsichtigte, evidenzgestützte Binärgrößenreduktion für z88dk-Projekte über
einen konfigurierten LLM-Anbieter (Anthropic oder OpenAI-kompatible Endpunkte).
Als ausführendes Gegenstück zum schreibgeschützten Skill `shrink-z80` versucht
dieses Tool Optimierungen Routine für Routine und übernimmt nur Änderungen, die
jedes definierte Gate bestehen.

## Ablauf eines Laufs

1. Erstellt ein temporäres Git-Worktree auf einem neuen Branch
   `shrink/auto-<timestamp>`. Der Haupt-Checkout bleibt unverändert.
2. Kompiliert alle konfigurierten Ziele und misst die gelinkte Größe jedes
   Ziels (`size_symbol - origin` aus der Map oder Dateigrößen bei Overlays/Bänken).
3. Sortiert bearbeitbare Routinen nach Größe aus der Map des ersten Ziels
   (`code_compiler` und `code_user`, optional inkl. Overlay-`.map`-Dateien).
4. Für bis zu `--iterations` Routinen (Standard `5`; prüft `--max-usd`,
   Standard `2`, vor jeder Generierungsanfrage):
   - Das konfigurierte Proposer-Modell (`proposer_model`, Anthropic oder
     OpenAI-kompatibel) erhält Quelltext, Disassembly (`z88dk-dis`, sofern
     `binary` angegeben ist), Projektregeln und Hinweise aus `shrink-z80` /
     `optimize-z80`, und liefert genau ein Search/Replace-Patch oder lehnt ab.
   - Wendet die Änderung an und baut **alle** Ziele neu.
   - Prüft Gates in fester Reihenfolge: alle Ziele bauen; Gesamtgröße sinkt und
     kein Ziel wächst; konfigurierte `tests` laufen durch; optionale
     deterministische `[[verify.ticks]]`-Vektoren stimmen in `z88dk-ticks`
     überein; ein unabhängiges Review (`reviewer_model`) liefert `EQUIVALENT`.
   - Bei Erfolg: ein Commit pro Routine mit Byte-Deltas und `HW PENDING`. Bei
     Fehlschlag: Worktree zurücksetzen und Fehlerdiagnose bis zu `max_rounds`
     Mal zurückmelden.
5. Entfernt das Worktree am Ende. Der Branch behält akzeptierte Commits (oder
   wird gelöscht, falls leer); weder Push noch Merge erfolgen automatisch.

Das Modell-Review ist ein heuristischer Filter, kein formaler Beweis. Ein
separater Commit je Routine erleichtert Bisecting und Rollback bei
Hardware-Regressionen.

Änderungen lösen vor dem Schreiben ihr tatsächliches Ziel auf. Links, die das
Worktree verlassen, Aliase auf nicht bearbeitbare Dateien und Dateien mit
mehreren Hardlinks werden abgelehnt, ohne den Stapel anzuwenden.

Das Budget nutzt die konfigurierten Preise. Vor jedem Vorschlag, Review,
Reparaturversuch oder jeder Nachfrage reserviert es die Eingabeschätzung plus
10 % und 1024 Token Puffer zum höchsten anwendbaren Eingabetarif sowie die
maximalen Ausgabekosten. Anthropic-Anfragen nutzen die Token-Zählung des
Anbieters; OpenAI-kompatible Anfragen nutzen die UTF-8-Größe der serialisierten
Anfrage als Obergrenze. Deckt das Restbudget die Reservierung nicht, endet der
Lauf und verwirft den offenen Kandidaten. Generierungsanfragen werden nicht
automatisch wiederholt; eine unsichere API-Antwort beendet den Lauf.
Token-Zählungen und Preise sind Schätzungen, also keine vom Anbieter
durchgesetzte Abrechnungsgrenze. Halten Sie die Preise aktuell und nutzen Sie
die Ausgabenkontrollen des Anbieters, wenn ein striktes Limit nötig ist. Siehe
[token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting).

## Einrichtung

### Anthropic (Standard `agent.provider = "anthropic"`)

- Führe `python3 tools/shrink-agent/install.py` aus (erfordert Python 3.11+ für
  das Venv; `--python PFAD` bei Bedarf). Erstellt `~/.z80-skills/venv`, fragt
  `ANTHROPIC_API_KEY` (und optional `ANTHROPIC_WORKSPACE_ID`) ab, speichert
  `~/.z80-skills/.env` außerhalb des Repos und prüft den Schlüssel.

  ```text
  ANTHROPIC_API_KEY=sk-ant-...
  ANTHROPIC_WORKSPACE_ID=wrkspc_...   # optional
  ```

### OpenAI-kompatible Anbieter (`"openai"` / `"openai-compatible"`)

Konfiguriere `[agent]` in deiner Projekt-TOML für OpenAI, OpenAI-Endpunkte von
Gemini, DeepSeek, Grok oder lokale Ollama- / LM-Studio-Server rein über
Pythons Standardbibliothek (`agent.base_url`, `agent.api_key_env`):

```toml
[agent]
provider = "openai-compatible"
base_url = "https://api.openai.com/v1"
api_key_env = "OPENAI_API_KEY"
proposer_model = "gpt-5"
reviewer_model = "gpt-5"
```

Hinterlege den benannten Key (z. B. `OPENAI_API_KEY=...`) in
`~/.z80-skills/.env`. Lokale `localhost`-Endpunkte laufen ohne API-Key.

- Stelle sicher, dass `z88dk` (`zcc`, `z88dk-z80asm`, `z88dk-dis`) sowie deine
  Build-Tools im `PATH` liegen (und `sjasmplus` sowie `z88dk-ticks`, falls
  `[[verify.ticks]]` aktiv ist).

## Verwendung

Rufe in einem z88dk-Projekt auf jedem unterstützten Host `shrink-z80 agent` auf
(führt zuerst `winner_census.py` aus, nennt strukturelle Gewinner und fragt vor
dem Start). Manuell in der Shell:

```powershell
$py = "$HOME/.z80-skills/venv/Scripts/python.exe"   # macOS/Linux: ~/.z80-skills/venv/bin/python
cd C:\dev\z80-skills\tools\shrink-agent

# Ausgangsgrößen und Kandidatenliste; keine API-Calls, kein Branch.
& $py shrink_agent.py --config examples/bitstream.toml --dry-run

# Standardlauf: 5 Routinen, Abbruch vor 2 USD.
& $py shrink_agent.py --config examples/bitstream.toml

# Größerer Lauf.
& $py shrink_agent.py --config examples/bitstream.toml --iterations 20 --max-usd 5

# Nur ausgewählte Routinen.
& $py shrink_agent.py --config examples/bitstream.toml --routine format_size --routine u32_to_dec
```

Protokolle landen unter `~/.z80-skills/shrink-runs/<projekt>-<zeitstempel>/`:

- `shrink.log`: eine Zeile pro Routine (Ergebnis, Bytes, Kosten, Summe).
- `events.jsonl`: vollständige Vorschläge, Reviews und Gate-Ausgaben.

Mögliche Ergebnisse: `ACCEPT`, `DECLINE`, `BADEDIT`, `NOBUILD`, `NOGAIN`,
`TESTFAIL`, `TICKS-DIFF`, `REVIEW-DIFFERENT`, `REVIEW-UNSURE`, `SKIP`, `ERROR`.

Commits nach dem Lauf prüfen und vor einem Merge auf echter Hardware testen:

```powershell
git -C C:\dev\BitStream log --stat main..shrink/auto-<timestamp>
```

### Überwachung über deinen Coding-Agenten

Lass den Agenten `shrink-agent` im Hintergrund starten und regelmäßig nur
`shrink.log` lesen statt langer Konsolenlogs. Budgetlimit,
`max_consecutive_failures` und leere Kandidatenliste stoppen den Lauf
automatisch; bei wiederholtem `NOBUILD` wegen Tooling-Fehlern manuell stoppen.

## Konfiguration

Siehe [`examples/template.toml`](examples/template.toml) und
[`examples/bitstream.toml`](examples/bitstream.toml). Wichtige Felder:

| Feld | Bedeutung |
|---|---|
| `project.root` | Schreibgeschützter Haupt-Checkout (Standard: Verzeichnis der TOML-Datei). |
| `project.editable` | Editierbare Datei-Globs; zeitkritische Treiber ausschließen. |
| `project.python` | Interpreter für `{python}`, falls der Build weitere Pakete braucht. |
| `project.rules`, `project.toolchain` | Projektregeln und Toolchain-Infos für Proposer und Reviewer. |
| `project.path_map` | Pfadpräfix-Ersetzung für Map-Einträge generierter Kopien (z. B. `{ "build/generated/" = "" }`). |
| `project.tests` | Zusätzliche Testbefehle nach Größenersparnis, vor dem Review (`{python}` wird ersetzt). |
| `[[targets]]` | Gemessene Einheiten (`build`, `map`, `size_symbol`, `origin`, optional `binary`). Leeres `build` nutzt vorheriges Build; `files = "build/*.OVL"` sichert Overlays einzeln, optionales `maps` schlägt deren Routinen vor. |
| `agent.provider` | `"anthropic"` (Standard), `"openai"` oder `"openai-compatible"`. |
| `agent.base_url` | Basis-URL für OpenAI-kompatible Endpunkte (z. B. `http://localhost:11434/v1`). |
| `agent.api_key_env` | Env-Variablenname aus `--env` (Standard `ANTHROPIC_API_KEY` bzw. `OPENAI_API_KEY`; optional lokal). |
| `agent.*_model` | Modell-IDs für Proposer/Reviewer; Preise unter `[prices]` anpassbar. |
| `[[verify.ticks]]` | Optionale deterministische ASM-Leaf-Verifikation via `sjasmplus` + `z88dk-ticks` (`routine`, `vectors`, `check_regs`, `flag_mask`, `max_cycles`, `harness_org`). |
| `agent.max_rounds` | Vorschlags- plus Reparaturrunden je Routine. |
| `agent.max_attempts_per_routine` | Maximale Versuche pro Routine in einem Lauf. |

## Grenzen

- Routinengrenzen stammen aus Linker-Maps (Inline-Daten und lokale Labels bis
  zum nächsten Symbol zählen mit); bei anderen Toolchains als sccz80 zuerst
  `--dry-run` prüfen.
- Routinen über 400 Zeilen werden übersprungen.
- `[[verify.ticks]]` richtet sich an eigenständige reine ASM-Leaf-Routinen;
  ein LLM-Review ersetzt keine Hardware-Prüfung.
- Ziele bauen sequenziell; die Laufzeit hängt direkt von der Build-Dauer ab.

## Tests

```powershell
& $py -m pytest -q tools/shrink-agent
```

Die Testsuite nutzt Dummy-Projekte, geskriptete Agenten sowie optionale
Assembler-/Emulator-Checks, die bei fehlenden Tools automatisch übersprungen
werden.
