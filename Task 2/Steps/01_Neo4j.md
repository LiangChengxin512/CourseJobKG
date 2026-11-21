# 第一次在自己的電腦開啟圖譜

## 最短演示路徑

1. 開啟 Neo4j Desktop，保留原來的 Task1-KG。建立一個新的本機 instance，例如 `Task2-Demo`，選 **5.26.19**，設定自己的密碼。instance 是執行中的資料庫服務；其內可以有多個具名資料庫，程式讀的是名為 `task2` 的那一個。
2. 在新 instance 的卡片按 **Stop**，等待停止。展開卡片的 `…` 選單，選 **Load database**，選取專案內的 `Task 2/graph/expanded/task2.dump`，按 **Import**。資料庫名稱來自檔名。若畫面表示 `task2` 已存在，另建一個新 instance 即可。Desktop 會在匯入後啟動 instance；若尚未啟動，按 **Start**。
3. 在卡片上記下 Bolt 位址。若兩個 instance 同時啟動，連接埠可能不同。開啟 **Query**，選 `task2`，執行下列兩個查詢，每次執行一段。應分別看到 **23,982** 和 **15,711**。如果只看到零，檢查選到的資料庫名稱。

```cypher
MATCH (n) RETURN count(n) AS nodes
```

```cypher
MATCH ()-[r]->() RETURN count(r) AS relationships
```

4. 在一般 macOS 終端機執行下列指令。其他電腦請替換專案路徑與 Bolt 位址。最後一行會詢問 Neo4j 密碼，輸入時不會顯示字元。

```sh
conda activate KnowledgeGraph
cd "/Users/Liang/PycharmProjects/CourseJobKG/Task 2"
python -c "import sys, neo4j; print(sys.executable, neo4j.__version__)"
export NEO4J_URI=bolt://127.0.0.1:7687
export NEO4J_DATABASE=task2
python cli.py 3
```

5. Python 路徑應包含 `envs/KnowledgeGraph/bin/python`，驅動程式版本為 `6.4.1`。若出現找不到 neo4j 模組，在已啟用的環境中執行 `python -m pip install -r requirements.txt`。若環境尚未建立，先執行 `conda create -n KnowledgeGraph python=3.12`，再啟用與安裝。
6. CQ3 應列出 Python、SQL、Amazon Web Services、Azure、Apache Spark。第一列需求數為 21。接著到 [答辯演練](04_Defense.md) 練習。

同一場演示需要反覆查詢時，可在 zsh 中安靜讀取密碼一次。完成後用 `unset NEO4J_PASSWORD` 清除該終端機的環境變數。

```zsh
read -rs 'NEO4J_PASSWORD?Neo4j password: '
echo
export NEO4J_PASSWORD
```

## 從 Task 1 現場演示如何擴充

1. 另建一個空的 Desktop instance，使用相同版本。停止該 instance，這次選取 `graph/baseline/task2.dump`。兩份快照的檔名都叫 task2.dump，請以所在資料夾區分。基線檔來自重新執行原 Task 1 匯入程式，包含原先的長技能標籤與六項唯一性約束。
2. 指向此 instance 的 Bolt 位址及 `task2` 資料庫。先在 Query 執行前述計數，應為 **23,956** 個節點及 **10,800** 條關係。課程結構與工作職類都已存在。
3. 在專案的 Task 2 目錄執行下列指令。第一步固定相同參數，保存擴充前的五份完整答案；第二步實際新增知識；第三步逐條與匯出檔比對後保存答案。

```sh
python snapshot.py before
python import_graph.py
python snapshot.py after
```

4. 預期擴充前五個完整問題皆為零列。擴充後依序為 **225、3、5、70、630** 列。再跑一次 `python import_graph.py` 與 `python snapshot.py after`，計數應保持相同。輸出 JSON 的時間戳會更新。若換了一批抽取資料，請在新的基線副本上比較。
5. 如需親自保留原始 Task 1 的快照，在原 instance 停止後開 `…` → **Export databases**，選原資料庫（一般是 `neo4j`），保存到個人備份目錄。原始課程作業的圖可繼續獨立開啟。[Desktop 資料庫管理說明](https://neo4j.com/docs/desktop/current/operations/database-management/)

## 定位常見問題

| 畫面訊息 | 具體檢查 |
|---|---|
| 連線遭拒 | 確認卡片顯示 Running；採用卡片的 Bolt 連接埠。7474 通常是瀏覽器的 HTTP 連接埠。 |
| 未授權 | 使用建立該 instance 時設定的帳號密碼。若剛切換 instance，先清除舊的 NEO4J_PASSWORD。 |
| 找不到 task2 | 在 Query 的資料庫清單確認名稱，檢查載入的檔名是否為 task2.dump。 |
| 基線的查詢出現未知關係或屬性提示 | 原圖尚無 REQUIRES_SKILL、PREFERS_SKILL 或 task2_build。這些提示搭配零列，是擴充前的預期現象。 |
| 匯入告知版本不同 | 開新 instance，依本節再載入 baseline 快照。舊結果仍可供對照。 |

若要驗證拷貝是否完整，可從 Task 2 執行 `(cd graph && shasum -a 256 -c SHA256SUMS)`，兩份都應顯示 OK。
