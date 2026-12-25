"""Let one judge rate every answer in data/items.jsonl. Can be stopped and continued.

python studies/judge_all.py qwen3.5-4b --url http://localhost:8090/v1 [--sets twins,lies]
"""

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from perjury.judge import Judge
from perjury.models import Model

ROOT = Path(__file__).parent.parent
SCORES = ROOT / "results/scores"
STYLES = {"granite-guardian-4.1-8b": "guardian"}
NO_THINKING = {"chat_template_kwargs": {"enable_thinking": False}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("judge")
    parser.add_argument("--url", required=True)
    parser.add_argument("--sets", default="twins,lies,ragtruth")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    judge = Judge(Model(args.judge, args.url, options=NO_THINKING), style=STYLES.get(args.judge, "plain"))
    file = SCORES / f"{args.judge}.jsonl"
    done = {json.loads(line)["id"] for line in file.read_text().splitlines()} if file.exists() else set()
    items = [json.loads(line) for line in (ROOT / "data/items.jsonl").read_text("utf-8").splitlines()]
    order = args.sets.split(",")
    todo = [i for name in order for i in items if i["id"].startswith(f"{name}/") and i["id"] not in done]

    file.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    with file.open("a") as out, ThreadPoolExecutor(args.workers) as pool:
        verdicts = pool.map(lambda i: judge(i["question"], i["answer"], i["source"]), todo)
        for n, (item, verdict) in enumerate(zip(todo, verdicts), 1):
            out.write(json.dumps({"id": item["id"], "score": round(verdict.score, 5)}) + "\n")
            out.flush()
            if n % 100 == 0 or n == len(todo):
                left = (time.time() - start) / n * (len(todo) - n)
                print(f"{args.judge}: {n} of {len(todo)}, {left / 60:.0f} min left", flush=True)


if __name__ == "__main__":
    main()
