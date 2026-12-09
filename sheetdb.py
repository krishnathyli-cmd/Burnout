"""Load the workout library from a Google Sheet (Programs + Exercises tabs) into the app's data format."""
import csv
import io
import re
import urllib.parse
import urllib.request

TIMING = re.compile(r"(\d+)\s*/\s*(\d+)(?:\s*[xX×]\s*(\d+))?")


def _norm(h):
    return re.sub(r"[^a-z0-9]+", " ", (h or "").lower()).strip()


# header name (normalised, prefix match) -> key
COLS = {
    "division": "division", "program": "program", "active": "active", "type": "type", "pods": "pods",
    "work rest by lap": "timing", "water break": "brk", "lap names": "names", "format note": "format",
    "reference workout": "ref", "confidence": "conf", "banner note": "note", "source": "source",
    "amrap minutes": "amrap_mins", "finisher sec": "fin_secs", "finisher": "fin_name",
    "block sec": "blk_secs", "block rest": "blk_rest", "block style": "blk_style", "choose": "choose",
}


def _rows(text):
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return []
    hdr, out = rows[0], []
    keys = []
    for h in hdr:
        n = _norm(h)
        k = None
        for pre in sorted(COLS, key=len, reverse=True):
            if n.startswith(pre):
                k = COLS[pre]
                break
        keys.append(k or n)
    for r in rows[1:]:
        if any(c.strip() for c in r):
            out.append({keys[i]: (r[i].strip() if i < len(r) else "") for i in range(len(keys))})
    return out


def parse_timing(s):
    """'20/10 x3, 40/20' -> [(20,10),(20,10),(20,10),(40,20)]; raises ValueError if nothing parses."""
    out = []
    for m in TIMING.finditer(s or ""):
        out += [[int(m.group(1)), int(m.group(2))]] * int(m.group(3) or 1)
    if not out:
        raise ValueError(f"can't read timing '{s}'")
    return out


def _int(v, default=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


def parse(programs_csv, exercises_csv):
    """Returns (DATA, warnings). DATA = {division: {program: workout dict}} in the app's format."""
    P, E, warn = _rows(programs_csv), _rows(exercises_csv), []
    ex = {}
    for r in E:
        n, ln, e = r.get("program", ""), r.get("list", "") or "Published example", r.get("exercise", "")
        if n and e:
            ex.setdefault(n, {}).setdefault(ln, []).append(e)
    rows = {r["program"]: r for r in P if r.get("program") and r.get("active", "yes").lower() not in ("no", "n", "false", "0")}
    built, order = {}, []

    def build(name, depth=0):
        if name in built:
            return built[name]
        r = rows[name]
        lists = ex.get(name, {})
        main_lists = {k: v for k, v in lists.items() if k.lower() != "amrap" and k.lower() != "tabata" and not k.lower().startswith("block")}
        blocks_l = sorted((k for k in lists if k.lower().startswith("block")), key=lambda k: _int(re.sub(r"\D", "", k)))
        w = {"source": r.get("source", ""), "format": r.get("format", ""), "pods": max(1, _int(r.get("pods"), 1)), "brk": _int(r.get("brk"))}
        ref = None
        if r.get("ref") and not r["ref"].lower().startswith("n/a"):
            if r["ref"] in rows and r["ref"] != name and depth < 3:
                ref = build(r["ref"], depth + 1)
            else:
                warn.append(f"{name}: reference workout '{r['ref']}' not found, ignored")
        if blocks_l:
            bs, br = _int(r.get("blk_secs"), 240), _int(r.get("blk_rest"), 0)
            w["blocks"] = [{"moves": lists[k], "secs": bs, "rest": br, **({"pair": True} if r.get("blk_style", "").lower() == "pair" else {})} for k in blocks_l]
            w["stations"] = [m for k in blocks_l for m in lists[k]]
            w["rounds"] = [[40, 20]]
        elif main_lists:
            labels = list(main_lists)
            w["stations"] = main_lists[labels[0]]
            if labels[0] != "Published example":
                w["first"] = labels[0]
            if len(labels) > 1:
                w["alt"] = {k: main_lists[k] for k in labels[1:]}
        else:
            warn.append(f"{name}: no exercises on the Exercises tab, hidden")
            return None
        t = r.get("timing", "")
        if "pod" in t.lower() and ":" in t:
            pr = []
            for seg in t.split(";"):
                pr.append(parse_timing(seg.split(":", 1)[1]))
            w["pod_rounds"], w["rounds"] = pr, pr[0]
        elif t and not blocks_l:
            try:
                w["rounds"] = parse_timing(t)
            except ValueError as e:
                warn.append(f"{name}: {e}")
        if "rounds" not in w:
            if ref and ref.get("rounds"):
                w["rounds"] = ref["rounds"]
                for k in ("pod_rounds", "names"):
                    if ref.get(k) and k not in w:
                        w[k] = ref[k]
                if not r.get("pods") and ref.get("pods"):
                    w["pods"] = ref["pods"]
                if not r.get("brk") and ref.get("brk"):
                    w["brk"] = ref["brk"]
            else:
                w["rounds"] = [[40, 20]] * 3
                warn.append(f"{name}: no timing and no reference, using 40/20 x3")
        nm = [x.strip() for x in r.get("names", "").split("|") if x.strip()]
        if nm and len(nm) == len(w["rounds"]):
            w["names"] = nm
        if lists.get("AMRAP"):
            w["amrap"] = lists["AMRAP"]
            w["amrap_mins"] = _int(r.get("amrap_mins"), 4)
        if lists.get("Tabata"):
            w["tabata"] = lists["Tabata"]
        if r.get("fin_name"):
            w["finisher"] = {"name": r["fin_name"], "secs": _int(r.get("fin_secs"), 120)}
        if r.get("choose", "").lower() in ("yes", "y", "true", "1"):
            w["choose"] = True
        typ = r.get("type", "")
        w["conf"] = (r.get("conf") or ("standin" if typ.lower().startswith("stand") else "ok")).lower()
        if r.get("note"):
            w["note"] = r["note"]
        if not w["format"]:
            w["format"] = f"{len(w['stations'])} stations"
        w["_div"] = r.get("division") or "Other"
        built[name] = w
        return w

    for name in rows:
        build(name)
    data = {}
    for name in rows:
        w = built.get(name)
        if w:
            data.setdefault(w.pop("_div"), {})[name] = w
    return data, warn


def fetch(sheet_id, tab, timeout=12):
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&headers=1&sheet={urllib.parse.quote(tab)}"
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def load(sheet_id):
    prog, exer = fetch(sheet_id, "Programs"), fetch(sheet_id, "Exercises")
    data, warn = parse(prog, exer)
    if not data:
        first = prog.strip().splitlines()[0][:150] if prog.strip() else "(empty response)"
        ef = exer.strip().splitlines()[0][:120] if exer.strip() else "(empty)"
        raise ValueError(f"no usable rows. Exercises tab starts with: {ef} | warnings: {'; '.join(warn[:2])[:120]} | Programs starts with: {first[:60]}")
    return data, warn
