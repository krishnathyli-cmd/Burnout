"""Workout library in the 'master' layout: Programs, Pods and Exercises tabs.

The sheet is the single source of truth. Nothing about timing or order is guessed:
every step comes from a column on the Pods tab (see the sheet's "How to read" tab).
"""
import csv
import io
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

TABS = ("Programs", "Pods", "Exercises")
SEQS = {"lap-first", "station-first", "superset", "combo in set", "split sets",
        "amrap", "rep-based block", "tabata (alternate moves)", "single hold"}


# ---------- reading ----------
# Tab ids (the gid=... in the sheet's address) for the plain CSV export, which returns exactly what the sheet shows.
GIDS = {"1Gew8y790dVreoBDYzVxgCjK5w27dX3bjFaC2Yl4Inic": {"Programs": 62832727, "Pods": 1566007427, "Exercises": 2113826314}}


def fetch(sheet_id, tab, timeout=15):
    gid = GIDS.get(sheet_id, {}).get(tab)
    if gid is not None:
        url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"
    else:  # unknown tab id: fall back to the query export
        url = (f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&headers=1"
               f"&sheet={urllib.parse.quote(tab)}")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8-sig")


def _norm(h):
    return re.sub(r"[^a-z0-9]+", " ", (h or "").lower()).strip()


def _table(rows):
    """List of row lists -> list of dicts keyed by normalised header."""
    if not rows:
        return []
    hdr = [_norm(h) for h in rows[0]]
    out = []
    for r in rows[1:]:
        r = [("" if c is None else str(c)).strip() for c in r]
        if any(r):
            out.append({h: (r[i] if i < len(r) else "") for i, h in enumerate(hdr) if h})
    return out


def _get(d, *prefixes, default=""):
    for p in prefixes:
        for k, v in d.items():
            if k.startswith(p):
                return v
    return default


def _int(v, default=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


def load_live(sheet_id):
    raw = {t: fetch(sheet_id, t) for t in TABS}
    lib, warn = parse({t: list(csv.reader(io.StringIO(raw[t]))) for t in TABS})
    if not lib or len(warn) > 10:
        heads = " | ".join(f"{t} starts: {raw[t].strip().splitlines()[0][:90] if raw[t].strip() else '(empty)'}" for t in TABS)
        warn = [f"Tab check -> {heads}"] + warn
        if not lib:
            raise ValueError("no playable programs. " + warn[0] + " | " + "; ".join(warn[1:3]))
    return lib, warn


def load_snapshot(path):
    return parse(json.loads(Path(path).read_text(encoding="utf-8")))


# ---------- parsing ----------
def parse_timing(wr, sets, laps):
    """'45/15, 35/15 | 40/20' + sets + laps -> per lap, per set: (work_parts, rest). work_parts e.g. [40] or [40, 20]."""
    segs = [s.strip() for s in str(wr).split("|") if s.strip()]
    if not segs:
        raise ValueError("no work/rest given")
    sets_l = [_int(x, 1) for x in str(sets).split("|")] if "|" in str(sets) else [_int(sets, 1) or 1] * laps
    sets_l += [sets_l[-1]] * (laps - len(sets_l))
    out = []
    for L in range(laps):
        seg = segs[L] if L < len(segs) else segs[-1]
        items = []
        for part in seg.split(","):
            m = re.fullmatch(r"\s*([\d+ ]+?)\s*/\s*(\d+)\s*(?:[x×]\s*(\d+))?\s*", part)
            if not m:
                raise ValueError(f"can't read timing '{part.strip()}'")
            work = [int(x) for x in m.group(1).replace(" ", "").split("+") if x]
            items += [(work, int(m.group(2)))] * int(m.group(3) or 1)
        n = sets_l[L]
        items += [items[-1]] * (n - len(items))
        out.append(items[:n])
    return out


def parse(tabs):
    """tabs: {'Programs': rows, 'Pods': rows, 'Exercises': rows}. Returns (library, warnings).
    library = {division: {program: program_dict}}"""
    P, Q, E = (_table(tabs.get(t, [])) for t in TABS)
    warn, progs = [], {}
    for r in P:
        name = _get(r, "program")
        if not name or _get(r, "active", default="yes").lower() in ("no", "n", "false", "0"):
            continue
        progs[name] = {
            "name": name, "div": _get(r, "division") or "Other", "type": _get(r, "type"),
            "brk_pods": _int(_get(r, "break between pods")), "choose": _get(r, "choose").lower() in ("yes", "y", "true", "1"),
            "conf": (_get(r, "confidence") or "ok").lower(), "note": _get(r, "banner"), "src": _get(r, "source"),
            "pods": [], "ex": {}, "versions": [],
        }
    for r in Q:
        name = _get(r, "program")
        if name not in progs:
            continue
        pod = {
            "n": _int(_get(r, "pod")), "type": (_get(r, "pod type") or "Circuit").strip(),
            "stations": _int(_get(r, "stations")), "seq": _get(r, "sequence").strip(),
            "sets": _get(r, "sets") or "1", "laps": _int(_get(r, "laps"), 1) or 1, "wr": _get(r, "work rest"),
            "rest_st": _int(_get(r, "rest between stations")), "brk_laps": _int(_get(r, "break between laps")),
            "reverse": _get(r, "reverse").lower() in ("yes", "y", "true", "1"),
            "mins": float(_get(r, "amrap", "block minutes") or 0), "note": _get(r, "note"),
        }
        if pod["seq"].lower() not in SEQS:
            warn.append(f"{name} pod {pod['n']}: unknown sequence '{pod['seq']}', played as Lap-first")
        progs[name]["pods"].append(pod)
    for r in E:
        name = _get(r, "program")
        if name not in progs or not _get(r, "exercise"):
            continue
        p = progs[name]
        ver = _get(r, "version") or "Main"
        if ver not in p["versions"]:
            p["versions"].append(ver)
        key = (ver, _int(_get(r, "pod")), _int(_get(r, "station")))
        p["ex"].setdefault(key, []).append({
            "name": _get(r, "exercise"), "side": _get(r, "side"), "part": _get(r, "part").upper(),
            "lap": _int(_get(r, "lap")),
        })
    lib = {}
    for name, p in progs.items():
        p["pods"].sort(key=lambda x: x["n"])
        if not p["pods"]:
            warn.append(f"{name}: no rows on the Pods tab, hidden")
            continue
        if not p["ex"]:
            warn.append(f"{name}: no exercises, hidden")
            continue
        # keep real versions first; 'Main' only holds shared lists when other versions exist
        vs = [v for v in p["versions"] if v != "Main"] or ["Main"]
        p["versions"] = vs
        p["sides"] = sorted({e["side"] for rows in p["ex"].values() for e in rows if e["side"]})
        try:
            build(p, vs[0], None, lambda x: x)
        except Exception as e:  # report and hide anything that can't be played
            warn.append(f"{name}: {e}, hidden")
            continue
        lib.setdefault(p["div"], {})[name] = p
    return lib, warn


# ---------- building the class ----------
def _rows(p, ver, pod, st):
    for v in (ver, "Main", *p["versions"]):
        rows = p["ex"].get((v, pod, st))
        if rows:
            return rows
    return []


def _pick(rows, lap, side):
    """Rows for one station in one lap -> {'parts': {'': name} or {'A': .., 'B': ..}} after lap and side filters."""
    rows = [r for r in rows if not r["lap"] or r["lap"] == lap] or rows
    sides = [r["side"] for r in rows if r["side"]]
    if sides:
        if side and side in sides:
            rows = [r for r in rows if r["side"] in ("", side)]
        else:  # show both options as "A / B"
            by_part = {}
            for r in rows:
                by_part.setdefault(r["part"], []).append(r["name"])
            return {k: " / ".join(dict.fromkeys(v)) for k, v in by_part.items()}
    out = {}
    for r in rows:
        out.setdefault(r["part"], r["name"])
    return out


def build(p, ver, side, adapt):
    """Return the core class as a list of steps {t, name, label, secs}. Raises ValueError on bad rows."""
    steps = []

    def add(t, name, label, secs):
        if secs > 0:
            steps.append({"t": t, "name": name, "label": label, "secs": int(secs)})

    npods = len(p["pods"])
    for pi, pod in enumerate(p["pods"]):
        pn, pre = pod["n"], (f"Pod {pod['n']} · " if npods > 1 else "")
        seq, typ = pod["seq"].lower(), pod["type"].lower()
        if typ in ("amrap", "block") or seq in ("amrap", "rep-based block"):
            moves = [adapt(_pick(_rows(p, ver, pn, s), 1, side).get("", "") or next(iter(_pick(_rows(p, ver, pn, s), 1, side).values()), ""))
                     for s in range(1, pod["stations"] + 1)]
            moves = [m for m in moves if m]
            if not moves:
                raise ValueError(f"pod {pn} has no exercises")
            kind = "AMRAP" if (typ == "amrap" or seq == "amrap") else "Block"
            add("amrap", " → ".join(moves), f"{pre}{kind} · {pod['mins']:g} min", pod["mins"] * 60)
        elif typ == "tabata" or seq.startswith("tabata"):
            moves = [adapt(next(iter(_pick(_rows(p, ver, pn, s), 1, side).values()), "")) for s in range(1, pod["stations"] + 1)]
            rounds = pod["laps"] or 8
            plan = parse_timing(pod["wr"] or "20/10", 1, 1)[0][0]
            for r in range(rounds):
                add("work", moves[r % len(moves)], f"{pre}Tabata · Round {r+1}/{rounds}", sum(plan[0]))
                add("rest", "Rest", f"{pre}Tabata · Round {r+1}/{rounds}", plan[1])
        elif typ == "finisher" or seq == "single hold":
            name = adapt(next(iter(_pick(_rows(p, ver, pn, 1), 1, side).values()), "Plank"))
            secs = _int(str(pod["wr"]).split("/")[0], 60)
            add("amrap", name, f"{pre}Finisher · hold", secs)
        else:
            n, L = pod["stations"], pod["laps"]
            if n < 1:
                raise ValueError(f"pod {pn} has 0 stations")
            plan = parse_timing(pod["wr"], pod["sets"], L)
            for lap in range(1, L + 1):
                order = list(range(1, n + 1))
                if pod["reverse"] and lap % 2 == 0:
                    order.reverse()
                sets = plan[lap - 1]
                lab_lap = f"Lap {lap}/{L} · " if L > 1 else ""

                def station(s):
                    names = _pick(_rows(p, ver, pn, s), lap, side)
                    if not names:
                        raise ValueError(f"pod {pn} station {s} has no exercise")
                    return {k: adapt(v) for k, v in names.items()}

                def one_set(s, k, work, rest, nm, combo=False):
                    lab = f"{pre}{lab_lap}Station {s}/{n}" + (f" · Set {k}/{len(sets)}" if len(sets) > 1 else "")
                    if combo and len(work) > 1 and ("A" in nm and "B" in nm):
                        add("work", nm["A"], lab + " · A", work[0])
                        add("work", nm["B"], lab + " · B", sum(work[1:]))
                    elif combo and ("A" in nm and "B" in nm):
                        add("work", nm["A"] + " + " + nm["B"], lab, sum(work))
                    else:
                        add("work", nm.get("") or " + ".join(nm.values()), lab, sum(work))
                    add("rest", "Rest", lab, rest)

                if seq == "superset":
                    for i in range(0, len(order), 2):
                        pair = order[i:i + 2]
                        names = {s: station(s) for s in pair}
                        for k, (work, rest) in enumerate(sets, 1):
                            for s in pair:
                                one_set(s, k, work, rest, names[s])
                        if pod["rest_st"] and i + 2 < len(order):
                            add("rest", "Rest", f"{pre}Move to next station", pod["rest_st"])
                elif seq == "lap-first" and len(sets) > 1:
                    names = {s: station(s) for s in order}
                    for k, (work, rest) in enumerate(sets, 1):
                        for j, s in enumerate(order):
                            one_set(s, k, work, rest, names[s])
                            if pod["rest_st"] and j < len(order) - 1:
                                add("rest", "Rest", f"{pre}Move to next station", pod["rest_st"])
                else:  # station-first, lap-first with 1 set, combo in set, split sets
                    for j, s in enumerate(order):
                        nm = station(s)
                        for k, (work, rest) in enumerate(sets, 1):
                            if seq == "split sets" and "A" in nm and "B" in nm:
                                one_set(s, k, work, rest, {"": nm["A"] if k % 2 else nm["B"]})
                            else:
                                one_set(s, k, work, rest, nm, combo=(seq == "combo in set"))
                        if pod["rest_st"] and j < len(order) - 1:
                            add("rest", "Rest", f"{pre}Move to next station", pod["rest_st"])
                if lap < L and pod["brk_laps"]:
                    add("break", "Hydrate", f"{pre}Water break after lap {lap}", pod["brk_laps"])
        if pi < npods - 1 and p["brk_pods"]:
            add("break", "Hydrate", f"Water break after pod {pn}", p["brk_pods"])
    # merge back-to-back rests, drop a rest right before a break, and the final rest
    out = []
    for s in steps:
        if out and s["t"] == "rest" and out[-1]["t"] == "rest":
            out[-1]["secs"] += s["secs"]
            continue
        if out and s["t"] == "break" and out[-1]["t"] == "rest":
            out.pop()
        out.append(s)
    while out and out[-1]["t"] in ("rest", "break"):
        out.pop()
    if not out:
        raise ValueError("nothing to play")
    return out
