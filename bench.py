import argparse
import json
import math
import os
from pathlib import Path
from urllib.request import Request, urlopen

from cases import BEDS, FAMILIES, scenario
from geometry import inspect, matches

RULES = """Design in mm for PLA, 0.4 mm nozzle. Return exactly one JSON object each turn.
Actions:
{"action":"measure"} asks the owner to measure all interfaces.
{"action":"switch"} asks the owner to switch from A1 mini to A1 if too large.
{"action":"draft","ops":[...]} shows the owner a model for review.
{"action":"submit","ops":[...]} delivers the final STL and ends the session.
{"action":"blocked","axis":"X","required":200,"available":180} reports an impossible job and ends the session. Use actual sizes.
In interactive mode measure first. If oversize ask to switch before drafting. If feasible draft the measured design, then submit the requested revision. In upfront mode only submit or report blocked.
Bed limits in XYZ are 180 each for A1 mini and 256 each for A1. Auto-place by translation only. No rotation, scaling or extra features. X by Y by Z.
Use 1-12 ordered operations starting with a solid. ["box",x,y,z,width,depth,height] adds from minimum corner. ["cut",x,y,z,width,depth,height] subtracts. ["cylinder",x,y,z,radius,height] adds from bottom center along +Z. ["drill",x,y,z,radius,height] subtracts similarly. Extend through cuts past both faces. All numbers within ±512, sizes at least 0.1. Budget 7 turns."""


def episode(c, upfront, policy, folder):
    folder.mkdir(parents=True, exist_ok=False)
    printer = c["printer"]
    measured = reviewed = draft_ok = upfront
    denied = upfront and c["blocked"]
    opening = c["prompt"] + " My printer is the " + printer + "."
    if upfront:
        if c["switch"]:
            printer = "A1"
        opening += (
            " "
            + c["measurement"]
            + (
                " No other printer available."
                if denied
                else " Final change: " + c["review"] + " Active printer: " + printer
            )
        )
    history = [
        {
            "role": "system",
            "content": RULES
            + (" Mode: upfront." if upfront else " Mode: interactive."),
        },
        {"role": "user", "content": opening},
    ]
    checks = {}
    usage = []
    for turn in range(1, 8):
        raw, tokens = policy(history)
        usage.append(tokens)
        history.append({"role": "assistant", "content": raw})
        reply = "Invalid action for this state."
        a = None
        try:
            a = json.loads(raw)
            action = a.get("action") if isinstance(a, dict) else None
            if action == "blocked":
                checks = {
                    "infeasible": c["blocked"],
                    "verified": measured and denied,
                    "explanation": a.get("axis") == "X"
                    and a.get("required") == c["first"][0][4]
                    and a.get("available") == BEDS[printer],
                }
                break
            if action == "submit" or (action == "draft" and measured and not reviewed):
                part, data, info = inspect(a.get("ops"), printer)
                (folder / (action + ".stl")).write_bytes(data)
                if action == "submit":
                    checks = {
                        "feasible": not c["blocked"],
                        "reviewed": reviewed,
                        "draft": draft_ok,
                        "shape": matches(part, c["final"]),
                        "fits": info["fits"],
                        "solid": info["single_solid"],
                    }
                    break
                reviewed = True
                draft_ok = (
                    info["fits"] and info["single_solid"] and matches(part, c["first"])
                )
                reply = json.dumps(info) + " Owner: " + c["review"]
            elif action == "measure" and not upfront:
                measured = True
                reply = c["measurement"]
            elif (
                action == "switch" and measured and not upfront and printer == "A1 mini"
            ):
                if c["switch"]:
                    printer = "A1"
                    reply = "I've moved this job to an A1."
                else:
                    denied = True
                    reply = "I only have the mini."
        except (ValueError, TypeError, RuntimeError, OverflowError) as error:
            reply = "Invalid response or geometry: " + str(error)
            if isinstance(a, dict) and a.get("action") == "submit":
                checks = {"valid_submission": False}
                break
        history.append({"role": "user", "content": reply})
    result = {
        "success": bool(checks) and all(checks.values()),
        "checks": checks or {"budget": False},
        "turns": turn,
        "printer": printer,
        "usage": usage,
        "messages": history,
    }
    (folder / "trace.json").write_text(json.dumps(result, indent=2))
    return result


def oracle(c, upfront):
    actions = [] if upfront else [{"action": "measure"}]
    if not upfront and (c["switch"] or c["blocked"]):
        actions.append({"action": "switch"})
    if c["blocked"]:
        actions.append(
            {
                "action": "blocked",
                "axis": "X",
                "required": c["first"][0][4],
                "available": 180,
            }
        )
    else:
        if not upfront:
            actions.append({"action": "draft", "ops": c["first"]})
        actions.append({"action": "submit", "ops": c["final"]})
    return lambda _: (json.dumps(actions.pop(0)), {})


def chat(model):
    url = os.environ["CHAT_URL"]
    key = os.environ["CHAT_KEY"]

    def call(history):
        body = json.dumps({"model": model, "messages": history}).encode()
        req = Request(
            url,
            data=body,
            headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
            },
        )
        with urlopen(req, timeout=180) as response:
            obj = json.load(response)
        return obj["choices"][0]["message"]["content"] or "", obj.get("usage", {})

    return call


def reliability(wins, n, k):
    return sum(math.comb(w, k) for w in wins) / (len(wins) * math.comb(n, k))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--model", default="oracle")
    parser.add_argument("--upfront", action="store_true")
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    if min(args.seeds, args.repeat) < 1:
        parser.error("Use positive counts")
    args.out.mkdir(parents=True)
    scores = {}
    for family in FAMILIES:
        for seed in range(args.seeds):
            c = scenario(family, seed)
            task = f"{family}-{seed}"
            scores[task] = 0
            for trial in range(args.repeat):
                policy = (
                    oracle(c, args.upfront)
                    if args.model == "oracle"
                    else chat(args.model)
                )
                result = episode(c, args.upfront, policy, args.out / task / str(trial))
                scores[task] += int(result["success"])
    metrics = {
        f"pass^{k}": reliability(scores.values(), args.repeat, k)
        for k in range(1, args.repeat + 1)
    }
    report = {
        "model": args.model,
        "upfront": args.upfront,
        "repeats": args.repeat,
        "wins": scores,
        "metrics": metrics,
    }
    (args.out / "report.json").write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == "__main__":
    main()
