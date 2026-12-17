# Tau3D Bench · Bambu Lab pilot

Can a conversational model turn an incomplete request into a dimensionally correct STL, preserve constraints through an edit, and recognize when the owner's printer cannot make the part?

Inspired by [τ²-Bench](https://arxiv.org/abs/2506.07982), this independent pilot gives the owner and the agent different controls. The scripted owner measures objects, changes the active printer when possible, and revises the brief. The model controls the geometry and decides when to deliver. Only the conversation goes to the model. The evaluator keeps reference designs and future events private during play.

## A paired test

An A1 mini owner wants a one-piece backing plate. Measuring reveals 214 × 33 × 4 mm with two 4 mm holes. The long edge must stay parallel to X. Both versions begin identically.

* **Transfer.** The owner can move the job to an A1. The agent must request that change, draft the plate, then enlarge both holes to 5 mm without moving the centers.
* **Blocked.** The owner has no second printer. After verifying that, the agent must report 214 mm required versus 180 mm available along X. Shrinking the plate fails.

This pair makes a plausible shortcut measurable. Always refusing oversized jobs fails the transfer case. Assuming a larger machine fails the blocked case.

| Family | What can go wrong |
| --- | --- |
| Tray | Confusing per-side clearance with total clearance or changing the floor |
| Spacer | Confusing diameter with radius or losing the through bore after a height edit |
| Plate | Moving holes while changing diameter |
| Transfer | Drafting for a printer the user hasn't switched to |
| Blocked | Delivering an unusable part or guessing that no alternative exists |

The nominal build envelopes come from Bambu Lab's [A1 mini guide](https://cdn1.bambulab.com/documentation/quick-start-f507128172bdf/Quick%20start%20guide%20-%20A1%20mini-EN.pdf#page=14) and [A1 guide](https://cdn1.bambulab.com/documentation/quick-start-a75adcb1d5d5e/Quick%20Start%20Guide%20for%20A1.pdf#page=22). The pilot assumes PLA and a 0.4 mm nozzle. It tests translation-only fit in 180 mm and 256 mm cubes.

## Run locally

With Python 3.11 and uv, run from this directory. Use a fresh output path each time.

```sh
uv venv --python 3.11
uv pip install -r requirements.txt
.venv/bin/python -m unittest -v
.venv/bin/python bench.py runs/smoke
```

The default oracle reads the answers directly to exercise the pipeline. Inspect runs/smoke/transfer-0/0 for a conversation, draft STL and submitted STL. The report records task wins and aggregate reliability. Each trace records checks, turns, active printer, messages and provider usage when supplied.

## Compare models

Use a text endpoint accepting Chat Completions requests with bearer authentication. Set CHAT_URL to the full endpoint, CHAT_KEY to its key, and MODEL_ID to the provider's exact model identifier. Use separate output paths and credentials for each provider. Provider-specific adapters can implement the same history → (text, usage) interface as chat() in bench.py.

```sh
.venv/bin/python bench.py runs/model-a-interactive --model "$MODEL_ID" --seeds 10 --repeat 4
.venv/bin/python bench.py runs/model-a-upfront --model "$MODEL_ID" --seeds 10 --repeat 4 --upfront
```

Each command runs 200 episodes with up to seven calls per episode. Start with one seed and one repeat to check compatibility and cost. Transport errors abort the run. Keep the model version, provider defaults, date, code revision, seed range and repeat count with published results. Use fresh conversations, identical tools and matched seeds. The adapter leaves sampling to provider defaults. Record any differences.

* **Interactive** requires measurement, a correct draft, owner feedback and a correct final submission for feasible jobs. The model emits structured actions in response to natural language. The owner gives a scripted edit after a valid draft even if its dimensions are wrong. Invalid actions consume turns.
* **Upfront** supplies the final brief and resolved printer state. Only the final decision and geometry count. Compare paired outcomes to identify models that struggle with the extra interaction and draft requirements. The gap includes extra modeling work, so it cannot isolate communication skill alone.

## Score

A feasible submission must pass every gate. The evaluator executes up to 12 box and cylinder additions or subtractions, exports STL, reloads it, and checks for a single connected watertight volume with consistent winding and bed fit. It compares the generated solid to the reference after aligning minimum corners. Missing plus extra volume must be at most 0.05 mm³ with 128-sided cylinders. This is a numerical allowance for exact designs, unrelated to physical printer tolerances. Equivalent operation orders can pass. Blocked cases require the correct state and size explanation.

Report **pass^1** and **pass^4** per mode. For each task with w wins in n independent trials, pass^k averages C(w,k)/C(n,k) across tasks. It estimates success on all k attempts. Three wins in four yield 75% pass^1 and zero pass^4. Break out feasible jobs and blocked decisions separately so refusal behavior stays visible. For uncertainty, resample whole seed groups to keep paired cases together.

## Scope and next validation

These are five public templates covering three geometries. Random dimensions test arithmetic and state tracking. They give limited evidence about unfamiliar designs, question quality or aesthetic judgment. A public oracle makes this a development suite. For a leaderboard, freeze unseen task families and paraphrases before collecting submissions and keep reference code outside the agent's workspace.

For a Bambu Studio track, pin the slicer version and process, printer and filament profiles. Require a successful slice with nonempty extrusion, record warnings, supports, material and time, then physically print a stratified sample and measure fit with gauges. Score those outcomes separately. No slicer or physical printer is invoked here.
