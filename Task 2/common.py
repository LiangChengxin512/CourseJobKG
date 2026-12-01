import csv
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"
EVAL = ROOT / "evaluation"
CLEAN = ROOT.parent / "Task 1" / "data_clean"
RAW = ROOT.parent / "Task 1" / "data_raw"


# 逐行读取 CSV，交给调用方的是按列名取值的字典。
def csv_rows(path):
    # 用能处理 UTF-8 文件开头标记的编码打开文件，换行交给 CSV 解析器处理。
    with path.open(encoding="utf-8-sig", newline="") as handle:
        # 把每一行依次交出去，列名来自 CSV 的表头。
        yield from csv.DictReader(handle)


# 把普通或压缩的 JSONL 文件读成列表。
def read_lines(path):
    # 文件名以 .gz 结尾就用 gzip 打开，其他文件用普通方式打开。
    opener = gzip.open if path.suffix == ".gz" else open
    # 按 UTF-8 文本读取，读完后自动关闭文件。
    with opener(path, "rt", encoding="utf-8") as handle:
        # 跳过空白行，把每一行有效文本解析成 Python 数据。
        return [json.loads(line) for line in handle if line.strip()]


# 把一组记录写成每行一个 JSON 的文件。
def write_lines(path, rows):
    # 先寫暫存檔；全部成功才取代舊結果。
    # 在目标文件旁边准备一个带 .tmp 后缀的临时文件。
    temp = path.with_name(path.name + ".tmp")
    # 根据最终文件名决定要不要压缩，因为临时文件名本身以 .tmp 结尾。
    opener = gzip.open if path.suffix == ".gz" else open
    # 按 UTF-8 文本模式写临时文件，统一使用换行符。
    with opener(temp, "wt", encoding="utf-8", newline="\n") as handle:
        # 一条一条处理传进来的记录。
        for row in rows:
            # 把记录转成 JSON，保留可直接阅读的中文，末尾加一个换行。
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    # 全部写完后，再用临时文件替换目标文件。
    temp.replace(path)


# 把一份完整的数据写成方便阅读的 JSON 文件。
def write_json(path, value):
    # 先准备同目录的临时文件路径。
    temp = path.with_name(path.name + ".tmp")
    # 把 JSON 按两个空格缩进，保留中文，再写入临时文件。
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # 写完后用临时文件替换目标文件。
    temp.replace(path)
