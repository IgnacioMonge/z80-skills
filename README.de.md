# Z80 Skills

![Version 0.11.1](https://img.shields.io/badge/version-0.11.1-2F855A)
![Lizenz MIT](https://img.shields.io/badge/license-MIT-blue)
![Skills 11](https://img.shields.io/badge/skills-11-informational)
![Hosts](https://img.shields.io/badge/hosts-Codex%20%7C%20Claude%20Code%20%7C%20Gemini%20%7C%20Grok-444)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)

**Sprachen:** [English](README.md) · [Español](README.es.md) · [Français](README.fr.md) · **Deutsch** · [Русский](README.ru.md) · [中文](README.zh-CN.md) · [日本語](README.ja.md)

Agent-Skills für Z80-Projekte, insbesondere ZX-Spectrum- und
ZX-Spectrum-Next-Software in Assembler, C oder gemischt mit z88dk oder SDCC.
Alle vier unterstützten Hosts — Codex, Claude Code, Gemini / Antigravity und
Grok Build — greifen auf denselben lokalen Checkout zu.

Das Bundle (`0.11.1`) enthält elf Skills: einen portablen adaptiven `workflow`,
einen schlanken Z80-Router, acht Engineering-Spezialisten und abgesicherte
BridgeZX-Übertragung. Zusätzlich liegt das optionale, unbeaufsichtigte
Größenoptimierungstool [`shrink-agent`](tools/shrink-agent/README.de.md) bei.

## Inhalt

- [Warum Z80 Skills?](#warum-z80-skills)
- [Architektur](#architektur)
- [Unterstützte Hosts](#unterstützte-hosts)
- [Schnellstart](#schnellstart)
- [Installation](#installation)
- [Welchen Skill brauche ich?](#welchen-skill-brauche-ich)
- [Verwendung](#verwendung)
- [Funktionsweise](#funktionsweise)
- [Optional: shrink-agent](#optional-shrink-agent)
- [Empfohlene Artefakte](#empfohlene-artefakte)
- [Sicherheit und Grenzen](#sicherheit-und-grenzen)
- [Repository-Struktur](#repository-struktur)
- [Entwicklung und Validierung](#entwicklung-und-validierung)
- [Lizenz](#lizenz)

## Warum Z80 Skills?

- **Belege vor Vermutungen:** Befunde sowie Byte- und Zyklus-Rankings stützen
  sich auf den aktuellen Code und frische Build-Artefakte (`.map`, `.sym`,
  `.lst`, Binärdateien); gemessene Einsparungen, Schätzungen und Hypothesen
  bleiben strikt getrennt.
- **Auch ohne tiefe ASM-Erfahrung nutzbar:** `shrink-z80` und `optimize-z80`
  nutzen dreistufige automatische Erkennung — Preflight-Trigger
  (`[auto_triggers]`), automatische Read-only-Eskalation von sicheren Pfaden zu
  tieferen Katalogen bei Stillstand sowie verständliche Einwilligung in klarer
  Sprache vor riskanten Techniken.
- **Host-agnostische Delegation:** Die eigenständige Steuerungsebene `workflow`
  bildet ihre Rollen (`explorer`, `executor`, `verifier`) auf abstrakte
  Fähigkeitsstufen (`standard`, `strong`, `max-standard`) für Codex, Claude
  Code, Gemini / Antigravity und Grok Build ab.
- **Standardmäßig schreibgeschützt:** Analysen verändern niemals den
  Hauptarbeitsbaum; Builds und Experimente laufen in isolierten Git-Worktrees.

## Architektur

```mermaid
flowchart LR
    U["Natürliche Z80 / ZX Anfrage"] --> R["route-z80"]
    R -->|"1 gewählter Spezialist"| S["audit / shrink / optimize / debug / develop / organize / document / port / send"]
    R -->|"normale begrenzte Aufgabe"| W["workflow (Light / Medium / Heavy)"]
    S --> W
    W --> E["Frische .map / .sym / .lst + isoliertes Worktree"]
```

## Unterstützte Hosts

Jeder Host liest dieselben kanonischen `skills/`-Bäume. Manuelles Kopieren ist
nicht nötig (Codex verwaltet beim Ausführen von `codex plugin add` eine eigene
versionierte Kopie).

| Host | Installation | Expliziter Aufruf | Implizite Einstiegspunkte | Status |
|---|---|---|---|---|
| Codex | Persönliches Marketplace-Plugin | `$route-z80`, `$debug-z80`, … | `route-z80`, `workflow` | Vollständig; Behavior-Evals laufen hier |
| Claude Code | Junctions (Windows) oder Symlinks (macOS, Linux) | `/route-z80`, `/debug-z80`, … | Alle elf Skills | Vollständig |
| Grok Build | `[skills].paths` in `~/.grok/config.toml` | Über den Grok-Skill-Katalog | Folgt Groks Katalog; Codex-Schranken greifen ggf. nicht | Vollständiges Skill-Laden |
| Gemini / Antigravity | `~/.gemini/config/plugins.json` über `scripts/install-for-gemini.ps1` | Natürliche Sprache oder Katalog | `route-z80`, `workflow` | Vollständiges Laden und Delegations-Mapping |

Auf jedem Host kannst du die Aufgabe einfach in natürlicher Sprache beschreiben;
`route-z80` wählt den Spezialisten aus. Heavy-Delegation passt sich an das
jeweilige Subagent- und Modellschema an (siehe [Adaptive Ausführung und
Multi-Agenten](#adaptive-ausführung-und-multi-agenten)).

## Schnellstart

1. Klone das Repository einmalig unter deinem Benutzerverzeichnis:

   ```sh
   git clone https://github.com/IgnacioMonge/z80-skills.git ~/plugins/z80-skills
   cd ~/plugins/z80-skills
   ```

2. Registriere es bei deinem Host (Details unter [Installation](#installation)):

   | Host | Befehl |
   |---|---|
   | Codex | `python3 scripts/install_personal_marketplace.py` danach `codex plugin add z80-skills@personal` |
   | Claude Code, Windows | `pwsh -File .\scripts\install-for-claude.ps1` |
   | Claude Code, macOS oder Linux | `sh scripts/install-for-claude.sh` |
   | Grok Build | `pwsh -File .\scripts\install-for-grok.ps1` |
   | Gemini / Antigravity | `pwsh -File .\scripts\install-for-gemini.ps1` |

3. Öffne eine **neue** Aufgabe oder Sitzung. Skill-Kataloge werden beim Start
   eingelesen und in laufenden Sitzungen nicht aktualisiert.

4. Installation prüfen und erste Z80-Anfrage testen:

   ```text
   route-z80 version
   ```

   ```text
   Nutze route-z80, um den passenden Spezialisten für diese Anfrage zu wählen:
   der 128K-Build stürzt nach Rückkehr aus der ISR ab.
   ```

## Installation

### Voraussetzungen

- Ein unterstützter Host: Codex, Claude Code, Gemini / Antigravity oder Grok Build.
- Git zum Klonen und Aktualisieren.
- Python 3.9 oder neuer für die Hilfsskripte (`optimize-z80` benötigt 3.11+ für
  TOML-Projektregeln; BridgeZX benötigt 3.10+; `shrink-agent` benötigt 3.11+).
  Unter Windows `python` oder `py` statt `python3` verwenden.
- PowerShell (`pwsh`) unter Windows für die Installer von Claude Code, Grok
  Build und Gemini / Antigravity.
- z88dk, SDCC, `sjasmplus` oder `z88dk-ticks` nur dann, wenn Projekt oder
  lokale Messung sie erfordern. Dieses Repository enthält keine Compiler oder
  Emulatoren.

### Codex

```sh
cd ~/plugins/z80-skills
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

`install_personal_marketplace.py` erstellt oder aktualisiert
`~/.agents/plugins/marketplace.json`, verweist mit `z80-skills` auf diesen
Checkout und belässt alle übrigen Einträge. Anschließend installiert Codex das
Plugin samt allen elf Skills.

Nur `route-z80` und `workflow` werden implizit ausgelöst. Die neun Spezialisten
bleiben explizit über `$send-bridgezx`, `$develop-z80`, `$document-z80`,
`$port-spectranext`, `$debug-z80`, `$audit-z80`, `$organize-z80`, `$shrink-z80`
und `$optimize-z80` verfügbar. Nach dem Routing lädt `route-z80` nur den
ausgewählten Spezialisten.

Halte keine doppelten Kopien, Symlinks oder Junctions unter
`~/.agents/skills/<name>` oder `~/.codex/skills/<name>`, da sie das Plugin
verdecken und Skripte wie `scripts/run_in_worktree.py` verfehlen. Bearbeite
`~/.codex/plugins/cache` niemals direkt.

### Claude Code

```powershell
pwsh -File .\scripts\install-for-claude.ps1
```

```sh
sh scripts/install-for-claude.sh
```

Beide Skripte verknüpfen `~/.claude/skills/<name>` mit `skills/<name>` für alle
elf Skills sowie `~/.claude/scripts` und `~/.claude/tools`, sodass
`../../scripts/...` und `../../tools/...` funktionieren. Veraltete Links
werden ersetzt; reale Ordner bleiben unberührt mit Warnung bestehen.

Claude Code kann jeden der elf Skills selbst laden. Sie lassen sich auch direkt
per `/develop-z80`, `/optimize-z80` usw. aufrufen.

### Grok Build

```powershell
pwsh -File .\scripts\install-for-grok.ps1
```

Fügt `<repo>/skills` zu `[skills].paths` in `~/.grok/config.toml` hinzu und
entfernt veraltete Kopien aus `~/.grok/skills` sowie `~/.claude/skills`, ohne
andere Skills anzutasten.

Falls du auf demselben Rechner auch Claude Code nutzt, gib
`-SkipClaudeCleanup` an:

```powershell
pwsh -File .\scripts\install-for-grok.ps1 -SkipClaudeCleanup
```

### Gemini / Antigravity

```powershell
pwsh -File .\scripts\install-for-gemini.ps1
```

Trägt diesen Checkout in `~/.gemini/config/plugins.json` ein (bestehende
`entries` und `inherits` bleiben erhalten), sodass Antigravity alle elf Skills
ohne Kopieren live lädt. Da der Antigravity Language Server Windows-Junctions
unter `~/.gemini/config/plugins` überspringt, entfernt der Installer dort
alte Junctions (`-ReplaceCopy` entfernt zudem alte statische Kopien). Das
Repository liefert `gemini-extension.json`, und `workflow` bildet Delegation
auf `invoke_subagent` ab (siehe
[roles](skills/workflow/references/roles.md#host-adapters)).

### Aktualisierung

```sh
cd ~/plugins/z80-skills
git pull --ff-only
```

Claude Code, Grok Build und Gemini / Antigravity lesen den aktualisierten Baum
direkt. Codex hält eine versionierte Cache-Kopie vor; führe nach dem Pull
einer neuen Release-Version erneut aus:

```sh
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

Öffne danach auf jedem Host eine neue Aufgabe oder Sitzung.

## Welchen Skill brauche ich?

| Skill | Wann verwenden | Ergebnis |
|---|---|---|
| [workflow](skills/workflow/SKILL.md) | Jede Engineering-Aufgabe (Z80 oder allgemein), bei der Aufwand und Delegation zum Risiko passen sollen. | Direkte Light-/Medium-Ausführung oder flache Heavy-Koordination mit klaren Workern. |
| [route-z80](skills/route-z80/SKILL.md) | Jede Z80-Anfrage in natürlicher Sprache, selbst wenn die Zuordnung klar scheint (außer bei expliziter Nennung). | Genau ein Spezialist oder schlichtes `workflow` für normale Aufgaben. |
| [send-bridgezx](skills/send-bridgezx/SKILL.md) | Benannte Dateien oder Ordner über BridgeZX an einen ZX oder Next senden. | Abgesicherte Übertragung an ein MAC-verifiziertes Gerät oder die bekannte IP. |
| [develop-z80](skills/develop-z80/SKILL.md) | Explizite Produktinitiative oder bestehendes SDD-Dossier (nicht für kleine Fixes). | Konzept, Spezifikation, Plan, Backlog, Umsetzung und Nachweis pro Kriterium. |
| [document-z80](skills/document-z80/SKILL.md) | Öffentliche Doku neu erstellen, umstrukturieren, prüfen oder mehrsprachig abgleichen. | Evidenzbasierte READMEs mit konsistenter Struktur über alle Sprachen. |
| [port-spectranext](skills/port-spectranext/SKILL.md) | Portierung eines bestehenden ZX-Programms auf das Spectranext-Modul (nicht Spectrum Next). | Kanonischer Einstieg, Consumer-Grenzen, Artefakt-Gates und Hardware-Übergabe. |
| [debug-z80](skills/debug-z80/SKILL.md) | Beobachteter Fehler mit unbekannter Ursache, widersprüchlichen Indizien oder Regression. | Eine falsifizierbare Kausalerklärung sowie auf Wunsch der minimale Fix. |
| [audit-z80](skills/audit-z80/SKILL.md) | Vorbeugende Korrektheitsprüfung, Change-Risk (`diff`) oder Qualitätsaudit (`craft` / `craft diff`). | Read-only-Befunde nach Schwere/Konfidenz oder gemessene Craft-Deltas mit Urteil. |
| [organize-z80](skills/organize-z80/SKILL.md) | Modulbesitz, Abhängigkeiten, Layout, Speicherbänke oder Overlays kartieren/umbauen. | Verhältnismäßige Karte, Entwurf, umkehrbarer Migrationsschritt oder No-Change-Votum. |
| [shrink-z80](skills/shrink-z80/SKILL.md) | Speicherplatz, gelinkten Code, residenten RAM, BSS/Stack, Bänke oder Overlays verkleinern. | Nettoeinsparungen nach Sicherheit und Beleglage, inkl. ASM-Outlining. |
| [optimize-z80](skills/optimize-z80/SKILL.md) | Größe, Tempo, RAM, Rendering und Latenz abwägen (inkl. ZX Spectrum Next / Z80N). | Bis zu drei priorisierte Experimente mit Nutzen, Risiko, Rollback und Test. |

### Hilfsbefehle des Bundles (`version` / `changelog`)

`route-z80`, `shrink-z80`, `optimize-z80` und `audit-z80` stellen die Modi
`version` und `changelog` über `scripts/bundle_info.py` bereit. Der Aufruf
`route-z80 version` bzw. `route-z80 changelog` zeigt installierte Version
(`0.11.1`), Git-Stand (sofern vorhanden) und aktuelle Einträge aus
[`CHANGELOG.md`](CHANGELOG.md), ohne Spezialisten zu laden.

## Verwendung

Nenne Ziel, Metrik und vorhandene Artefakte. Benenne Skills im Fließtext, mit
`$name` in Codex oder `/name` in Claude Code.

### Version und Änderungsprotokoll

```text
route-z80 version
```

```text
route-z80 changelog
```

Direkt in der Shell im Repository-Wurzelverzeichnis:

```sh
python3 scripts/bundle_info.py --version
python3 scripts/bundle_info.py --changelog --limit 10
```

### Adaptiver Workflow

```text
Nutze workflow im auto-Modus, um diese Änderung mit dem kleinsten
ausreichenden Aufwand umzusetzen und bestehende Verträge zu wahren.
```

### Z80-Routing

```text
Nutze route-z80, um den einen passenden Spezialisten für diese Z80-Anfrage zu
bestimmen, oder workflow, wenn kein Z80-Evidenzvertrag nötig ist.
```

### BridgeZX-Übertragung

```text
Nutze send-bridgezx, um build/game.nex über die zuletzt bekannte BridgeZX-IP
nach GAMES/DEMO auf meinen Spectrum Next zu senden.
```

### Repository-Dokumentation

```text
Nutze document-z80, um die README als Einstiegsseite neu zu strukturieren, jede
Build- und Hardware-Angabe zu prüfen und alle Sprachen synchron zu halten.
```

### Spezifikationsgetriebene Entwicklung

```text
Nutze develop-z80, um diese ZX-Spectrum-Next-Spielidee vom Konzept bis zur
verifizierten Umsetzung zu führen; frage nur bei offenen Produktentscheidungen.
```

### Spectranext-Cartridge-Portierung

```text
Nutze port-spectranext, um den Port dieses ZX-Programms auf die
Spectranext-Cartridge fortzusetzen; wahre das kanonische Gate und den Consumer-Schnitt.
```

### Ursachen-Debugging

```text
Nutze debug-z80, um einzugrenzen, warum dieser 128K-Build nach der ISR abstürzt.
Vor jedem Edit erst einen trennscharfen Check durchführen.
```

### Audit

```text
Nutze audit-z80 im auto-Modus für dieses gemischte ASM/C-Projekt (Priorität ABI,
ISR, Speicher) mit abschließendem Craft-Review.
```

```text
Nutze audit-z80 im diff-Modus gegen main, um Register-ABI, gemeinsamen Zustand
und Speicherbelegung dieser Änderungen zu prüfen.
```

```text
Nutze audit-z80 im craft-Modus für src/overlay und asm/overlay: Overhead
messen, idiomatische Z80/SDCC-Alternative zeigen und Urteil fällen.
```

### Organisation

```text
Nutze organize-z80 im design-Modus, um Eigentum und Banking zu kartieren und
nur den kleinsten begründeten Schnitt vorzuschlagen.
```

```text
Nutze organize-z80 im apply-Modus ausschließlich für diese freigegebene Phase;
Symbolbereiche, Maps, ABI und Rollback-Punkt erhalten.
```

### Größenreduktion

```text
Nutze shrink-z80 im scan-Modus. Gewinne mindestens 512 Byte CODE/DATA ohne
Verhaltensänderung zurück und trenne exakte von geschätzten Werten.
```

```text
Nutze shrink-z80 im compress-Modus, um Nettoersparnis und Entpack-RAM-Spitze
von ZX0/Salvador, TramaZX, ZX1, ZX2, Exomizer 3 und UPKR für diese Daten zu vergleichen.
```

[TramaZX](tools/tramazx/README.md) komprimiert auf dem PC und entpackt in
Z80-Assembler. Die Anleitung erklärt, wann ZX0, Compact oder ein gemeinsames Wörterbuch sinnvoll ist.
Für ein kleineres gemeinsames Wörterbuch teste `--train-best` mit einem niedrigeren Byte-Limit.
Teste für die endgültigen Daten die langsamere Suche mit `--train-max` und verwende mit `--dict` ein vorhandenes Wörterbuch.

### Mehrzieloptimierung

```text
Nutze optimize-z80 im Triage-Modus, um den Engpass zu finden (inkl. Z80N /
Spectrum Next, falls zutreffend) und die drei besten Experimente zu ranken.
```

```text
Nutze optimize-z80 im Measurement-Modus für eine frische Baseline in einem
temporären Worktree ohne Änderung am Hauptarbeitsbaum.
```

## Funktionsweise

### Lokale Belege vor Mythen

- Nur aktueller Quelltext und zur selben Revision passende frische Artefakte
  bestätigen Befunde oder Einsparungen.
- `.map`, `.sym`, `.lst`, erzeugter ASM-Code und Binaries gelten nur für
  identische Revision, Compiler-Flags und Zielplattform.
- Scanner, Web-Recherche und Subagenten liefern Kandidaten, keine Beweise.
- Veraltete Artefakte senken die Konfidenz ausdrücklich (`NEEDS BUILD`,
  `SPECULATIVE`).
- Bei mehreren Zielen wird nur befördert, was alle konfigurierten Grenzen
  einhält (`resident_ceiling`, `stack_gap_floor`).

### Automatische Erkennung und verständliche Einwilligung

Auch ohne tiefes ASM-Wissen gehen keine wirksamen Hebel verloren:

1. **Preflight-Trigger:** `shrink-z80` (`preflight_scan.py`,
   `[auto_triggers]`) und `optimize-z80` (`preflight.py`,
   `recommended_references`) erkennen z88dk-CRT/clib-Pragmas, SDCC-Codegrößen-Flags,
   Z80N-Next-Pfade und komprimierbare Daten automatisch.
2. **Eskalation bei Stillstand:** Analysen beginnen mit `SAFE`-Pfaden; reichen
   sie nicht, eskaliert der Skill automatisch schreibgeschützt in tiefere
   Kataloge (`size-playbook-extended.md`, `size-blackbook.md`, `asm-micro.md`,
   `demoscene-math.md`, `generated-rendering.md`).
3. **Verständliches Opt-in:** `AGGRESSIVE`, `DANGEROUS`, `EXPERIMENTAL` oder
   riskante Tricks (`undocumented`, `smc`, `sp_abuse`, `interrupt_windows`,
   `rom_dependency`) werden nie stillschweigend angewandt — Nutzen, Risiko und
   nötiger Nachweis werden vorab klar erklärt.

### Progressives Laden

Jede `SKILL.md` bleibt kompakt. Erst werden harter Vertrag und genau jene
Referenzen geladen, die zur beobachteten Lage passen.

### Deterministische Werkzeuge

Mitgelieferte Python-Analysewerkzeuge (fast ausschließlich Standardbibliothek)
profilieren Projekte, werten z88dk/SDCC-Maps aus, erkennen ASM-Outlining-Chancen
(`winner_census.py` `[outline_candidates]`), prüfen ABI-Grenzen,
Build-Aktualität und Bundle-Metadaten (`bundle_info.py`).

### Adaptive Ausführung und Multi-Agenten

Der eigenständige Skill `workflow` steuert den Ausführungsaufwand:

| Stufe | Strategie |
|---|---|
| **Light** | Haupt-Thread erledigt eine eng umgrenzte Aufgabe direkt. |
| **Medium** | Haupt-Thread arbeitet einen geordneten Ablauf direkt ab. |
| **Heavy** | Haupt-Thread koordiniert unabhängige Worker flach und begrenzt. |

Vor dem Start ordnet `workflow` jede Oberfläche als `primary-tree read-only`,
`disposable-worktree-only` oder `authorized primary-tree mutation` ein.
Heavy-Delegation mappt `explorer`, `executor` und `verifier` über das
Live-Schema des jeweiligen Hosts auf `standard`, `strong` und `max-standard`
([Host-Adapter](skills/workflow/references/roles.md#host-adapters)). Siehe auch
die [Autorisierungsrichtlinie](skills/workflow/references/authorization.md).

### Gezielte externe Recherche

Wird nur ausgelöst, wenn lokaler Code und Artefakte eine wesentliche Frage
offenlassen (Compilerfehler, Hardware-Eigenheiten, ABI/Firmware, Codecs).
Suchanfragen nutzen nur minimale normalisierte Signaturen ohne privaten Code;
jeder Finalist wird lokal geprüft.

## Optional: shrink-agent

[`tools/shrink-agent`](tools/shrink-agent/README.de.md) ist das automatische
Anwendungswerkzeug zu `shrink-z80` für z88dk-Projekte. In einem isolierten
Git-Worktree schlägt es über den konfigurierten LLM-Anbieter (`anthropic`,
`openai` oder `openai-compatible`) routinenweise Verkleinerungen vor, baut
alle Ziele neu, prüft Gesamtgröße und Projekttests, führt optional
deterministische `z88dk-ticks`-Vektorprüfungen aus (`[[verify.ticks]]`) und
erfordert ein unabhängiges Review vor jedem umkehrbaren Commit.

Benötigt Python 3.11+, eigenes Setup (`python3 tools/shrink-agent/install.py`
oder `[agent]`-Konfiguration) sowie Budgetdeckel `--max-usd` (Standard `$2`).
`/shrink-z80 agent` führt zuerst den Census aus und fragt vor dem Start nach.

## Empfohlene Artefakte

| Nachweis | Nutzen |
|---|---|
| `.asm`, `.s`, `.c`, `.h` | Aktuelle Semantik, ABI-Grenzen, Muster und Erreichbarkeit. |
| `.map`, `.sym` | Sektionen, Bänke, Bibliotheks-Pulls, Symbole und Stack-Gap. |
| `.lst` oder erzeugtes ASM | Tatsächlicher SDCC/sccz80-Code und Codegen-Kosten. |
| Binärdateien, `.tap`, `.nex`, Assets | Exakte Byte-Größe, Kompressibilität und Delta-Nachweis. |
| Build-Skripte und Flags | Reproduzierbarkeit und aktive Toolchain-/Zielschalter. |
| Zielbudgets und Policies | Speicherlimits, Verbote und Gewichtungen im Ranking. |

## Sicherheit und Grenzen

- Analysen laufen standardmäßig schreibgeschützt; Builds und Versuche nutzen
  temporäre Git-Worktrees.
- `workflow` erweitert niemals die Berechtigungen eines Domain-Skills oder
  einer Projektpolicy.
- `develop-z80`, `organize-z80`, `debug-z80`, `document-z80` und
  `port-spectranext` erlauben Änderungen am Hauptbaum nur unter ihren expliziten
  Gates.
- `send-bridgezx` wiederholt unsichere Transfers nie automatisch und prüft das
  Zielgerät vorab per Wi-Fi-MAC.
- Lokale Analysewerkzeuge benötigen keinen Netzwerkzugang (außer expliziter
  Web-Recherche oder API-Aufrufen in `shrink-agent`).
- Kein Ersatz für Compiler, zyklenexakten Profiler oder Verifikation auf echter
  Hardware; SMC, `SP`-Tricks, `DI`/`EI`-Fenster und undokumentierte Opcodes
  erfordern Risikokennzeichnung und Zielgerätetests.

## Repository-Struktur

- `skills/<name>/`: `SKILL.md`, Metadaten, Referenzen und Analyse-Skripte.
- `scripts/`: Host-Installer, `bundle_info.py`, `run_in_worktree.py`,
  `validate_skills.py`, `run_behavior_evals.py` und Testsuiten.
- `tools/shrink-agent/`: optionales Multi-Provider-Größenreduktionstool und
  `verify_ticks.py`.
- `evals/`: Routing-, Evidenz- und Policy-Datensätze mit Fixtures; Ergebnisse
  unter `evals/results/` bleiben git-ignoriert.
- `agent_docs/`: selektiver Projektkontext nach [AGENTS.md](AGENTS.md).
- `.codex-plugin/plugin.json`, `plugin.json`, `gemini-extension.json`:
  abgeglichene Host-Manifeste mit Version `0.11.1`.

Siehe [Repository-Karte](agent_docs/project_structure.md) und
[CHANGELOG.md](CHANGELOG.md).

## Entwicklung und Validierung

Abhängigkeiten für Validator und Tests einrichten:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r scripts/requirements-validation.txt pytest
```

Unter Windows PowerShell mit `.venv\Scripts\Activate.ps1` aktivieren und
`python` nutzen.

Alle lokalen Prüfungen ab Repository-Wurzel ausführen:

```sh
python3 scripts/validate_skills.py
python3 -m pytest -q
python3 skills/audit-z80/scripts/smoke_test.py
python3 skills/shrink-z80/tests/run_smoke.py
python3 scripts/bundle_info.py --version
```

`validate_skills.py` prüft alle elf Skills ohne Dateiänderungen. `pytest`
testet `scripts/`, `optimize-z80`, `send-bridgezx`, `shrink-agent`,
Doku-Parität (`scripts/test_docs_parity.py`) und `bundle_info.py`.

### Behavior-Evals (nur Codex)

Verhaltensevaluationen steuern isolierte Read-only-Codex-CLI-Sitzungen getrennt
von `pytest`:

```sh
python3 scripts/run_behavior_evals.py --dry-run
python3 scripts/run_behavior_evals.py --check-installed
python3 scripts/run_behavior_evals.py --suite evals/routing.jsonl
python3 scripts/run_behavior_evals.py --suite evals/evidence.jsonl
python3 scripts/run_behavior_evals.py --suite evals/policy.jsonl --dry-run
```

Live-Läufe verlangen Übereinstimmung von Version und SHA-256-Hashes mit
`.codex-plugin/plugin.json`. Siehe [Policy-Evaluation](evals/POLICY.md).
`evals/baseline.json` dokumentiert nur historische Läufe.

Der Runner erkennt die aktivierte `z80-skills`-Installation in jedem
Marketplace automatisch. Sind mehrere aktiviert, wählen Sie eine mit
`--plugin z80-skills@marketplace-name`.

## Lizenz

Dieses Projekt steht unter der [MIT-Lizenz](LICENSE).

Copyright © 2026 M. Ignacio Monge García.
