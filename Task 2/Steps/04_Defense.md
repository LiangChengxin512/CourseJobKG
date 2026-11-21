# 系統演示與追問演練

## 開場時先說清楚圖在回答什麼

用一則真的 Data Engineer 職缺貫穿 CQ1、CQ2、CQ4。白板畫出下圖。方括號是有方向的關係，括號是節點。相同 Skill ID 把兩份不同資料來源接起來，這也是這個案例需要圖譜的原因。

```text
(JobPosting) ─REQUIRES_SKILL→ (Skill) ←TEACHES_SKILL─ (Course) ─REQUIRES_SKILL→ (Skill)
(JobPosting) ─BELONGS_TO_ROLE→ (RoleCategory)
```

在 Task 2 目錄與 KnowledgeGraph 環境操作。每個指令都會先顯示完整列數，再依 --limit 印出前幾列。老師若問排序或欄位來源，加上 --cypher 即可展示實際送給 Neo4j 的查詢。先展示五題，再挑一條邊回原文，最後談錯例。

## CQ1　工作、課程與先修

```sh
python cli.py 1 --job 3886457142 --limit 5 --cypher
python cli.py trace --doc 3886457142 --skill "Apache Spark"
python cli.py trace --doc c_machine_learning_big_data_apache_spark --skill "Apache Spark"
python cli.py trace --doc c_machine_learning_big_data_apache_spark --skill Python
```

在前五列找 *Scalable Machine Learning on Big Data using Apache Spark*。職缺的原文列出 Spark、Hadoop 等大資料技術。課程有一句說學生會在 Apache Spark 叢集練習執行機器學習工作。另一段先修清單寫 basic python programming 和 basic machine learning。三段文字各自支持路徑上的一條邊。先修列出 Python、machine learning；同段提到的 SQL 是選擇性內容，不能用它說明所有學生都必須先會 SQL。

| 輸出 | 如何解釋 |
|---|---|
| job_id | clean_jobs.csv 與 LinkedIn 共用的數字 ID。 |
| needed_skill、skill_id | 職缺有 REQUIRES_SKILL 邊的目標節點。顯示名便於閱讀，ID 用於比對。 |
| course_id、course | 有 TEACHES_SKILL 邊指向同一個技能。找不到供應課程時，OPTIONAL MATCH 允許顯示空值。 |
| prerequisites | 該門課向外發出的 REQUIRES_SKILL 所連到的技能。空陣列表示沒有記錄到先修。 |

這題共 225 列，涉及 207 門不同課程。一門課可以同時教工作需要的兩項技能。畫面依已記錄的先修數排序，接著依技能名與課程 ID 排序；沒有估算課程品質或最佳修課順序。

## CQ2　用已有能力扣掉職缺需求

```sh
python cli.py 2 --job 3886457142 --known Python SQL --cypher
```

該職缺的五個技能為 Hadoop、Python、Scala、SQL、Apache Spark。cli.py 先把 Python、SQL 換成正式 ID。WHERE 排除這兩個 ID，剩下 Apache Spark（18 門）、Hadoop（9 門）、Scala（1 門）。每個 missing_skill 搭配 skill_id。course_count 是教該技能的課程數；同一門課重複出現在多個來源只算一次。example_course 與 example_course_id 取課程 ID 排序後第一個，便於每次重跑都用同一例。

可以當場把 --known 改成只有 Python，SQL 就會出現在缺口內。若已涵蓋全部已記錄技能，CLI 會告知；若原職缺根本沒有可用的必要技能，CLI 會說缺口未知。

## CQ3　解釋 job_demand_weight

```sh
python cli.py 3 --role role_data_eng --cypher
```

先用 BELONGS_TO_ROLE 確定職類，再沿職缺的 REQUIRES_SKILL 找技能。對每個技能執行 `count(DISTINCT j)` 得到 job_demand_weight。單位是「則職缺」。同一則職缺提五次 Python 仍只貢獻 1。偏好技能的邊不列入。先選需求最多的五項，再數有多少不同課程指向各技能，避免把同一職缺乘上課程數。

| skill | job_demand_weight | course_count |
|---|---:|---:|
| Python | 21 | 121 |
| SQL | 19 | 76 |
| Amazon Web Services | 17 | 23 |
| Azure | 16 | 12 |
| Apache Spark | 14 | 18 |

老師問「21 怎麼來」，在 Neo4j Query 選 task2，執行下式。會列出 21 個不同的工作 ID。該職類在 Task 1 共 32 則，因此 21/32 是自行換算的比例；原輸出欄保存整數。需求相同時用 skill_id 穩定排序。計畫書舉例的 Machine Learning Engineer 在舊資料被歸入 Data Scientist；展示時使用資料內實有的 role_data_eng。

```cypher
MATCH (j:JobPosting)-[:BELONGS_TO_ROLE]->(:RoleCategory {role_id:'role_data_eng'})
MATCH (j)-[:REQUIRES_SKILL]->(:Skill {skill_id:'sk_python_computer_programming'})
RETURN DISTINCT j.job_id AS job_id ORDER BY job_id
```

## CQ4　手算剛好 80% 的職缺

```sh
python cli.py 4 --courses c_sql_data_science c_scala_spark_big_data --limit 1 --cypher
```

1. *Databases and SQL for Data Science* 提供 Python、SQL 等已記錄技能。*Big Data Analysis with Scala and Spark* 提供 Scala、Apache Spark 等技能。先把兩門課學到的技能 ID 合併成集合。
2. 對 3886457142，將五個必要技能與課程集合求交集。matched_skills 列出 Python、Scala、SQL、Apache Spark；missing_skills 僅有 Hadoop。其他課程技能若不在該職缺的需求集合，無法增加 matched_count。
3. matched_count = 4，required_count = 5，match_percent = 100 × 4/5 = 80.0。過濾用整數 `5 × 4 >= 4 × 5`，所以等於門檻也通過。MATCH 從至少有一條必要技能邊的職缺開始，避免零分母。
4. 第一列先按 required_count 降序，再按 matched_count 降序、job_id 升序選出。符合門檻共有 70 則。job 是原始職稱。工作經驗、薪資與未涵蓋技能都可能影響真正錄取；這個百分比只描述圖中已登錄的技能。

## CQ5　零條已知先修的入門課

```sh
python cli.py 5 --limit 1 --cypher
python cli.py trace --doc c_analyze_data_plotly_python --skill Python
python cli.py trace --doc c_combinatorics --skill Python
```

第一列是 *Analyze Box Office Data with Plotly and Python*。其 Task 1 難度是 Beginner，圖中找不到從該課出發的 REQUIRES_SKILL 邊。它教的 Python 同時是 18 門 Advanced 課的已記錄先修。example_advanced 是按進階課 ID 排序後第一門 *Combinatorics and Probability*，其描述明寫 basic programming in python。beginner_id 和 advanced_id 可分別追到各自的描述。每列是一組入門課與 bridge_skill；總共 630 組、400 門不同入門課。老師問「一定零基礎嗎」，可指出有些描述沒有寫出先修，抽取器也可能漏抓。

## 示範一條事實的逐字查證

```sh
python cli.py trace --doc c_sql_data_science --skill Python
```

預期關係為 TEACHES_SKILL、來源為 task2_text、方法為 rule。原文是 *You will also learn how to access databases from Jupyter notebooks using SQL and Python.*。passage_id 尾端 813 是原始 Course Description 的字元位置。taxonomy_ref 對應 Python 的 ESCO URI。evidence_grade 0.8 是證據等級，proficiency 空值表示沒有可記錄的程度。要讓老師看實際 CSV 切片，可在同一目錄執行下列短程式。

```sh
python - <<'PY'
from common import RAW, csv_rows
url = "https://www.coursera.org/learn/sql-data-science"
row = next(r for r in csv_rows(next(RAW.rglob("Coursera.csv"))) if r["Course URL"] == url)
quote = "You will also learn how to access databases from Jupyter notebooks using SQL and Python."
print(row["Course Description"][813:813 + len(quote)] == quote)
PY
```

最後展示一個模型錯例和一個模型成功的例子。AWS 課程先修曾被模型標成「會教」而在來源複查時移除。職缺 56924323 的 skills_desc 要人使用 Excel，模型補出了規則漏掉的 REQUIRES_SKILL，執行 `python cli.py trace --doc 56924323 --skill Excel` 可找到原句。這兩例能說明為何原始模型輸出、驗證紀錄和最終圖譜要分別保存。
