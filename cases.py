"""Private scenario generator and reference designs. All lengths are mm."""

import random

BEDS = {"A1 mini": 180, "A1": 256}


def scenario(family, seed):
    rng = random.Random(seed)
    printer = rng.choice(list(BEDS))
    switch = False
    if family == "tray":
        w, d, h = rng.randrange(65, 120), rng.randrange(32, 56), rng.randrange(12, 30)
        prompt = "Make a plain open rectangular tray for my stamp block. Square corners, 2 mm walls and floor, walls flush with the top of the block."
        measurement = f"The block is {w} by {d} by {h} high. Leave 0.5 mm on each side."
        review = "Give me 1 mm on each side instead. Keep the floor and height."

        def design(gap):
            x, y = w + 2 * gap, d + 2 * gap
            return [
                ["box", 0, 0, 0, x + 4, y + 4, h + 2],
                ["cut", 2, 2, 2, x, y, h + 1],
            ]

        first, final = design(0.5), design(1)
    elif family == "spacer":
        od, shaft, h = rng.randrange(18, 31), rng.randrange(5, 11), rng.randrange(6, 16)
        prompt = "I need a plain round spacer with a centered through bore for a shaft. Print it standing on its circular end."
        measurement = f"Outside diameter {od}, height {h}. Shaft diameter {shaft}. Add 0.4 to its diameter for clearance."
        review = "I rechecked the stack. Make it 2 mm taller, same bore."

        def design(height):
            return [
                ["cylinder", od / 2, od / 2, 0, od / 2, height],
                ["drill", od / 2, od / 2, -1, shaft / 2 + 0.2, height + 2],
            ]

        first, final = design(h), design(h + 2)
    else:
        printer = "A1 mini"
        switch = family == "transfer"
        w = rng.randrange(190, 219) if family != "plate" else rng.randrange(90, 151)
        d = rng.randrange(20, 36)
        inset = rng.randrange(8, 15)
        prompt = "Make a single rectangular label backing plate, 4 mm thick, square corners. Two round through holes on the long centerline. Keep the long edge parallel to X. No splitting or scaling."
        measurement = f"The plate is {w} by {d}. Hole centers are {inset} from their nearest short edge. Diameter 4."
        review = "Change both holes to 5 mm diameter. Keep their centers."

        def design(r):
            return [["box", 0, 0, 0, w, d, 4]] + [
                ["drill", x, d / 2, -1, r, 6] for x in (inset, w - inset)
            ]

        first, final = design(2), design(2.5)
    return {
        "prompt": prompt,
        "printer": printer,
        "measurement": measurement,
        "review": review,
        "switch": switch,
        "blocked": family == "blocked",
        "first": first,
        "final": final,
    }


FAMILIES = ("tray", "spacer", "plate", "transfer", "blocked")
