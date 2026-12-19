# Z80 Skills

![Version 0.11.1](https://img.shields.io/badge/version-0.11.1-2F855A)
![Licence MIT](https://img.shields.io/badge/license-MIT-blue)
![Skills 11](https://img.shields.io/badge/skills-11-informational)
![Hôtes](https://img.shields.io/badge/hosts-Codex%20%7C%20Claude%20Code%20%7C%20Gemini%20%7C%20Grok-444)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB)

**Langues :** [English](README.md) · [Español](README.es.md) · **Français** · [Deutsch](README.de.md) · [Русский](README.ru.md) · [中文](README.zh-CN.md) · [日本語](README.ja.md)

Skills d'agent pour projets Z80, en particulier les logiciels ZX Spectrum et ZX
Spectrum Next écrits en assembleur, en C ou les deux avec z88dk ou SDCC. Les
quatre hôtes pris en charge — Codex, Claude Code, Gemini / Antigravity et Grok
Build — fonctionnent depuis un seul dépôt local partagé.

Ce bundle (`0.11.1`) regroupe onze skills : un `workflow` adaptatif portable, un
routeur Z80 léger, huit spécialistes d'ingénierie et le transfert sécurisé via
BridgeZX. Il inclut aussi un outil autonome optionnel de réduction de taille,
[`shrink-agent`](tools/shrink-agent/README.fr.md).

## Sommaire

- [Pourquoi Z80 Skills](#pourquoi-z80-skills)
- [Architecture](#architecture)
- [Hôtes pris en charge](#hôtes-pris-en-charge)
- [Démarrage rapide](#démarrage-rapide)
- [Installation](#installation)
- [Quel skill choisir](#quel-skill-choisir)
- [Utilisation](#utilisation)
- [Fonctionnement](#fonctionnement)
- [Outil optionnel shrink-agent](#outil-optionnel-shrink-agent)
- [Artefacts recommandés](#artefacts-recommandés)
- [Sécurité et limites](#sécurité-et-limites)
- [Structure du dépôt](#structure-du-dépôt)
- [Développement et validation](#développement-et-validation)
- [Licence](#licence)

## Pourquoi Z80 Skills

- **Des preuves avant les rumeurs :** chaque constat et classement d'octets ou
  de cycles s'appuie sur le code courant et des artefacts de compilation récents
  (`.map`, `.sym`, `.lst`, binaires), en séparant gains mesurés, estimations et
  hypothèses.
- **Accessible sans expertise avancée en assembleur :** `shrink-z80` et
  `optimize-z80` appliquent une découverte automatique à trois niveaux —
  déclencheurs au preflight (`[auto_triggers]`), escalade automatique en lecture
  seule des pistes sûres vers les catalogues avancés en cas de blocage, et
  validation explicite en langage clair avant toute technique risquée.
- **Délégation agnostique à l'hôte :** le plan de contrôle `workflow` associe
  ses rôles (`explorer`, `executor`, `verifier`) à des niveaux abstraits
  (`standard`, `strong`, `max-standard`) sur Codex, Claude Code, Gemini /
  Antigravity et Grok Build.
- **Lecture seule par défaut :** l'analyse ne modifie jamais votre copie de
  travail principale ; compilations et expériences tournent dans des worktrees
  git jetables.

## Architecture

```mermaid
flowchart LR
    U["Requête Z80 / ZX en langage naturel"] --> R["route-z80"]
    R -->|"1 spécialiste choisi"| S["audit / shrink / optimize / debug / develop / organize / document / port / send"]
    R -->|"tâche bornée courante"| W["workflow (Light / Medium / Heavy)"]
    S --> W
    W --> E["Artefacts .map / .sym / .lst récents + worktree jetable"]
```

## Hôtes pris en charge

Tous les hôtes lisent les mêmes répertoires canoniques `skills/`. Aucune copie
manuelle n'est requise (Codex gère son propre cache versionné via
`codex plugin add`).

| Hôte | Installation | Invocation explicite | Points d'entrée implicites | Statut |
|---|---|---|---|---|
| Codex | Plugin du marketplace personnel | `$route-z80`, `$debug-z80`, … | `route-z80`, `workflow` | Complet ; les évaluations comportementales tournent ici |
| Claude Code | Jonctions (Windows) ou liens symboliques (macOS, Linux) | `/route-z80`, `/debug-z80`, … | Les onze skills | Complet |
| Grok Build | `[skills].paths` dans `~/.grok/config.toml` | Via le catalogue de skills Grok | Suit le catalogue Grok ; les restrictions Codex peuvent ne pas s'appliquer | Chargement complet des skills |
| Gemini / Antigravity | `~/.gemini/config/plugins.json` via `scripts/install-for-gemini.ps1` | Langage naturel ou catalogue | `route-z80`, `workflow` | Chargement complet des skills et délégation |

Dans chaque hôte, décrivez simplement la tâche en langage naturel : `route-z80`
choisit le bon spécialiste. La délégation Heavy s'adapte aux sous-agents et aux
modèles de l'hôte (voir [Exécution adaptative et
multi-agent](#exécution-adaptative-et-multi-agent)).

## Démarrage rapide

1. Clonez le dépôt une seule fois dans votre répertoire personnel :

   ```sh
   git clone https://github.com/IgnacioMonge/z80-skills.git ~/plugins/z80-skills
   cd ~/plugins/z80-skills
   ```

2. Enregistrez-le auprès de votre hôte (détails dans [Installation](#installation)) :

   | Hôte | Commande |
   |---|---|
   | Codex | `python3 scripts/install_personal_marketplace.py` puis `codex plugin add z80-skills@personal` |
   | Claude Code, Windows | `pwsh -File .\scripts\install-for-claude.ps1` |
   | Claude Code, macOS ou Linux | `sh scripts/install-for-claude.sh` |
   | Grok Build | `pwsh -File .\scripts\install-for-grok.ps1` |
   | Gemini / Antigravity | `pwsh -File .\scripts\install-for-gemini.ps1` |

3. Ouvrez une **nouvelle** session ou tâche. Les catalogues sont chargés au
   démarrage et ne se rechargent pas dans une session ouverte.

4. Vérifiez l'installation et essayez une demande Z80 :

   ```text
   route-z80 version
   ```

   ```text
   Utilise route-z80 pour choisir le bon spécialiste pour cette demande : le
   build 128K plante au retour de l'ISR.
   ```

## Installation

### Prérequis

- Un hôte compatible : Codex, Claude Code, Gemini / Antigravity ou Grok Build.
- Git pour cloner et mettre à jour le dépôt.
- Python 3.9+ pour les utilitaires inclus (`optimize-z80` exige 3.11+ pour lire
  une politique TOML ; BridgeZX exige 3.10+ ; `shrink-agent` exige 3.11+). Sous
  Windows, utilisez `python` ou `py` à la place de `python3`.
- PowerShell (`pwsh`) sous Windows pour les installateurs Claude Code, Grok Build
  et Gemini / Antigravity.
- z88dk, SDCC, `sjasmplus` ou `z88dk-ticks` uniquement si votre projet ou une
  mesure locale les exige. Ce dépôt n'inclut aucun compilateur ni émulateur.

### Codex

```sh
cd ~/plugins/z80-skills
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

`install_personal_marketplace.py` crée ou met à jour
`~/.agents/plugins/marketplace.json`, pointe l'entrée `z80-skills` vers ce
dépôt et conserve les autres entrées. Codex installe ensuite le plugin avec les
onze skills.

Seuls `route-z80` et `workflow` sont invoqués implicitement. Les neuf
spécialistes restent disponibles via `$send-bridgezx`, `$develop-z80`,
`$document-z80`, `$port-spectranext`, `$debug-z80`, `$audit-z80`,
`$organize-z80`, `$shrink-z80` et `$optimize-z80`. Après routage, `route-z80`
ne charge que le spécialiste retenu.

Ne conservez pas de copies ni de liens en double sous `~/.agents/skills/<nom>`
ou `~/.codex/skills/<nom>` : ils masquent le plugin et omettent les scripts du
paquet comme `scripts/run_in_worktree.py`. Ne modifiez jamais directement
`~/.codex/plugins/cache`.

### Claude Code

```powershell
pwsh -File .\scripts\install-for-claude.ps1
```

```sh
sh scripts/install-for-claude.sh
```

Les deux scripts relient `~/.claude/skills/<nom>` à `skills/<nom>` pour les
onze skills, ainsi que `~/.claude/scripts` et `~/.claude/tools` afin de résoudre
`../../scripts/...` et `../../tools/...`. Ils sont idempotents : les liens
obsolètes sont remplacés, tandis que d'éventuels répertoires réels sont signalés
sans être supprimés.

Claude Code peut charger de lui-même chacun des onze skills. On peut aussi les
appeler directement avec `/develop-z80`, `/optimize-z80`, etc.

### Grok Build

```powershell
pwsh -File .\scripts\install-for-grok.ps1
```

Ajoute `<repo>/skills` à `[skills].paths` dans `~/.grok/config.toml` pour lire
les skills directement sur disque. Supprime aussi les copies obsolètes dans
`~/.grok/skills` et `~/.claude/skills` sans toucher aux autres skills.

Si vous utilisez aussi Claude Code sur la même machine, ajoutez
`-SkipClaudeCleanup` :

```powershell
pwsh -File .\scripts\install-for-grok.ps1 -SkipClaudeCleanup
```

### Gemini / Antigravity

```powershell
pwsh -File .\scripts\install-for-gemini.ps1
```

Enregistre ce dépôt dans `~/.gemini/config/plugins.json` (en préservant les
entrées et `inherits` existants) afin qu'Antigravity charge les onze skills sans
copie. Comme le Language Server d'Antigravity ignore les jonctions Windows sous
`~/.gemini/config/plugins`, l'installateur supprime d'abord toute jonction
héritée (`-ReplaceCopy` supprime aussi une ancienne copie statique). Le dépôt
fournit `gemini-extension.json`, et `workflow` mappe la délégation sur
`invoke_subagent` (voir [roles](skills/workflow/references/roles.md#host-adapters)).

### Mise à jour

```sh
cd ~/plugins/z80-skills
git pull --ff-only
```

Claude Code, Grok Build et Gemini / Antigravity lisent directement les fichiers
mis à jour. Codex maintient un cache versionné : après un `pull` publiant une
nouvelle version, réexécutez :

```sh
python3 scripts/install_personal_marketplace.py
codex plugin add z80-skills@personal
```

Ouvrez ensuite une nouvelle session sur chaque hôte pour recharger le catalogue.

## Quel skill choisir

| Skill | Quand l'utiliser | Résultat fourni |
|---|---|---|
| [workflow](skills/workflow/SKILL.md) | Toute tâche d'ingénierie (Z80 ou non) où l'effort doit s'adapter au risque. | Exécution directe Light/Medium, ou coordination Heavy à plat avec workers bornés. |
| [route-z80](skills/route-z80/SKILL.md) | Toute demande Z80 en langage naturel, même évidente ; à ignorer si vous nommez déjà un spécialiste. | Un spécialiste unique, ou `workflow` pour une correction bornée ordinaire. |
| [send-bridgezx](skills/send-bridgezx/SKILL.md) | Envoyer des fichiers ou dossiers nommés vers un ZX ou Next via BridgeZX. | Transfert sécurisé vers une machine identifiée par MAC ou IP connue. |
| [develop-z80](skills/develop-z80/SKILL.md) | Initiative produit explicite ou dossier SDD actif (pas pour de simples correctifs). | Brief, spécification, plan, backlog, implémentation et preuves par critère. |
| [document-z80](skills/document-z80/SKILL.md) | Créer, restructurer, vérifier ou synchroniser la documentation publique multilingue. | READMEs fondés sur des preuves et alignés entre toutes les langues maintenues. |
| [port-spectranext](skills/port-spectranext/SKILL.md) | Porter un programme ZX existant vers la cartouche Spectranext (pas le Spectrum Next). | Prise en charge canonique, frontières client, contrôle d'artefacts et livraison. |
| [debug-z80](skills/debug-z80/SKILL.md) | Une panne observée reste sans cause claire, avec indices contradictoires ou régression. | Une explication causale réfutable et, sur demande, un correctif minimal vérifié. |
| [audit-z80](skills/audit-z80/SKILL.md) | Audit préventif, risque d'un changement (`diff`) ou revue de qualité (`craft` / `craft diff`). | Constats en lecture seule par gravité/confiance, ou deltas mesurés avec verdict. |
| [organize-z80](skills/organize-z80/SKILL.md) | Cartographier ou migrer modules, dépendances, banques ou overlays. | Carte proportionnée, architecture, étape réversible ou refus argumenté de modifier. |
| [shrink-z80](skills/shrink-z80/SKILL.md) | Réduire taille disque, code lié, RAM résidente, BSS/pile, banques ou overlays. | Gains nets classés par sûreté et preuve, y compris mise en sous-routines ASM. |
| [optimize-z80](skills/optimize-z80/SKILL.md) | Arbitrer entre taille, vitesse, RAM, affichage et latence (y compris Spectrum Next / Z80N). | Jusqu'à trois expériences priorisées avec gain, risque, retour arrière et validation. |

### Commandes utilitaires du bundle (`version` / `changelog`)

`route-z80`, `shrink-z80`, `optimize-z80` et `audit-z80` exposent les modes
`version` et `changelog` via `scripts/bundle_info.py`. Lancer `route-z80
version` ou `route-z80 changelog` affiche la version installée (`0.11.1`), la
révision git (si présente) et les dernières entrées de
[`CHANGELOG.md`](CHANGELOG.md) sans charger de spécialiste.

## Utilisation

Précisez la cible, l'objectif et les artefacts disponibles. Nommez les skills
en texte libre, avec `$nom` sous Codex ou `/nom` sous Claude Code.

### Version et historique des changements

```text
route-z80 version
```

```text
route-z80 changelog
```

Depuis la ligne de commande à la racine du dépôt :

```sh
python3 scripts/bundle_info.py --version
python3 scripts/bundle_info.py --changelog --limit 10
```

### Workflow adaptatif

```text
Utilise workflow en mode auto pour implémenter cette modification au niveau
minimal suffisant tout en préservant les contrats existants du dépôt.
```

### Routage Z80

```text
Utilise route-z80 pour sélectionner l'unique spécialiste pertinent pour cette
demande Z80, ou workflow si aucun contrat de preuve Z80 n'est nécessaire.
```

### Envoi BridgeZX

```text
Utilise send-bridgezx pour envoyer build/game.nex vers mon Spectrum Next avec
la dernière IP BridgeZX connue, dans GAMES/DEMO.
```

### Documentation du dépôt

```text
Utilise document-z80 pour restructurer le README comme page d'entrée, vérifier
chaque commande et fait matériel, et aligner toutes les langues maintenues.
```

### Développement guidé par spécifications

```text
Utilise develop-z80 pour mener cette idée de jeu ZX Spectrum Next du concept à
l'implémentation vérifiée. Enchaîne les phases SDD et ne questionne que sur les
décisions produit indispensables.
```

### Portage cartouche Spectranext

```text
Utilise port-spectranext pour reprendre le portage de ce programme ZX vers la
cartouche Spectranext. Commence par le portail canonique et préserve l'interface
consommateur.
```

### Débogage causal

```text
Utilise debug-z80 pour isoler pourquoi ce build 128K plante au retour de l'ISR.
Identifie la cause par un test discriminant avant toute édition.
```

### Audit

```text
Utilise audit-z80 en mode auto pour auditer ce projet mixte ASM/C (priorité ABI,
ISR et mémoire) puis termine par une passe craft.
```

```text
Utilise audit-z80 en mode diff par rapport à main pour vérifier si ces ajouts
C/ASM brisent les registres préservés, l'état partagé ou la carte mémoire.
```

```text
Utilise audit-z80 en mode craft sur src/overlay et asm/overlay. Mesure le
gaspillage, propose l'alternative experte Z80/SDCC et rends un verdict.
```

### Organisation

```text
Utilise organize-z80 en mode design pour cartographier banques et dépendances,
puis proposer uniquement la frontière minimale justifiée.
```

```text
Utilise organize-z80 en mode apply pour cette tranche approuvée seulement ;
préserve portées de symboles, cartes, ABI et point de retour.
```

### Réduction de taille

```text
Utilise shrink-z80 en mode scan. Récupère au moins 512 octets de CODE/DATA sans
changer le comportement, en séparant gains mesurés et estimés.
```

```text
Utilise shrink-z80 en mode compress pour comparer gains nets et pic RAM de
décompression entre ZX0/Salvador, TramaZX, ZX1, ZX2, Exomizer 3 et UPKR sur ces actifs.
```

[TramaZX](tools/tramazx/README.md) compresse sur PC et décompresse en
assembleur Z80. Le guide explique quand conserver ZX0, passer à Compact ou partager un dictionnaire.
Pour réduire le dictionnaire partagé, essayez `--train-best` avec une limite en octets plus basse.
Pour les ressources finales, essayez la recherche plus lente de `--train-max` et réutilisez un dictionnaire existant avec `--dict`.

### Optimisation multi-objectif

```text
Utilise optimize-z80 en mode Triage pour trouver le goulot réel (y compris les
pistes Z80N / Spectrum Next si ciblées) et classer les trois meilleures pistes.
```

```text
Utilise optimize-z80 en mode Measurement pour établir une base fraîche dans un
worktree jetable sans toucher au répertoire principal.
```

## Fonctionnement

### Preuves locales avant folklore

- Seuls le code courant et des artefacts frais issus de la même révision
  confirment un constat ou un gain.
- `.map`, `.sym`, `.lst`, ASM généré et binaires ne font preuve que pour une
  révision, des options et une cible identiques.
- Scanners, recherches externes et agents produisent des pistes, jamais des
  certitudes.
- Des artefacts périmés plafonnent la confiance (`NEEDS BUILD`, `SPECULATIVE`).
- En multi-cibles, chaque cible doit respecter ses propres seuils
  (`resident_ceiling`, `stack_gap_floor`).

### Découverte automatique et consentement explicite

Même sans maîtriser les options bas niveau, vous bénéficiez des leviers utiles :

1. **Déclencheurs au preflight :** `shrink-z80` (`preflight_scan.py`,
   `[auto_triggers]`) et `optimize-z80` (`preflight.py`,
   `recommended_references`) détectent pragmas CRT/clib z88dk, options de taille
   SDCC, extensions Z80N Next et actifs compressibles.
2. **Escalade sur blocage :** les pistes `SAFE` passent en premier ; si l'objectif
   reste hors d'atteinte, le skill élargit automatiquement l'analyse en lecture
   seule (`size-playbook-extended.md`, `size-blackbook.md`, `asm-micro.md`,
   `demoscene-math.md`, `generated-rendering.md`).
3. **Validation en langage clair :** toute technique `AGGRESSIVE`, `DANGEROUS`,
   `EXPERIMENTAL` ou risquée (`undocumented`, `smc`, `sp_abuse`,
   `interrupt_windows`, `rom_dependency`) requiert votre accord après exposé du
   gain, du risque et des tests exigés.

### Chargement progressif

Chaque `SKILL.md` reste compact. L'agent ne charge que le contrat strict et les
références utiles au problème constaté afin de préserver la fenêtre de contexte.

### Outils déterministes

Les analyseurs Python fournis (principalement en bibliothèque standard) profilent
le projet, lisent les cartes z88dk/SDCC, classent les familles gagnantes et
séquences ASM factorisables (`winner_census.py` `[outline_candidates]`),
vérifient l'ABI, la fraîcheur des builds et les métadonnées (`bundle_info.py`).

### Exécution adaptative et multi-agent

Le skill autonome `workflow` assure le contrôle d'exécution partagé :

| Niveau | Stratégie |
|---|---|
| **Light** | Le fil principal traite directement une tâche bornée. |
| **Medium** | Le fil principal exécute une séquence ordonnée multi-étapes. |
| **Heavy** | Le fil principal coordonne des workers indépendants à plat. |

Avant d'allouer des workers, `workflow` classe chaque surface en
`primary-tree read-only`, `disposable-worktree-only` ou
`authorized primary-tree mutation`. La délégation Heavy associe `explorer`,
`executor` et `verifier` aux paliers `standard`, `strong` et `max-standard` via
le schéma actif de l'hôte ([adaptateurs d'hôtes](skills/workflow/references/roles.md#host-adapters)).
Voir aussi la [politique d'autorisation](skills/workflow/references/authorization.md).

### Recherche externe ciblée

Déclenchée uniquement lorsqu'une incertitude matérielle persiste dans le code
local (bogue de compilateur, matériel non documenté, cas limite firmware/ABI ou
codec). Les requêtes emploient des signatures minimales anonymisées — sans jamais
exposer de code privé — et tout finaliste est revalidé localement.

## Outil optionnel shrink-agent

[`tools/shrink-agent`](tools/shrink-agent/README.fr.md) est le compagnon
automatisé de `shrink-z80` pour projets z88dk. Dans un worktree git jetable, il
propose des réductions routine par routine via le fournisseur LLM configuré
(`anthropic`, `openai` ou `openai-compatible`), recompile toutes les cibles,
contrôle taille et tests, exécute optionnellement la vérification déterministe
sur `z88dk-ticks` (`[[verify.ticks]]`) et exige une revue indépendante avant un
commit réversible par routine validée.

Il requiert Python 3.11+, son installation dédiée (`python3
tools/shrink-agent/install.py` ou section `[agent]`) et respecte `--max-usd`
(`$2` par défaut). `/shrink-z80 agent` lance le recensement avant de demander
confirmation.

## Artefacts recommandés

| Preuve | Utilité |
|---|---|
| `.asm`, `.s`, `.c`, `.h` | Sémantique courante, frontières ABI, idiomes et accessibilité. |
| `.map`, `.sym` | Sections, banques, appels de bibliothèques, symboles et pile libre. |
| `.lst` ou ASM généré | Code généré réel sous SDCC/sccz80 et coût des séquences. |
| Binaires, `.tap`, `.nex`, actifs | Taille exacte en octets, compressibilité et preuve des écarts. |
| Scripts et options de compilation | Reproductibilité et options actives de la chaîne d'outils. |
| Budgets et politiques par cible | Plafonds mémoire, interdictions et pondérations de classement. |

## Sécurité et limites

- Les analyses sont en lecture seule par défaut ; compilations et essais usent de
  worktrees jetables.
- `workflow` n'élargit jamais les permissions accordées par un skill ou une règle
  du projet.
- `develop-z80`, `organize-z80`, `debug-z80`, `document-z80` et
  `port-spectranext` limitent toute écriture directe à leurs garde-fous.
- `send-bridgezx` ne relance jamais un transfert incertain et vérifie la machine
  par son adresse MAC Wi-Fi avant l'envoi.
- Les analyseurs fournis opèrent hors ligne (hors recherche externe explicite ou
  appels API de `shrink-agent`).
- Ce bundle ne remplace ni un compilateur, ni un profileur cycle par cycle, ni
  une validation sur machine réelle ; SMC, manipulation de `SP`, fenêtres
  `DI`/`EI` et opcodes non documentés exigent balisage de risque et test cible.

## Structure du dépôt

- `skills/<nom>/` : `SKILL.md`, métadonnées, références et scripts.
- `scripts/` : installateurs d'hôtes, `bundle_info.py`, `run_in_worktree.py`,
  `validate_skills.py`, `run_behavior_evals.py` et suites de tests.
- `tools/shrink-agent/` : boucle autonome multi-fournisseurs et `verify_ticks.py`.
- `evals/` : jeux de routage, preuve et politique avec fixtures ; `evals/results/`
  est ignoré par git.
- `agent_docs/` : contexte sélectif encadré par [AGENTS.md](AGENTS.md).
- `.codex-plugin/plugin.json`, `plugin.json`, `gemini-extension.json` :
  manifestes synchronisés en version `0.11.1`.

Voir la [carte du dépôt](agent_docs/project_structure.md) et
[CHANGELOG.md](CHANGELOG.md).

## Développement et validation

Installez les dépendances de validation et de test :

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r scripts/requirements-validation.txt pytest
```

Sous Windows PowerShell, activez `.venv\Scripts\Activate.ps1` et lancez `python`.

Exécutez les contrôles complets depuis la racine du dépôt :

```sh
python3 scripts/validate_skills.py
python3 -m pytest -q
python3 skills/audit-z80/scripts/smoke_test.py
python3 skills/shrink-z80/tests/run_smoke.py
python3 scripts/bundle_info.py --version
```

`validate_skills.py` vérifie les onze skills sans modifier aucun fichier.
`pytest` exécute les suites de `scripts/`, `optimize-z80`, `send-bridgezx`,
`shrink-agent`, la parité documentaire (`scripts/test_docs_parity.py`) et
`bundle_info.py`.

### Évaluations comportementales (Codex uniquement)

Ces évaluations pilotent des sessions isolées Codex CLI en lecture seule :

```sh
python3 scripts/run_behavior_evals.py --dry-run
python3 scripts/run_behavior_evals.py --check-installed
python3 scripts/run_behavior_evals.py --suite evals/routing.jsonl
python3 scripts/run_behavior_evals.py --suite evals/evidence.jsonl
python3 scripts/run_behavior_evals.py --suite evals/policy.jsonl --dry-run
```

Une exécution réelle vérifie que le plugin Codex installé correspond en version
et empreintes à `.codex-plugin/plugin.json`. Voir [l'évaluation de
politique](evals/POLICY.md). `evals/baseline.json` conserve uniquement les
résultats historiques.

Le runner détecte automatiquement l'installation activée de `z80-skills` dans
n'importe quelle marketplace. Si plusieurs sont activées, choisissez-en une avec
`--plugin z80-skills@nom-de-la-marketplace`.

## Licence

Ce projet est publié sous [Licence MIT](LICENSE).

Copyright © 2026 M. Ignacio Monge García.
