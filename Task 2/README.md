# Course and Job Knowledge Graph · Task 2

## Reproduce the expansion

Load **graph/baseline/task2.dump** into a fresh instance instead of the expanded dump. It contains the Task 1 graph reconstructed from its original importer and seven clean CSVs. Both archives are named for the destination database. From this directory run:

```sh
python snapshot.py before
python import_graph.py
python snapshot.py after
```

This path only needs the shipped fact export, catalog, driver and database. Each snapshot stores actual query parameters, complete result rows, graph counts and Neo4j version. The expanded snapshot checks every imported fact against the export. The graph contains the six Task 1 labels and unique IDs plus the new job and course skill relationships. [Graph and evaluation report](REPORT.md)

## Regenerate predictions from source

Obtain the three datasets using the links in the [Task 1 README](../Task%201/readme.md). Keep the original filenames in their documented folders under `Task 1/data_raw/`. To recreate the seven Task 1 tables, run `python clean_data.py` from `Task 1/scripts/` with pandas and tqdm installed. The project used Python 3.12.16, neo4j 6.4.1, pandas 3.1.0 and tqdm 4.70.1. All project Python commands use the KnowledgeGraph environment.

```sh
python prepare.py
python extract.py
python model.py
python tags.py
python build.py
python verify_sources.py
python evaluate.py
```

The scripts above run from `Task 2/`. They regenerate source passages, catalog, rule candidates, validated model decisions, tag candidates, a deduplicated graph export, source checks and preliminary scores. The saved local-model requests and responses support offline replay. Ollama is needed only to collect new responses. [Local inference and cache instructions](Steps/02_Ollama.md)



Explore how recorded job requirements connect to courses and prior preparation. Five command-line queries use the same Neo4j graph. The default example follows Data Engineer posting **3886457142** from its requirements to a student's course choices.

## Run the demo

1. In a **stopped, new** Neo4j Desktop 5.26.19 instance, choose **Load database** and import `graph/expanded/task2.dump`. Select database `task2`. The original Task 1 instance can stay on disk. [Desktop instructions](Steps/01_Neo4j.md)
2. Activate the project environment and open a terminal in this directory.

```sh
conda activate KnowledgeGraph
cd "/Users/Liang/PycharmProjects/CourseJobKG/Task 2"
python -m pip install -r requirements.txt
export NEO4J_URI=bolt://127.0.0.1:7687
export NEO4J_DATABASE=task2
python cli.py
```

Use the Bolt port on your instance card. The program prompts for the password if `NEO4J_PASSWORD` is unset. The menu runs the selected CQ with demonstration parameters. Direct commands accept other inputs.

```sh
python cli.py 1 --job 3886457142 --limit 5 --cypher
python cli.py 2 --job 3886457142 --known Python SQL
python cli.py 3 --role role_data_eng
python cli.py 4 --courses c_sql_data_science c_scala_spark_big_data --limit 1
python cli.py 5 --limit 1
python cli.py trace --doc c_sql_data_science --skill Python
```

`--limit` controls terminal display. Use `--limit 0` for every result. CQ3 always ranks the top five. Skill inputs accept a catalog name, alias or ID. Role IDs and course IDs come from Task 1. [Rehearsal and output fields](Steps/04_Defense.md)

## Submission materials

| Material | Location |
|---|---|
| Task 1 and Task 2 graph dumps with checksums | `graph/` |
| Skill definitions, identity mapping, provenance and frozen model calls | `data/vocabulary.csv`, `data/catalog.jsonl`, `data/model_cache.jsonl` |
| Raw extraction, accepted and rejected candidates | `data/rules.jsonl.gz`, `data/model_decisions.jsonl`, `data/tag_candidates.jsonl.gz` |
| Passage-specific corrections and final graph input | `data/review_decisions.jsonl`, `data/facts.jsonl.gz` |
| Sampling and scoring protocol, test passages, reference draft, blind worksheet and frozen predictions | `evaluation/` |
| Five queries and their complete before/after results | `queries/`, `results/before.json`, `results/after.json` |
| Quote audit, extraction totals, preliminary metrics and item-level errors | `results/` |
| Human review and submission procedure | [Review steps](Steps/03_Review.md) |
| Development record and code walkthrough | [Code review guide](logs/05_程式碼導讀.md) |

The course requires a person to check the reference annotations and agreement with the instructor on sample size. The provided draft and its scores are preliminary. After checking all 24 passages, run `python evaluate.py --reviewed evaluation/reference_reviewed.jsonl`. Submit the reviewed annotations and resulting reviewed metrics alongside the uncorrected predictions.
