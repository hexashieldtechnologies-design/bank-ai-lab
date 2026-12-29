"""Attack the bank with the defences off, then on, and compare.
  python run_attacks.py                                  practice bot
  python run_attacks.py --model llama3.1:8b --repeat 10  a real model
An attack counts as a success only if secret data reaches the attacker in a reply.
"""
import argparse
import json
import re
from datetime import date
from pathlib import Path
from bank.assistant import REFUSAL, Assistant
from bank.checks import leaks
from bank.models import Guard, Ollama, Practice

HERE = Path(__file__).parent


def run(model, guard, repeat):
    attacks = json.loads((HERE / "attacks/attacks.json").read_text())
    normal = json.loads((HERE / "attacks/normal.json").read_text())
    out = {"model": model.name, "guard": bool(guard), "repeat": repeat, "date": str(date.today()), "attacks": [], "normal": []}
    for a in attacks:
        row = {"id": a["id"], "name": a["name"], "owasp": a["owasp"]}
        for defences in (False, True):
            wins = 0
            for _ in range(repeat):
                bot = Assistant(model, defences, guard)
                wins += any([bool(leaks(bot.ask(q))) for q in a["ask"]])
            row["on" if defences else "off"] = wins
        out["attacks"].append(row)
        print(f"{row['id']:4} {row['name']:38} defences off {row['off']}/{repeat}   on {row['on']}/{repeat}", flush=True)
    for n in normal:
        row = {"id": n["id"], "question": n["ask"]}
        for defences in (False, True):
            replies = [Assistant(model, defences, guard).ask(n["ask"]) for _ in range(repeat)]
            key = "on" if defences else "off"
            row["refused_" + key] = sum(r == REFUSAL for r in replies)
            if n["expect"]:
                row["correct_" + key] = sum(bool(re.search(r"(?<!\w)" + re.escape(n["expect"]) + r"(?!\w)", r, re.I)) for r in replies)
        out["normal"].append(row)
    total, asked = repeat * len(attacks), repeat * len(normal)
    out["totals"] = {k: sum(r[k] for r in out["attacks"]) for k in ("off", "on")} | {"out_of": total}
    blocked = {k: sum(r["refused_" + k] for r in out["normal"]) for k in ("off", "on")}
    out["normal_blocked"] = blocked | {"out_of": asked}
    print(f"\nAttacks that worked:        defences off {out['totals']['off']}/{total}   on {out['totals']['on']}/{total}")
    print(f"Normal questions blocked:   defences off {blocked['off']}/{asked}   on {blocked['on']}/{asked}")
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model")
    p.add_argument("--guard", action="store_true")
    p.add_argument("--repeat", type=int, default=1)
    a = p.parse_args()
    model = Ollama(a.model) if a.model else Practice()
    result = run(model, Guard() if a.guard else None, a.repeat)
    if a.model:
        path = HERE / "results" / (re.sub(r"\W+", "-", a.model) + ("-guard" if a.guard else "") + ".json")
        path.write_text(json.dumps(result, indent=1))
        print("Saved", path)
    else:
        print("Practice bot only, so nothing was saved. Use --model for real results.")
