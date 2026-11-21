# Skills in course descriptions and job requirements

The expanded graph answers all five competency questions on the Task 1 population. A student who completes *Databases and SQL for Data Science* and *Big Data Analysis with Scala and Spark* covers four of the five extracted required skills on Data Engineer posting 3886457142. The uncovered skill is Hadoop. The posting also names technologies outside the project's 50-skill vocabulary. An 80% graph match measures this vocabulary's coverage and does not establish a hiring outcome.

## Sources and graph construction

The input contains 3,424 Coursera descriptions, 2,000 LinkedIn descriptions and 15 nonempty LinkedIn skills fields. The splitter produced 29,595 course passages, 65,661 job-description passages and 73 job-skills passages. Every accepted edge carries its verbatim source field or passage, offset, source ID, mention and method. The source node carries the dataset and original URL. Re-reading the raw CSV fields verified all 4,911 exported quotes. The source-slice check verifies text identity, while semantic correctness is measured separately.

Twenty-five catalog concepts use ESCO v1.2.1 URIs and 25 use local identifiers for selected technologies. For ESCO, the Task 1 node is reused when its URI agrees. The legacy slug `sk_c` belongs to C#. C++ receives a separate ID from its official URI. AWS and Amazon Web Services share one local identifier. In the course *Single Table SQL Queries*, “go to great lengths” leaves the Go candidate unresolved. The original composite Coursera tags are retained. A separate pass accepts exact, complete atomic tags and marks those links as derived. [Coursera source](https://www.kaggle.com/datasets/khusheekapoor/coursera-courses-dataset-2021) · [LinkedIn source](https://www.kaggle.com/datasets/arshkon/linkedin-job-postings) · [ESCO source](https://esco.ec.europa.eu/en/use-esco/download)

The baseline links known mentions to the catalog and uses cues for teaching, prerequisites, required job skills and preferences. The single experimental change adds constrained local-model proposals to those rules. All 24 evaluation passages and 12 additional passages went to Ollama. The validator checks the returned object, verbatim mention, allowed relation and proposed identity. Model context can resolve an ambiguous name or a near spelling. Semantic interpretation is limited to skills anchored in the text. Simple surface grammar, contextual cues and character similarity keep the implementation inspectable. The five role groups from Task 1 are reused. Optional skill hierarchies and vector embeddings are outside this implementation.

Production selected one supporting passage per distinct directed edge. Of 4,911 edges, 3,921 use rule evidence from prose, 3 use model evidence from prose, and 987 use atomic tag evidence. Multiple methods can support the same fact. Ten documented passage-level assertions were excluded during source review. These exclusions leave both raw evaluation predictions intact. Of 36 model responses, six reached the token limit and were rejected in full. The accepted model additions include an Excel requirement in a job's list of software. A model proposal interpreting prior AWS experience as a course outcome was excluded. [Decisions and reasons](data/review_decisions.jsonl)

| Graph measure | Before | After |
|---|---:|---:|
| Nodes | 23,956 | 23,982 |
| Skills | 17,362 | 17,388 |
| Relationships | 10,800 | 15,711 |
| Course teaches skill | 3,424 | 5,407 |
| Course requires skill | 0 | 346 |
| Job requires skill | 0 | 2,476 |
| Job prefers skill | 0 | 106 |

The 26 new Skill nodes consist of C++ and the 25 local concepts. Of the 2,000 postings, 682 gained at least one required skill. The Task 1 title filter includes unrelated jobs and some descriptions contain no explicit catalogued requirement. A missing edge represents missing evidence.

## Answers on identical inputs

| Question | Before | After | Interpretation of a row |
|---|---:|---:|---|
| CQ1 | 0 | 225 | Required skill and one teaching course, with its recorded prerequisites. The rows span 207 distinct courses. |
| CQ2 | 0 | 3 | After subtracting Python and SQL, Spark has 18 teaching courses, Hadoop has 9 and Scala has 1. Each row includes a deterministic example. |
| CQ3 | 0 | 5 | Among the 32 Data Engineer postings, Python is required by 21, SQL by 19, AWS by 17, Azure by 16 and Spark by 14. Their distinct teaching-course counts are 121, 76, 23, 12 and 18. |
| CQ4 | 0 | 70 | One posting whose recorded skill coverage reaches 80%. The target posting sits exactly at 4/5. Jobs without recorded requirements are excluded. |
| CQ5 | 0 | 630 | Beginner course and bridge skill shared with an advanced course prerequisite. The 630 rows span 400 beginner courses. Python links the first displayed beginner course to 18 advanced courses. |

The full questions require edges that were absent in Task 1. Its earlier partial queries about role membership and course supply still have results. CQ1 follows a job through a skill to a course and then to its prerequisites. CQ3 combines structured role membership with a text-derived requirement, and CQ5 combines structured difficulty with skill links. The CLI displays evidence and exact Cypher for inspection. [Before](results/before.json) · [After](results/after.json)

## Preliminary evaluation on held-out passages

The fixed sample contains 24 distinct source documents across seven strata. Four passages each cover course prerequisite cues, course teaching cues, job requirement cues, job preference cues and the sparse job-skills field. Two additional course and two job passages provide other text. Selection uses a seeded digest ordering. Rare relations and the skills field are deliberately overrepresented. The model sees each test passage solely as an inference input. No test passage is used as a prompt example or to tune rules. Reference annotations were drafted with Codex and await independent human checking. [Protocol](evaluation/protocol.md)

| Method | Measure | TP | FP | FN | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| Rules | Mention extraction | 30 | 5 | 2 | .8571 | .9375 | .8955 |
| Rules + model | Mention extraction | 31 | 38 | 1 | .4493 | .9688 | .6139 |
| Rules | Directed relation extraction | 10 | 11 | 19 | .4762 | .3448 | .4000 |
| Rules + model | Directed relation extraction | 15 | 12 | 14 | .5556 | .5172 | .5357 |

A separate post-review calculation removes the passage-specific relation errors recorded during construction. One rejection falls inside the held-out passages. Relation counts then become 15 TP, 11 FP and 14 FN (precision .5769, recall .5172, F1 .5455). Mention and linking counts stay the same. This view uses the preliminary reference and is separate from the two-method experiment.

For entity linking on proposed mentions that align with a resolved reference mention, rules matched 29/30 correctly with one unresolved. Rules plus the model matched 30/31 correctly with one unresolved. Neither method assigned a wrong ID on those aligned mentions. Across *all* proposals, including unmatched ones, there were 2 and 35 unresolved respectively. Uncertain proposals count in mention scoring. Rejected invalid spans and malformed responses do not count as detected mentions. A relationship must identify the correct source, direction, predicate and canonical target. [Metrics](results/preliminary_metrics.json) · [Item-level errors](results/preliminary_errors.json)

The model proposed additional words from a long job skills list, including Kafka-related strings outside the catalog. Those proposals lowered mention precision even though the identity check prevented new graph edges. The correct Excel requirement adds a relation that the rule missed in a software list. In a long qualification passage the nearest cue can override an earlier “Preferred Qualifications” heading and change a preference into a requirement. That error can inflate job demand and depress a job's match percentage. The sample is small and intentionally enriched. These scores measure the held-out passages before source-specific corrections and do not estimate accuracy over all 2,000 postings. Final human-checked scores should be produced from the independent review sheet. [Review procedure](Steps/03_Review.md)

## Tools and reproducibility

The local run on November 18, 2026 used KnowledgeGraph Python 3.12.16, Neo4j 5.26.19, Python driver 6.4.1 and Ollama 0.40.10 with qwen2.5:1.5b. The model digest begins `65ec06548149`. Settings were temperature 0, seed 42, 4,096 context tokens and 768 output tokens. Every model request, raw response, digest and timestamp is archived. Codex (GPT-6) assisted with implementation, reference drafting, review and documentation. Neo4j computed the answers from archived evidence. Both graph snapshots can be restored without inference. [Exact model calls](data/model_cache.jsonl) · [Software and rebuild instructions](README.md)
