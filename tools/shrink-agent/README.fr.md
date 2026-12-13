# shrink-agent

**Langues :** [English](README.md) · [Español](README.es.md) · **Français** · [Deutsch](README.de.md) · [Русский](README.ru.md) · [中文](README.zh-CN.md) · [日本語](README.ja.md)

[← Retour au README Z80 Skills](../../README.fr.md)

Réduction autonome de la taille binaire pour projets z88dk, encadrée par des
portes de preuve et pilotée par un fournisseur LLM (Anthropic ou endpoints
compatibles OpenAI). C'est le complément actif du skill en lecture seule
`shrink-z80` : le skill repère et classe les gains ; cet outil les applique
routine par routine et ne conserve que ceux validés par chaque contrôle.

## Fonctionnement d'une passe

1. Crée un worktree git jetable sur une nouvelle branche
   `shrink/auto-<timestamp>`. Le dépôt principal reste intact.
2. Compile chaque cible configurée et mesure sa taille liée
   (`size_symbol - origin` depuis la carte, ou taille de fichier pour overlays/banques).
3. Classe les routines modifiables par taille depuis la carte de la première
   cible (`code_compiler` et `code_user`, plus les `.map` d'overlays si configurés).
4. Pour `--iterations` routines au maximum (`5` par défaut ; vérifie
   `--max-usd`, `2` par défaut, avant chaque requête de génération) :
   - Le modèle proposeur configuré (`proposer_model`, Anthropic ou compatible
     OpenAI) reçoit la source, le désassemblage (`z88dk-dis` si `binary` est
     fourni), les règles du projet et les notes `shrink-z80` / `optimize-z80`,
     puis propose un patch exact ou décline.
   - Applique l'édition et recompile **toutes** les cibles.
   - Vérifie les portes dans l'ordre : toutes les cibles compilent ; la taille
     totale baisse sans croissance d'aucune cible ; les `tests` passent ; les
     vecteurs déterministes optionnels `[[verify.ticks]]` concordent sous
     `z88dk-ticks` ; une revue indépendante (`reviewer_model`) répond
     `EQUIVALENT`.
   - Succès : un commit par routine consignant les deltas d'octets et `HW
     PENDING`. Échec : réinitialisation du worktree et retour du diagnostic au
     proposeur jusqu'à `max_rounds` essais.
5. Supprime le worktree à la fin. La branche conserve les commits retenus (ou est
   supprimée si vide), sans `push` ni `merge` automatique.

La revue par modèle est un filtre heuristique, non une preuve formelle. Un
commit isolé par routine permet d'isoler ou d'annuler facilement toute
régression matérielle.

Les éditions résolvent leur destination réelle avant d'écrire. Les liens qui
sortent du worktree, les alias vers des fichiers non modifiables et les fichiers
à plusieurs liens physiques sont refusés sans appliquer le lot.

Le budget utilise les prix configurés. Avant chaque proposition, revue,
réparation ou relance, il réserve l'estimation d'entrée plus 10 % et 1024 tokens
de marge au tarif d'entrée applicable le plus élevé, ainsi que le coût maximal
de sortie. Les requêtes Anthropic utilisent le décompte de tokens du
fournisseur ; les requêtes compatibles OpenAI utilisent la taille UTF-8 de la
requête sérialisée comme borne supérieure. Si le budget restant ne couvre pas la
réservation, l'exécution s'arrête et abandonne le candidat en cours. Les
requêtes de génération ne sont jamais relancées automatiquement ; une réponse
incertaine de l'API arrête l'exécution. Décomptes et prix sont des estimations :
ce n'est pas un plafond de facturation imposé par le fournisseur. Tenez les prix
à jour et utilisez les contrôles de dépense du fournisseur si une limite stricte
est requise. Voir [token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting).

## Configuration

### Anthropic (`agent.provider = "anthropic"` par défaut)

- Exécutez `python3 tools/shrink-agent/install.py` (Python 3.11+ requis pour
  l'environnement virtuel ; option `--python CHEMIN` si besoin). Il crée
  `~/.z80-skills/venv`, demande `ANTHROPIC_API_KEY` (et `ANTHROPIC_WORKSPACE_ID`
  optionnel), écrit `~/.z80-skills/.env` hors de tout dépôt et vérifie la clé.

  ```text
  ANTHROPIC_API_KEY=sk-ant-...
  ANTHROPIC_WORKSPACE_ID=wrkspc_...   # optionnel
  ```

### Fournisseurs compatibles OpenAI (`"openai"` / `"openai-compatible"`)

Configurez `[agent]` dans votre TOML projet pour cibler OpenAI, les endpoints
OpenAI de Gemini, DeepSeek, Grok ou des serveurs locaux Ollama / LM Studio en
bibliothèque standard Python uniquement (`agent.base_url`, `agent.api_key_env`) :

```toml
[agent]
provider = "openai-compatible"
base_url = "https://api.openai.com/v1"
api_key_env = "OPENAI_API_KEY"
proposer_model = "gpt-5"
reviewer_model = "gpt-5"
```

Placez la clé nommée (par ex. `OPENAI_API_KEY=...`) dans `~/.z80-skills/.env`.
Un endpoint sur `localhost` fonctionne sans clé API.

- Vérifiez que `z88dk` (`zcc`, `z88dk-z80asm`, `z88dk-dis`) et vos outils de
  build sont dans `PATH` (ainsi que `sjasmplus` et `z88dk-ticks` si vous activez
  `[[verify.ticks]]`).

## Utilisation

Depuis n'importe quel hôte compatible dans un projet z88dk, appelez `shrink-z80
agent` (il exécute d'abord `winner_census.py`, présente les gains structurels et
demande confirmation). Lancement manuel :

```powershell
$py = "$HOME/.z80-skills/venv/Scripts/python.exe"   # macOS/Linux: ~/.z80-skills/venv/bin/python
cd C:\dev\z80-skills\tools\shrink-agent

# Tailles de base et liste des candidates ; aucun appel API, aucune branche conservée.
& $py shrink_agent.py --config examples/bitstream.toml --dry-run

# Exécution standard : 5 routines, arrêt sous 2 $.
& $py shrink_agent.py --config examples/bitstream.toml

# Passe étendue.
& $py shrink_agent.py --config examples/bitstream.toml --iterations 20 --max-usd 5

# Routines ciblées uniquement.
& $py shrink_agent.py --config examples/bitstream.toml --routine format_size --routine u32_to_dec
```

Les journaux sont écrits sous `~/.z80-skills/shrink-runs/<projet>-<horodatage>/` :

- `shrink.log` : une ligne par routine (issue, octets, coût, cumul).
- `events.jsonl` : propositions, revues et journaux complets des portes.

Issues possibles : `ACCEPT`, `DECLINE`, `BADEDIT`, `NOBUILD`, `NOGAIN`,
`TESTFAIL`, `TICKS-DIFF`, `REVIEW-DIFFERENT`, `REVIEW-UNSURE`, `SKIP`, `ERROR`.

Inspectez les commits puis validez sur matériel réel avant de fusionner :

```powershell
git -C C:\dev\BitStream log --stat main..shrink/auto-<timestamp>
```

### Supervision depuis votre agent de code

Faites exécuter `shrink-agent` en arrière-plan et lisez périodiquement
`shrink.log` plutôt que les journaux complets. L'outil s'arrête déjà au budget,
à `max_consecutive_failures` ou faute de candidates ; stoppez en cas de
`NOBUILD` répétés liés à l'environnement.

## Paramètres de configuration

Voir [`examples/template.toml`](examples/template.toml) et
[`examples/bitstream.toml`](examples/bitstream.toml). Champs clés :

| Champ | Rôle |
|---|---|
| `project.root` | Copie principale en lecture seule (répertoire du TOML par défaut). |
| `project.editable` | Motifs glob modifiables ; excluez les pilotes critiques en temps réel. |
| `project.python` | Interpréteur substitué à `{python}` si le build requiert des paquets tiers. |
| `project.rules`, `project.toolchain` | Règles et chaîne d'outils transmises au proposeur et au relecteur. |
| `project.path_map` | Réécriture de préfixes des chemins de carte pour fichiers générés. |
| `project.tests` | Commandes supplémentaires après un gain de taille, avant revue (`{python}` résolu). |
| `[[targets]]` | Cibles mesurées (`build`, `map`, `size_symbol`, `origin`, `binary` optionnel). `build` vide réutilise la passe précédente ; `files = "build/*.OVL"` surveille chaque fichier, `maps` optionnel propose leurs routines. |
| `agent.provider` | `"anthropic"` (défaut), `"openai"` ou `"openai-compatible"`. |
| `agent.base_url` | URL de base pour endpoints compatibles OpenAI (ex. `http://localhost:11434/v1`). |
| `agent.api_key_env` | Variable lue dans `--env` (`ANTHROPIC_API_KEY` ou `OPENAI_API_KEY` ; optionnel en local). |
| `agent.*_model` | Identifiants de modèles ; tarifs surchageables sous `[prices]`. |
| `[[verify.ticks]]` | Vérification déterministe optionnelle de routines feuilles ASM sous `sjasmplus` + `z88dk-ticks` (`routine`, `vectors`, `check_regs`, `flag_mask`, `max_cycles`, `harness_org`). |
| `agent.max_rounds` | Essais proposition + correction par routine. |
| `agent.max_attempts_per_routine` | Visites maximales par routine sur une passe. |

## Limites

- Les limites d'une routine proviennent de la carte d'édition de liens (données
  en ligne et étiquettes locales incluses jusqu'au symbole suivant) ; vérifiez
  `--dry-run` hors sccz80.
- Les routines dépassant 400 lignes sont ignorées.
- `[[verify.ticks]]` vise les routines feuilles ASM autonomes ; la revue LLM ne
  prouve pas l'équivalence sur matériel réel.
- Les cibles sont compilées séquentiellement ; la durée suit celle du build.

## Tests

```powershell
& $py -m pytest -q tools/shrink-agent
```

La suite utilise des projets simulés, un agent factice et des contrôles
d'assembleur/émulateur ignorés automatiquement si les outils manquent.
