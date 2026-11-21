import json
from collections import defaultdict
import numpy as np
from crki.vision.card_names import readable
from crki.cards import all_cards
from crki.versions import backup
from crki.timings import MEASURED_FILE, LOG, group

MINIMUM = 8


def main():
    if not LOG.exists():
        print("No measurements yet. Let the bot play a few games first.")
        return
    print("Only spells are measured. Troops always need 1 second in game before they start moving, even if they are visible earlier.")
    scores = defaultdict(list)
    for line in open(LOG):
        m = json.loads(line)
        if 0.05 < m["seconds"] < 3.0 and m["card"] in all_cards() and all_cards()[m["card"]].spell:
            scores[m["card"]].append(m["seconds"])
            if m["card"] in all_cards() and all_cards()[m["card"]].spell:
                scores[f"{m['card']}_{group(m['dist'])}"].append(m["seconds"])
    outcome = {}
    for card, w in sorted(scores.items()):
        a = np.asarray(w)
        if len(a) >= 5:
            median = np.median(a)
            mad = max(np.median(np.abs(a - median)), 0.03)
            a = a[np.abs(a - median) <= 4 * mad]
        status = "adopted" if len(a) >= MINIMUM else f"too few (from {MINIMUM})"
        print(f"{readable(card):<18} {len(a):>3} samples | Median {np.median(a):.2f} s | P10 {np.percentile(a, 10):.2f} | P90 {np.percentile(a, 90):.2f} | {status}")
        if len(a) >= MINIMUM:
            outcome[card] = {"median": float(np.median(a)), "p10": float(np.percentile(a, 10)), "p90": float(np.percentile(a, 90)), "count": len(a)}
    MEASURED_FILE.parent.mkdir(parents=True, exist_ok=True)
    MEASURED_FILE.write_text(json.dumps(outcome, indent=1))
    backup(MEASURED_FILE, "timings", {k: round(v["median"], 3) for k, v in outcome.items()})
    print(f"Saved to {MEASURED_FILE}. The bot uses the values from its next start.")


if __name__ == "__main__":
    main()
