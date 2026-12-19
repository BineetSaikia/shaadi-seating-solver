import math, random

def cost(assign, tables, groups, conflicts, prev):
    T = {t["id"]: t for t in tables}
    load = {t["id"]: 0 for t in tables}
    c = 0
    for g in groups:
        tid = assign[g["id"]]
        t = T[tid]
        load[tid] += g["size"]
        if g.get("needs_warm") and not t.get("warm"): c += 50
        if g.get("avoid_draught") and t.get("draughty"): c += 50
        if g.get("needs_accessible") and not t.get("accessible"): c += 200
        if g["id"] in prev and prev[g["id"]] != tid: c += 5   # penalty for moving a family
    for t in tables:
        over = load[t["id"]] - t["capacity"]
        if over > 0: c += 1000 * over
    for a, b in conflicts:
        if a in assign and b in assign and assign[a] == assign[b]: c += 500
    return c

def solve(tables, groups, conflicts, prev=None, t0=50, iters=30000, seed=1):
    prev = prev or {}
    rnd = random.Random(seed)
    cap = {t["id"]: t["capacity"] for t in tables}
    size = {g["id"]: g["size"] for g in groups}
    assign = {g: prev[g] for g in size if g in prev}
    load = {t: 0 for t in cap}
    for g, t in assign.items():
        load[t] += size[g]
    for g in sorted((g for g in size if g not in assign), key=lambda g: -size[g]):
        t = max(cap, key=lambda t: cap[t] - load[t])
        assign[g] = t
        load[t] += size[g]

    ids, tids = list(size), list(cap)
    cur = cost(assign, tables, groups, conflicts, prev)
    best, best_c = dict(assign), cur
    for k in range(iters):
        if cur == 0: break
        temp = t0 * (1 - k / iters) + 0.01
        new = dict(assign)
        if rnd.random() < 0.5 or len(ids) < 2:
            new[rnd.choice(ids)] = rnd.choice(tids)          # move one family
        else:
            a, b = rnd.sample(ids, 2)                        # swap two families
            new[a], new[b] = new[b], new[a]
        c = cost(new, tables, groups, conflicts, prev)
        if c < cur or rnd.random() < math.exp((cur - c) / temp):
            assign, cur = new, c
            if c < best_c: best, best_c = dict(new), c
    return best, best_c