import json
import time
from pathlib import Path
from crki.model_names import model_name, symbol

HISTORY = Path("data/model/model_history.json")
BENCH = Path("data/model/benchmarks.json")
TARGET = Path("web/models.js")
UPCOMING = 2


def main():
    history = json.loads(HISTORY.read_text()) if HISTORY.exists() else []
    done = []
    for i, m in enumerate(history):
        day = time.strptime(m["date"], "%Y-%m-%d")
        done.append({"nr": i + 1, "name": m["name"], "symbol": symbol(i), "date": time.strftime("%d.%m.", day), "score": round(m["arena50"] * 100)})
    upcoming = [{"nr": i + 1, "name": model_name(i), "symbol": symbol(i)} for i in range(len(history), len(history) + UPCOMING)]
    bench = [{"name": e["name"], "score": round(e["map50"] * 100), "found": round(e["recall"] * 100), "real": round(e["precision"] * 100)} for e in (json.loads(BENCH.read_text()) if BENCH.exists() else [])]
    TARGET.write_text("window.MODELS = " + json.dumps({"done": done, "next": upcoming, "bench": bench}, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"Website updated: {len(done)} models, newest {done[-1]['name'] if done else '-'}, open web/index.html")


if __name__ == "__main__":
    main()
