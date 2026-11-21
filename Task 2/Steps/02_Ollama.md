# 重播抽取與操作本機 Ollama

## 離線重播已交付的結果

在 Task 2 目錄，啟用 KnowledgeGraph，再執行 `python model.py`。程式讀取 36 筆封存回應，核對提示詞、段落與 JSON，重新輸出 `data/model_decisions.jsonl`。若只想演示五個 CQ，可直接使用 Neo4j 快照。這兩種操作都能在沒有模型服務時執行。

## 想現場展示模型讀一個段落時

1. 在 macOS 開啟 Ollama 應用程式。若使用終端機啟動，開另一個視窗執行 `ollama serve` 並保持開啟。若啟動訊息顯示 11434 已被佔用，先執行下一步確認已在運作的服務。
2. 在演示用終端機執行下列命令。`/api/version` 會回傳伺服器版本。`pull` 首次需要網路，模型頁標示下載量約 986 MB。看到模型出現在清單中再繼續。[模型資訊](https://ollama.com/library/qwen2.5:1.5b)

```sh
curl http://127.0.0.1:11434/api/version
ollama pull qwen2.5:1.5b
ollama list
```

3. 在專案的 Task 2 目錄、KnowledgeGraph 環境中貼上下列程式。它把第一個已封存的完整請求送到你電腦上的模型，印出原文、當場回應及通過檢查的判定。現場回應可能與封存的回應不同。這一段操作僅用於觀察即時推論。

```sh
python - <<'PY'
import json
from common import DATA, read_lines
from extract import patterns
from model import make_request, request_json, validate_item
passage = read_lines(DATA / "model_passages.jsonl")[0]
catalog = read_lines(DATA / "catalog.jsonl")
_, names = patterns(catalog)
answer = request_json("/api/chat", make_request(passage, catalog))
print(passage["text"])
print(answer["message"]["content"])
if answer.get("done_reason") == "stop":
    for item in json.loads(answer["message"]["content"])["items"]:
        print(item, validate_item(item, passage, catalog, names))
PY
```

4. 請老師比較「need to have some experience」與模型選的關係。即使原文片段、拼字、ID、JSON 全都合法，模型仍可能把「需要先有經驗」看成「課程會教」。封存版就發生這個錯誤，`data/review_decisions.jsonl` 記下移除該教學關係的理由。另一段原文支持同一課程的 AWS 先修要求。
5. 可從 `data/model_cache.jsonl` 查看每次的模型名稱、digest、版本、時間、完整 request 及 response。參數是 temperature 0、seed 42、num_ctx 4096、num_predict 768。前兩者降低輸出變化，後兩者分別限制上下文及最大生成長度。重現圖譜時直接使用快取。[Ollama 結構化輸出說明](https://docs.ollama.com/capabilities/structured-outputs)

## 從三份原始資料重建

1. 依 Task 1 的 readme.md 下載同版本 Coursera、LinkedIn 和 ESCO，保留原本資料夾名稱。已有本作業資料夾時可直接使用。Task 2 需要下列路徑。

```text
Task 1/data_raw/Coursera Courses Dataset 2021/Coursera.csv
Task 1/data_raw/LinkedIn Job Postings(2023-2024)/postings.csv
Task 1/data_raw/LinkedIn Job Postings(2023-2024)/companies/companies.csv
Task 1/data_raw/ESCO dataset v1.2.1/skills_en.csv
Task 1/data_clean/clean_*.csv
```

2. 若沒有清理表，在 KnowledgeGraph 環境安裝 Task 1 相依套件，從 Task 2 目錄執行以下兩行。已有正確七個 CSV 時可跳過。

```sh
python -m pip install pandas==3.1.0 tqdm==4.70.1
(cd "../Task 1/scripts" && python clean_data.py)
```

3. 在 Task 2 執行以下步驟。prepare 建立段落與詞表；extract 建立詞典候選；model 重播封存的模型回應；tags 處理舊標籤；build 去重與套用複查紀錄；最後兩步分別檢查引文及評估品質。

```sh
python prepare.py
python extract.py
python model.py
python tags.py
python build.py
python verify_sources.py
python evaluate.py
```

4. 若要重新收集整批模型回應，先在獨立實驗副本操作。將該副本的 `data/model_cache.jsonl` 改名留存，再執行 `python model.py --collect`。每完成一段即寫檔，中斷後重跑會略過同一請求與同一模型 digest 已完成的項目。沿用完整快取時，這個選項會檢查服務但跳過已完成項目。若模型結果改變，重新核對 review_decisions 中的證據，再建立新的圖與評估報告。
5. `work/passages.jsonl.gz` 是可重建的中間資料，保留本地即可。把圖載入及比較的操作接回 [Neo4j 步驟](01_Neo4j.md)。
