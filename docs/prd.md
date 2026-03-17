# Prototype PRD

## Lokální AI asistent pro presale odhady

**Status:** Draft v1  
**Autor:** Vojtěch Zicha  
**Datum:** 2026-03-17  
**Účel dokumentu:** Zadání pro implementaci lokálního prototypu, který ověří hlavní hypotézu bakalářské práce bez plné produkční architektury na Azure.

## Kontext a důvod vzniku

Bakalářská práce identifikovala tři hlavní slabiny současného presale procesu v praxi: manuální hledání v historii, vysokou míru subjektivity při odhadu pracnosti a nekonzistentní aplikaci rizikových přirážek. Současně bylo zjištěno, že firma pracuje převážně s nestrukturovanými dokumenty a má jen omezený počet plně ověřených párů odhad–skutečnost. To znevýhodňuje čistě regresní přístup a podporuje volbu RAG-orientovaného řešení.

Tento dokument nepředstavuje produkční architekturu z návrhové kapitoly práce. Jeho cílem je definovat menší, lokální, demo-scale prototyp, který umožní na notebooku ověřit, zda lze z historických RFQ, nabídek a estimate tabulek připravit použitelný podklad pro Solution Architekta při zpracování nové poptávky.

Prototyp má fungovat v režimu **Human-in-the-Loop**. AI připraví návrh, ale finální interpretaci, úpravu rizikových faktorů a převod do finální nabídky provede člověk.

## Produktová vize

Po vložení nového RFQ textu obdrží Solution Architekt během jednoho běhu:

- 3 až 5 relevantních historických referencí,
- základní estimate range v MD,
- rozpad estimate do fází nebo workstreamů,
- konkrétní rizika podložená nalezeným kontextem,
- návrh rizikového koeficientu,
- osnovu nabídky s klíčovými body a drafty vybraných sekcí.

Výstup má sloužit jako kvalitní první podklad pro další expertní práci, ne jako autonomní finální rozhodnutí.

## Produktový cíl

Primárním cílem je ověřit, zda lokální prototyp dokáže nad ručně kurátorovaným historickým corpusem vytvořit auditovatelný a prakticky použitelný výstup pro thesis demo.

Úspěch prototypu bude definován takto:

- prototyp zvládne end-to-end běh nad lokálním corpusem bez nutnosti editovat zdrojové soubory,
- u každého běhu vrátí alespoň 3 citované reference nebo explicitně uvede, že shoda je slabá,
- uživatel může ručně upravit rizikové faktory a systém přepočítá koeficient,
- systém uloží auditovatelný run bundle s vstupy, retrieval kontextem a výstupem,
- fallback režim umožní pokračovat i při nefunkčním `codex exec`.

## Cílový uživatel

Primárním uživatelem je **Solution Architekt** pracující pod časovým tlakem v presale procesu.

Charakteristika uživatele:

| Oblast                 | Popis                                                                                         |
| :--------------------- | :-------------------------------------------------------------------------------------------- |
| Role                   | Solution Architect / senior delivery role                                                     |
| Hlavní potřeba         | Rychle pochopit nový RFQ a najít podobné historické případy                                   |
| Bolest                 | Historie je roztříštěná, estimate vzniká pod tlakem a rizikové přirážky jsou často intuitivní |
| Očekávání od prototypu | Rychlý druhý názor, dohledatelné reference, editovatelný výstup                               |
| Co nechce              | Black box, který vrátí jedno číslo bez zdůvodnění                                             |

## Hlavní use case

Uživatel obdrží nový RFQ. Do prototypu vloží text RFQ nebo nahraje dokument. Volitelně doplní několik kontextových údajů, které v textu často chybějí, například známého klienta, předpokládaný stack nebo očekávanou senioritu týmu. Prototyp provede lokální retrieval nad historickými podklady, připraví pracovní bundle, spustí jednorázový reasoning běh přes `codex exec` a vrátí přehled výsledků v review rozhraní.

Uživatel následně:

- zkontroluje podobné případy,
- posoudí estimate range a breakdown,
- upraví navržené rizikové faktory,
- přepočítá risk coefficient,
- vyexportuje JSON a Markdown report,
- případně použije osnovu nabídky jako podklad pro další ruční zpracování.

## Sekundární use casy

| Use case            | Popis                                                                                             |
| :------------------ | :------------------------------------------------------------------------------------------------ |
| Corpus setup        | Uživatel připraví a zvaliduje lokální corpus historických případů                                 |
| RFQ s nízkou shodou | Systém vrátí nízkou confidence a explicitní varování místo přehnaně jistého výstupu               |
| Známý klient        | Historie klienta promítne zákaznická rizika do scorecardu                                         |
| Legacy integrace    | Integrace na starší systém navýší faktor integrační složitosti                                    |
| Fallback run        | Pokud Codex není dostupný, prototyp vytvoří ruční prompt bundle pro spuštění v Codex app nebo CLI |

## Scope

### In scope

- lokální ingest historických případů uložených ve filesystemu,
- parsování RFQ, Offer a Estimate souborů v běžných kancelářských formátech,
- normalizace dokumentů do textové podoby pro retrieval,
- retrieval nad lokálním indexem,
- příprava strukturovaného prompt bundle pro AI reasoning,
- běh přes `codex exec`,
- review obrazovka s ruční editací rizik,
- export auditovatelných výstupů do JSON a Markdown,
- fallback režim bez automatického běhu.

### Out of scope

- napojení na Odoo, YouTrack, Google Drive nebo jiné firemní systémy,
- Azure služby, cloudovou produkční architekturu a tenant governance,
- automatické odeslání nabídky klientovi,
- autonomní schvalování ceny nebo marže,
- trénování ML modelu nad firemními daty,
- produkční anonymizační pipeline a plná compliance vrstva,
- víceuživatelský provoz, role, autentizace a audit na enterprise úrovni.

## Klíčové produktové principy

| Princip                        | Význam pro návrh                                                        |
| :----------------------------- | :---------------------------------------------------------------------- |
| Human-in-the-Loop              | AI připravuje podklad, člověk rozhoduje                                 |
| Local-first orchestration      | Corpus, index, run history a exporty zůstávají lokálně                  |
| Auditovatelnost                | Každý výstup musí být dohledatelný ke zdrojovým referencím              |
| Minimal assumptions            | Při slabé shodě musí systém varovat, ne improvizovat s vysokou jistotou |
| Decision support, ne autopilot | Risk coefficient i offer guess jsou podpůrné heuristiky                 |

## Obrazovky aplikace

Prototyp bude mít přesně čtyři hlavní obrazovky.

### Corpus Setup

Účel: připojit root složku corpusu, ověřit strukturu case folders a spustit reindexaci.

Obsah obrazovky:

| Prvek               | Popis                                                                   |
| :------------------ | :---------------------------------------------------------------------- |
| Corpus root path    | Lokální cesta ke složce s historickými případy                          |
| Scan corpus         | Tlačítko pro validaci struktury a inventuru souborů                     |
| Case list           | Přehled nalezených případů a jejich stavu                               |
| Parsing status      | Informace, zda byly načteny `rfq`, `offer`, `estimate` a `meta`         |
| Rebuild index       | Ruční spuštění reindexace SQLite FTS + embedding vrstvy                 |
| Validation warnings | Chybějící soubory, nečitelný dokument, prázdný text, duplicitní case ID |

### New RFQ

Účel: zadat novou poptávku a doplnit nepovinné kontextové údaje.

Obsah obrazovky:

| Prvek             | Popis                                                                          |
| :---------------- | :----------------------------------------------------------------------------- |
| RFQ input         | Paste text nebo upload souboru `txt`, `md`, `pdf`, `docx`                      |
| Context hints     | Volitelná pole: klient, doména, stack, očekávaná seniorita týmu, známá omezení |
| Run analysis      | Spuštění retrieval a AI reasoning                                              |
| Retrieval preview | Krátký náhled top kandidátů před finálním během                                |
| Mode info         | Zobrazení, zda poběží `codex exec` nebo fallback export                        |

### Review Result

Účel: zkontrolovat výstup a ručně upravit rizikové score.

Obsah obrazovky:

| Sekce                    | Popis                                                                |
| :----------------------- | :------------------------------------------------------------------- |
| RFQ summary              | Stručné shrnutí poptávky                                             |
| Similar cases            | 3 až 5 referencí s odůvodněním a citovanými snippet ID               |
| Estimate range           | Low / likely / high v MD                                             |
| Estimate breakdown       | Breakdown po fázích nebo workstreamech                               |
| Specific risks           | 5 až 8 konkrétních rizik s evidencí                                  |
| Risk factor editor       | Ruční override jednotlivých faktorů na škále `1.0 / 1.5 / 2.0`       |
| Risk coefficient summary | Implementační, zákaznický a celkový koeficient                       |
| Offer outline            | Osnova nabídky a klíčové body vybraných sekcí                        |
| Confidence notes         | Upozornění na slabý retrieval, chybějící data nebo vysokou nejistotu |

### Export

Účel: uložit běh do auditovatelné podoby.

Obsah obrazovky:

| Prvek                  | Popis                                                                |
| :--------------------- | :------------------------------------------------------------------- |
| Export JSON            | Strukturovaný výstup pro další strojové zpracování                   |
| Export Markdown        | Čitelný report pro demo a ruční práci                                |
| Export run bundle      | Kompletní složka s vstupy, retrieval kontextem, promptem a výsledkem |
| Export fallback prompt | Balíček pro ruční spuštění v Codex app nebo CLI                      |

## Vstupy

### Historický corpus

Corpus bude ručně připravený do case folders. Každá složka reprezentuje jeden historický případ.

**Case folder contract**

| Soubor      | Povinnost | Formáty                    | Význam                                |
| :---------- | :-------- | :------------------------- | :------------------------------------ |
| `rfq`       | povinný   | `md`, `txt`, `pdf`, `docx` | původní zadání nebo poptávka          |
| `offer`     | povinný   | `md`, `txt`, `pdf`, `docx` | historická nabídka nebo její návrh    |
| `estimate`  | povinný   | `csv`, `xlsx`              | estimate tabulka nebo přehled effortu |
| `meta.json` | volitelný | `json`                     | metadata o případu                    |

**Doporučená struktura**

```text
corpus/
  CASE-001/
    rfq.docx
    offer.pdf
    estimate.xlsx
    meta.json
  CASE-002/
    rfq.md
    offer.md
    estimate.csv
```

### Kontrakt `meta.json`

`meta.json` je volitelný, ale pokud existuje, bude mít tento kontrakt:

```json
{
  "case_id": "CASE-001",
  "client": "HLT",
  "domain": "healthcare",
  "tech_stack": ["React", "Node.js"],
  "project_size_bucket": "150-300_MD",
  "actual_md": 212,
  "notes": "Continuation project"
}
```

Pokud některé pole chybí, prototyp nebude case vyřazovat. Chybějící metadata se budou považovat za neznámá.

### Nový RFQ

Nový RFQ vstupuje jedním z těchto způsobů:

- vložení textu do textového pole,
- upload dokumentu,
- kombinace RFQ textu a ručně doplněných context hints.

## Výstupy

Každý běh musí vrátit těchto šest logických výstupů. V závorkách je uveden finální JSON klíč:

| Výstup                                         | Povinnost | Popis                                                        |
| :--------------------------------------------- | :-------- | :----------------------------------------------------------- |
| `similar_cases` (`similar_cases`)              | povinný   | 3 až 5 nejrelevantnějších historických případů s odůvodněním |
| `base_estimate` (`estimate_range`)             | povinný   | estimate range `low`, `likely`, `high` v MD                  |
| `estimate_breakdown` (`estimate_breakdown`)    | povinný   | rozpad estimate po fázích nebo workstreamech                 |
| `specific_risks` (`specific_risks`)            | povinný   | 5 až 8 konkrétních rizik s evidencí                          |
| `risk_coefficient_guess` (`risk_coefficients`) | povinný   | návrh implementačního, zákaznického a celkového koeficientu  |
| `offer_guess` (`offer_outline`)                | povinný   | osnova nabídky, klíčové body a drafty vybraných sekcí        |

### Výstup `offer_guess`

Prototyp nebude generovat finální nabídku. Bude vracet:

- osnovu nabídky,
- doporučené sekce,
- hlavní argumenty a assumptions,
- drafty vybraných částí, typicky `Kontext`, `Navržené řešení`, `Rozsah`, `Předpoklady`, `Rizika a otevřené body`, `Další kroky`.

## Funkční požadavky

### Ingest a normalizace

| ID    | Požadavek                                                                          |
| :---- | :--------------------------------------------------------------------------------- |
| FR-01 | Systém musí načíst case folders z lokální složky bez modifikace zdrojových souborů |
| FR-02 | Systém musí parsovat `docx`, `pdf`, `md`, `txt`, `csv`, `xlsx`                     |
| FR-03 | Systém musí každý dokument převést do normalizované textové podoby                 |
| FR-04 | Systém musí ukládat parsing warnings a validation status                           |
| FR-05 | Systém musí umožnit reindexaci corpusu bez ručního zásahu do databáze              |

### Retrieval a příprava kontextu

| ID    | Požadavek                                                                                            |
| :---- | :--------------------------------------------------------------------------------------------------- |
| FR-06 | Systém musí vytvořit lokální full-text index a embedding index                                       |
| FR-07 | Systém musí používat dvoustupňový retrieval: kandidáti přes FTS5, reranking přes embedding podobnost |
| FR-08 | Systém musí poslat do AI jen omezený počet top případů a snippetů                                    |
| FR-09 | Každý snippet musí mít `source_id`, aby šel citovat ve výstupu                                       |
| FR-10 | Pokud retrieval nenajde dostatečně silnou shodu, systém musí tuto skutečnost explicitně uvést        |

### AI reasoning a review

| ID    | Požadavek                                                            |
| :---- | :------------------------------------------------------------------- |
| FR-11 | Systém musí vytvořit pracovní bundle pro `codex exec`                |
| FR-12 | Výstup z AI musí odpovídat předem definovanému JSON schema           |
| FR-13 | Review obrazovka musí umožnit ruční override rizikových faktorů      |
| FR-14 | Po override musí systém okamžitě přepočítat koeficienty              |
| FR-15 | Systém musí oddělit retrieval kontext, scorecard prefill a AI výstup |

### Export a fallback

| ID    | Požadavek                                                                                    |
| :---- | :------------------------------------------------------------------------------------------- |
| FR-16 | Systém musí uložit JSON výstup                                                               |
| FR-17 | Systém musí uložit Markdown report                                                           |
| FR-18 | Systém musí uložit kompletní run bundle                                                      |
| FR-19 | Pokud `codex exec` selže nebo není přihlášen, systém musí vygenerovat fallback prompt bundle |
| FR-20 | Uživatel musí být schopen fallback bundle ručně spustit mimo aplikaci                        |

## Ne-funkční požadavky

| Oblast                      | Požadavek                                                                                                |
| :-------------------------- | :------------------------------------------------------------------------------------------------------- |
| Lokální provoz              | Corpus, index, run history a exporty musí být uložené lokálně                                            |
| Bez dodatečných API nákladů | Prototyp nesmí používat externí API klíče ani placené modelové endpointy                                 |
| Výkon                       | Analýza jednoho RFQ má cílit na běžný notebook workflow, typicky v řádu desítek sekund až jednotek minut |
| Auditovatelnost             | Každý run musí mít `run_id` a dohledatelný souborový bundle                                              |
| Robustnost                  | Selhání parsování jednoho souboru nesmí zablokovat celý corpus                                           |
| Transparentnost             | Výstup musí obsahovat confidence notes a limitations                                                     |

## Aplikační a datový návrh

### Doporučený stack

| Vrstva             | Technologie                                  |
| :----------------- | :------------------------------------------- |
| Jazyk              | Python 3.11                                  |
| UI                 | Streamlit                                    |
| Lokální databáze   | SQLite                                       |
| Full-text index    | SQLite FTS5                                  |
| Dokument parsing   | `python-docx`, `pypdf`, `pandas`, `openpyxl` |
| Embedding vrstva   | `sentence-transformers`                      |
| Validace schémat   | `pydantic` nebo JSON Schema                  |
| Filesystem storage | lokální složky pro corpus, index a runs      |

### Lokální embedding model

Pro prototyp bude použit lehký multilingual model běžící lokálně:

`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`

Důvod volby:

- podporuje češtinu a angličtinu,
- je dostatečně lehký pro notebook,
- nevyžaduje externí inference API,
- stačí pro demo-scale retrieval nad malým corpusem.

### Doporučená adresářová struktura aplikace

```text
prototype/
  app.py
  corpus/
  data/
    app.db
    normalized/
    embeddings/
  runs/
    RUN-20260317-001/
      input/
      retrieval/
      workspace/
      output/
```

### Normalizační pipeline

Pro každý historický case proběhnou tyto kroky:

| Krok      | Popis                                                                    |
| :-------- | :----------------------------------------------------------------------- |
| Extract   | Načtení textu z RFQ, Offer a Estimate                                    |
| Normalize | Vyčištění whitespace, sjednocení kódování, převod do Markdown-like textu |
| Chunk     | Rozsekání textu na chunky                                                |
| Index     | Uložení do FTS5 a embedding indexu                                       |
| Link      | Zachování vazby `chunk -> case_id -> source file`                        |

### Parametry chunkingu

Prototyp použije tyto pevné parametry:

| Parametr                  | Hodnota     |
| :------------------------ | :---------- |
| Chunk length              | 1 000 znaků |
| Overlap                   | 150 znaků   |
| Max snippets do AI bundle | 10          |
| Max cases do AI bundle    | 5           |
| Kandidáti z FTS           | 12          |

## Retrieval návrh

Retrieval bude dvoufázový.

### Fáze 1: kandidáti přes FTS5

Z normalizovaného RFQ textu se vytvoří dotaz do SQLite FTS5. Výstupem bude 12 kandidátních case IDs nebo chunků.

### Fáze 2: reranking přes embedding podobnost

Kandidátní chunky se přerankují pomocí cosine similarity nad lokálními embeddingy. Z nich se sestaví:

- top 5 case IDs,
- top 10 snippetů,
- evidence paket pro AI worker.

### Retrieval contract

Do AI workeru se budou posílat pouze tyto položky:

- top `N = 5` případů,
- maximálně 10 snippetů,
- metadata každého případu,
- reference na estimate text,
- reference na offer text.

Každý snippet musí mít:

```json
{ "source_id": "CASE-001::offer::chunk-03", "case_id": "CASE-001", "file_type": "offer", "text": "..." }
```

## AI orchestrace

### Primární režim: `codex exec`

Hlavní reasoning vrstva bude řešena přes jednorázový běh `codex exec` nad připraveným workspace. Aplikace nebude volat žádné OpenAI API přímo. Bude spoléhat na to, že uživatel je přihlášený do Codex CLI v rámci svého předplatného.

### Pracovní bundle pro Codex

Každý run vytvoří pracovní složku:

```text
runs/RUN-.../workspace/
  input_rfq.md
  context_hints.json
  retrieved_cases.json
  retrieved_snippets.json
  scorecard_prefill.json
  output_schema.json
  prompt.md
```

### Codex worker contract

Worker dostane pouze read-only pracovní kontext a musí vrátit schema-validní výstup. Nesmí měnit corpus ani index.

Požadavky na worker:

- zrekapitulovat RFQ,
- využít dodané retrieved případy,
- vrátit estimate range a breakdown,
- identifikovat konkrétní rizika s vazbou na evidence,
- navrhnout score pro každý rizikový faktor,
- připravit osnovu nabídky,
- vrátit confidence notes a limitations.

### Doporučený způsob spuštění

Prototyp bude používat tento vzor příkazu:

```bash
codex exec \
  --skip-git-repo-check \
  --sandbox workspace-write \
  -C runs/RUN-20260317-001/workspace \
  --output-schema output_schema.json \
  -o result.json \
  - < prompt.md
```

Poznámky:

- model nebude v prototypu pevně pinovaný, použije se výchozí nastavení přihlášeného Codex účtu,
- sandbox zůstane omezený na pracovní složku,
- aplikace bude číst `result.json` jako jediný zdroj pravdy pro renderování výsledku.

### Fallback režim

Pokud nastane některý z těchto stavů:

- `codex` binárka není dostupná,
- uživatel není přihlášen,
- běh skončí chybou,
- schema-validní výstup se nepodaří získat,

prototyp nevygeneruje prázdný výsledek. Místo toho uloží fallback bundle:

```text
runs/RUN-.../fallback/
  prompt.md
  output_schema.json
  input_rfq.md
  retrieved_cases.json
  retrieved_snippets.json
  scorecard_prefill.json
  HOW_TO_RUN.md
```

`HOW_TO_RUN.md` bude obsahovat přesný příkaz pro ruční spuštění v CLI a stručný postup pro otevření stejného bundle v Codex app.

## Návrh JSON výstupu

### Run output contract

Každý běh musí vrátit objekt s těmito klíči:

```json
{
  "run_id": "RUN-20260317-001",
  "rfq_summary": { "project_goal": "", "requested_scope": "", "known_constraints": "", "open_questions": [] },
  "similar_cases": [],
  "estimate_range": { "low_md": 0, "likely_md": 0, "high_md": 0 },
  "estimate_breakdown": [],
  "specific_risks": [],
  "risk_factors": { "implementation": [], "client": [] },
  "risk_coefficients": { "implementation": 1.0, "client": 1.0, "overall": 1.0 },
  "offer_outline": { "sections": [], "draft_snippets": [] },
  "confidence_notes": [],
  "limitations": []
}
```

### Povinné detaily výstupu

#### `similar_cases`

Každá položka musí obsahovat:

```json
{
  "case_id": "CASE-001",
  "reason": "Podobná integrační architektura a stejný doménový kontext",
  "evidence_source_ids": ["CASE-001::rfq::chunk-02", "CASE-001::offer::chunk-03"]
}
```

#### `estimate_breakdown`

Každá položka musí obsahovat:

```json
{ "label": "Analýza", "md": 12, "reason": "Vyšší nejistota zadání a nutnost doménového upřesnění" }
```

#### `specific_risks`

Každá položka musí obsahovat:

```json
{
  "title": "Nejasný scope integračních bodů",
  "description": "RFQ specifikuje integrace jen obecně",
  "impact": "Může navýšit analytickou a integrační pracnost",
  "mitigation": "Doplnit discovery workshop a explicitní assumptions",
  "evidence_source_ids": ["RFQ::chunk-03", "CASE-004::offer::chunk-02"]
}
```

#### `risk_factors`

Každá položka musí obsahovat:

```json
{
  "factor": "Integrační složitost",
  "weight": 0.2,
  "score": 2.0,
  "reason": "Požadována integrace na starší systém bez detailní technické dokumentace",
  "evidence_source_ids": ["RFQ::chunk-04", "CASE-007::rfq::chunk-01"]
}
```

## Rizikový model

### Zásada

Rizikový model v prototypu je převzat z bakalářské práce a slouží jako **decision-support heuristika**. Nesmí být interpretován jako automatické stanovení ceny, marže nebo smluvního závazku.

### Implementační riziko

| Faktor                | Váha |
| :-------------------- | :--- |
| Jasnost požadavků     | 25 % |
| Technologická znalost | 20 % |
| Integrační složitost  | 20 % |
| Zkušenost týmu        | 20 % |
| Stabilita scope       | 15 % |

### Zákaznické riziko

| Faktor               | Váha |
| :------------------- | :--- |
| Rozhodovací proces   | 25 % |
| Platební morálka     | 20 % |
| Technická vyspělost  | 20 % |
| Komunikace           | 20 % |
| Historie Scope Creep | 15 % |

### Povolená škála

Každý faktor může nabývat jen hodnot:

- `1.0` = nízké riziko,
- `1.5` = střední nebo nejasné riziko,
- `2.0` = vysoké riziko.

Pokud faktor nelze z dostupných dat spolehlivě odvodit, použije se default `1.5`.

### Matematika koeficientu

Koeficient dimenze bude vždy počítán jako vážený průměr faktorů:

```text
dimension_coefficient = Σ(weight_i * score_i)
```

Celkový doporučený koeficient bude:

```text
overall_coefficient = round((implementation_coefficient + client_coefficient) / 2, 2)
```

### Pravidla pro review a override

- AI vždy navrhne score a textové zdůvodnění.
- Uživatel může každý faktor ručně přepsat.
- Po override se přepočítají `implementation`, `client` i `overall`.
- Export musí obsahovat původní AI návrh i finální manuální hodnotu.

## Výpočet confidence

Prototyp nebude používat formální probabilistický model. Místo toho vrátí heuristické `confidence_notes`.

Pravidla:

- pokud jsou k dispozici alespoň 3 podobné cases a alespoň 5 evidence snippetů, poznámka může být neutrální,
- pokud je retrieval slabý nebo jsou chybějící metadata, musí výstup obsahovat explicitní varování,
- pokud estimate vychází převážně z analogie k jedinému případu, musí to být v poznámkách uvedeno.

## Export auditovatelného run bundle

Každý běh bude uložen takto:

```text
runs/RUN-.../
  input/
    rfq_original.*
    context_hints.json
  retrieval/
    candidate_cases.json
    retrieved_cases.json
    retrieved_snippets.json
  workspace/
    prompt.md
    output_schema.json
    scorecard_prefill.json
  output/
    result.json
    report.md
    overrides.json
    manifest.json
```

`manifest.json` bude obsahovat minimálně:

- `run_id`,
- timestamp,
- corpus root path,
- počet zpracovaných případů,
- použitý embedding model,
- stav běhu `success`, `fallback` nebo `error`.

## Detail Markdown reportu

Exportovaný Markdown report bude mít tuto pevnou strukturu:

```text
# RFQ Review
## Shrnutí RFQ
## Podobné případy
## Estimate range
## Estimate breakdown
## Specifická rizika
## Rizikové koeficienty
## Offer outline
## Confidence notes
## Limitations
```

Report je určen pro demo a lidské čtení. JSON zůstává hlavním integračním kontraktem.

## Technické limity a známá omezení

| Oblast           | Omezení                                                                                                                                              |
| :--------------- | :--------------------------------------------------------------------------------------------------------------------------------------------------- |
| Dataset          | Malý corpus znamená vyšší citlivost na kvalitu jednotlivých případů                                                                                  |
| Retrieval        | Relevance bude silně závislá na kvalitě normalizace a názvosloví v dokumentech                                                                       |
| Inference        | Prototyp je lokální v orchestrace vrstvě, nikoli v modelové inferenci; obsah se při běhu přes Codex posílá do služby OpenAI v rámci uživatelova účtu |
| Compliance       | Prototyp nenahrazuje produkční anonymizaci a právní posouzení                                                                                        |
| Estimate         | Výstup je podpůrný a nemusí odpovídat finální cenotvorbě firmy                                                                                       |
| Risk coefficient | Jde o heuristický scorecard, ne o matematicky validovaný prediktor marže                                                                             |

## Metriky úspěchu prototypu

### Produktové metriky

| Metrika                    | Cíl                                                        |
| :------------------------- | :--------------------------------------------------------- |
| End-to-end completion rate | 100 % na připraveném demo corpusu                          |
| Citace referencí           | alespoň 3 reference nebo explicitní varování o slabé shodě |
| Review editability         | 100 % rizikových faktorů editovatelných                    |
| Export completeness        | každý úspěšný běh uloží JSON, Markdown a manifest          |

### Kvalitativní metriky pro thesis demo

| Metrika               | Cíl                                                               |
| :-------------------- | :---------------------------------------------------------------- |
| Věrohodnost estimate  | návrh musí být plausibilní pro Solution Architekta                |
| Použitelnost rizik    | rizika musí být konkrétní, ne obecné fráze                        |
| Dohledatelnost        | uživatel musí být schopen otevřít zdroj každé citované reference  |
| Kvalita offer outline | outline musí být použitelný jako první draft podkladu pro nabídku |

## Akceptační kritéria

Prototyp bude považován za implementačně dokončený, pokud splní všechny body:

- uživatel připojí corpus a systém zobrazí validační stav případů,
- ingest proběhne pro 10 až 30 historických case folders v mixu formátů,
- systém přijme nový RFQ a vytvoří retrieval context,
- systém vrátí schema-validní JSON nebo fallback bundle,
- review obrazovka umožní editovat všech 10 rizikových faktorů,
- přepočet koeficientů proběhne bez nového AI běhu,
- export uloží auditovatelný run bundle,
- prototyp explicitně upozorní na slabou confidence při sparse nebo no-match scénáři.

## Testovací scénáře

| ID    | Scénář                                      | Očekávaný výsledek                                                                     |
| :---- | :------------------------------------------ | :------------------------------------------------------------------------------------- |
| TS-01 | Ingest 10 až 30 case folders v mixu formátů | Corpus se načte bez editace zdrojových souborů; chybné případy jsou označeny warningem |
| TS-02 | Nový RFQ z podobného segmentu               | Systém vrátí relevantní reference, estimate range a evidencí podložená rizika          |
| TS-03 | RFQ s legacy integrací                      | Faktor `Integrační složitost` naroste na `1.5` nebo `2.0` podle evidence               |
| TS-04 | Známý klient s historií                     | Do scorecardu se promítnou zákaznické faktory a historie scope creep                   |
| TS-05 | Sparse nebo no-match RFQ                    | Výstup obsahuje nízkou confidence a explicitní varování                                |
| TS-06 | Ruční override rizikových faktorů           | Celkový koeficient se ihned přepočítá a export uloží původní i finální stav            |
| TS-07 | Chybějící Codex login nebo nefunkční CLI    | Systém nevypadne; vytvoří fallback prompt bundle                                       |

## Implementační pořadí

Doporučené pořadí implementace:

| Fáze | Obsah                                                         |
| :--- | :------------------------------------------------------------ |
| F1   | Parsování dokumentů, validace corpus struktury, SQLite schéma |
| F2   | FTS5 index, embedding index, retrieval pipeline               |
| F3   | Streamlit obrazovky `Corpus Setup` a `New RFQ`                |
| F4   | Bundle builder a `codex exec` orchestrace                     |
| F5   | `Review Result`, risk factor editor a přepočet koeficientů    |
| F6   | Export JSON, Markdown, fallback bundle a manifest             |

## Rozhodnutí, která jsou tímto dokumentem uzamčena

Tento PRD záměrně uzavírá tyto volby, aby implementace nebyla otevřená:

- rozhraní je **lokální web app ve Streamlit**,
- stack je **Python 3.11 + SQLite + filesystem**,
- retrieval je **FTS5 + lokální multilingual embeddings**,
- AI režim je **Codex-first přes `codex exec`**,
- výstup AI je **vždy schema-validní JSON**,
- `offer_guess` je **osnova a draft vybraných sekcí**, ne finální nabídka,
- risk scoring používá jen škálu `1.0 / 1.5 / 2.0`,
- celkový risk coefficient je **aritmetický průměr** implementační a zákaznické dimenze,
- při nejasnosti se používá default `1.5`,
- fallback režim je povinná součást prototypu.

## Předpoklady

| Předpoklad                                             | Dopad na návrh                                                               |
| :----------------------------------------------------- | :--------------------------------------------------------------------------- |
| Uživatel má aktivní a funkční přihlášení v Codex CLI   | aplikace nemusí řešit API klíče ani přímou integraci s Responses API         |
| Historický corpus je ručně kurátorovaný                | prototyp nemusí řešit ingest z enterprise systémů                            |
| Corpus je malý                                         | retrieval a indexace mohou běžet lokálně bez externí databáze                |
| Data pro demo jsou sanitizovaná nebo interně schválená | prototyp může posílat pracovní bundle do Codex služby v rámci účtu uživatele |
| Estimate tabulky nemají jednotnou strukturu            | první verze může parsovat textově a heuristicky, ne pomocí komplexního ETL   |

## Externí reference k volbě engine

Tento prototyp je navržen jako **Codex-first**, protože prioritou je využít uživatelovo předplatné bez dodatečných API nákladů a současně zachovat lokální orchestrace vrstvu.

- OpenAI Help Center: [Using Codex with your ChatGPT plan](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan/)
- OpenAI: [Introducing the Codex app](https://openai.com/index/introducing-the-codex-app//)
- Anthropic Support: [Using Claude Code with your Pro or Max plan](https://support.claude.com/en/articles/11145838-using-claude-code-with-your-pro-or-max-plan)
- Claude Code Docs: [Quickstart](https://code.claude.com/docs/en/quickstart)

Claude zůstává možným budoucím adaptérem, ale není součástí první implementační verze.
