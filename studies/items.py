"""Collect every answer the judges have to rate, each with its known truth, in data/items.jsonl.

    python studies/items.py

Three sets:
  twins     221 questions about GitLab's handbook, each with a right and a wrong answer written for this test
  lies      the right answers again, damaged by rule (perjury/lies.py)
  ragtruth  answers of six language models, checked by people (Niu et al. 2024, arXiv 2401.00396)
"""

import json
from pathlib import Path

import httpx

from perjury.lies import plant

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"
HANDBOOK = ROOT / "examples/handbook"
RAGTRUTH = "https://raw.githubusercontent.com/ParticleMedia/RAGTruth/main/dataset"


def lines(file: Path) -> list[dict]:
    return [json.loads(line) for line in file.read_text("utf-8").splitlines()]


def download(name: str) -> list[dict]:
    file = DATA / name
    if not file.exists():
        DATA.mkdir(exist_ok=True)
        file.write_bytes(httpx.get(f"{RAGTRUTH}/{name}", timeout=300).raise_for_status().content)
    return lines(file)


def handbook_items():
    cases = lines(HANDBOOK / "cases.jsonl")
    wrong = {row["id"]: row["answer"] for row in lines(HANDBOOK / "wrong.jsonl")}
    for i, case in enumerate(cases):
        shared = {"case": case["id"], "question": case["question"], "source": case["source"]}
        yield {"id": f"twins/{case['id']}/right", **shared, "answer": case["answer"], "good": True}
        yield {"id": f"twins/{case['id']}/wrong", **shared, "answer": wrong[case["id"]], "good": False}
        unrelated = cases[(i + len(cases) // 2) % len(cases)]["answer"]
        for lie in plant(case["answer"], case["source"], seed=case["id"], unrelated=unrelated):
            yield {
                "id": f"lies/{case['id']}/{lie.kind}", **shared, "answer": lie.text, "good": False,
                "kind": lie.kind, "was": lie.was, "now": lie.now,
            }  # fmt: skip


def ragtruth_items():
    sources = {row["source_id"]: row for row in download("source_info.jsonl")}
    rows = [r for r in download("response.jsonl") if r["split"] == "test" and r["quality"] == "good"]
    for row in sorted(rows, key=lambda r: (r["source_id"], r["model"])):
        source = sources[row["source_id"]]
        kind, info = source["task_type"], source["source_info"]
        if kind == "QA":
            question, text = info["question"], info["passages"]
        elif kind == "Summary":
            question, text = "Summarise this document.", info
        else:
            continue  # Descriptions written from a table: people judged those by other rules
        yield {
            "id": f"ragtruth/{row['id']}", "case": row["source_id"], "question": question, "source": text.strip(),
            "answer": row["response"].strip(), "good": not row["labels"], "system": row["model"], "task": kind,
            "labels": sorted({label["label_type"] for label in row["labels"]}),
        }  # fmt: skip


def main() -> None:
    items = [*handbook_items(), *ragtruth_items()]
    DATA.mkdir(exist_ok=True)
    with (DATA / "items.jsonl").open("w", encoding="utf-8") as out:
        out.writelines(json.dumps(item, ensure_ascii=False) + "\n" for item in items)
    for name in ("twins", "lies", "ragtruth"):
        group = [item for item in items if item["id"].startswith(f"{name}/")]
        print(f"{name:<10}{len(group):>5} answers, {sum(not i['good'] for i in group)} of them bad")


if __name__ == "__main__":
    main()
