# 親自核對參考答案並完成提交

## 先與老師確認樣本

本版使用 24 個段落，每個段落來自不同文件。課程先修、課程教學、職缺必要、職缺偏好、職缺技能欄各四段，其他課程與職缺各兩段。稀少的 skills_desc 只在 15 則職缺有內容，因此刻意抽四段。先把 evaluation/protocol.md 的選法給老師確認。若老師要求追加樣本，保留本次凍結版本並對新樣本重新做雙方法推論及人工核對。

## 獨立標註

1. 先閱讀 protocol.md 與 data/catalog.jsonl 的 50 個技能。將 `evaluation/blind_review.jsonl` 複製為 `evaluation/reference_reviewed.jsonl`。先讀原文、來源欄及技能表，在完成自己的判斷後才比對 draft、預測與差異。這能避免模型帶著人找答案。
2. 每行代表一個段落。從 pid 可知道課程或職缺、原欄位和從零開始的字元位置。在 `items` 填入所有範圍內的技能提及。保留原來拼法，重複且大小寫不同的相同提及只算一次。下面是格式示意，使用一個自造句「Students will learn SQL.」。
   
   ```json
   {"mention":"SQL","skill_id":"sk_sql","relation":"TEACHES_SKILL"}
   ```

3. 同一技能若有兩種明確關係就填兩筆；同一段若有全名與縮寫，兩個提及各填一筆、共用標準 ID。文字只提到技能，沒有明示需要或教學，保留技能並將 relation 設為空字串。確定是技術提及但身分不足時，skill_id 及 relation 均留空。普通動詞不用列入。沒有範圍內技能的段落保留 `"items":[]` 並完成簽核。
4. 每行填 `reviewer`、`review_date`（YYYY-MM-DD）與 `"checked":true`。不要把原文改寫。核對 draft 與自己不同的地方，在 note 用英語記下判斷依據。例如職缺技能欄單列工具、沒有「偏好」標記，規約將其視為必要；產品名稱裡的縮寫不能自動當成該技術能力。
5. 執行以下命令。空白簽名、漏段、重複段落、無法在原文定位的提及及不合法關係會讓程式停止。結果寫入新的 reviewed 檔案，保留初步的 preliminary 指標與兩份原始預測。人工簽核的是參考答案，抽取器的原始輸出另存供對照。

```sh
python evaluate.py --reviewed evaluation/reference_reviewed.jsonl
```

6. 程式會直接產生英文表格 `results/reviewed_evaluation.md`，連同 `reviewed_metrics.json`、`reviewed_errors.json` 和簽核後的參考檔交件。baseline 與 changed 是正式比較；after_source_review 是針對記錄的錯誤撤回關係後的補充統計。REPORT.md 保留初步版本供對照。若數字改變，挑一個差異練習解釋。

## 抽查圖上的事實

`verify_sources.py` 已在原始 CSV 逐字比對 4,911 筆。另有 `results/fact_audit_blank.csv` 的 60 條固定抽樣，符合計畫書提到的 50–100 條規模。另存為 `results/fact_audit_reviewed.csv`，逐行檢查來源主體、技能意思、關係方向和是否真的構成要求或教學。在 human_verdict 填 PASS、FAIL 或 UNCERTAIN，review_note 用英語寫理由。引文存在是自動檢查的，詞義、否定及選修條件需要閱讀原文。把抽查數量和錯例補進英文報告。

## 發布本次作業

在專案根目錄執行 `git status --short`，確認這次要提交的是 Task 2、人工覆核成果與答辯資料。服務密碼只放在當次終端機，不放進檔案。以下命令在你完成核對、決定發布時執行。推送後於瀏覽器開啟 GitHub，確認兩份 dump、五份 cypher、結果 JSON 和 reviewed 參考答案可見，再將公開連結交給老師。

```sh
git add -- "Task 2"
git diff --cached --stat
git commit -m "Complete Task 2 text extraction and graph evaluation"
git push
```

若 GitHub 的課程繳交通道另有指定，以老師提供的交件方式為準。
