import json
from urllib.parse import quote
import streamlit as st
import streamlit.components.v1 as components
from pathlib import Path

st.set_page_config(page_title="F45 Workout Player", page_icon="🏋️", layout="centered")

# Workout data was compiled from the public index at ectomorphing.com/all-f45-named-workouts/
# (not an official or exhaustive F45 archive). See workouts.json.
_ALL = json.loads((Path(__file__).parent / "workouts.json").read_text(encoding="utf-8"))
UNLISTED = _ALL.pop("_unlisted")
FORM = json.loads((Path(__file__).parent / "form.json").read_text(encoding="utf-8"))
CDN = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/"


def imgs(ex):
    f = FORM.get(ex, {})
    return [f"{CDN}{f['id']}/{k}.jpg" for k in (0, 1)] if f.get("id") else []
DATA = _ALL


def build_steps(exercises, rounds, names, pods=1, amrap=None, amrap_mins=4, tabata=None, brk=0, prep=10, pod_rounds=None):
    """Flatten a workout into a list of timed steps the browser player runs."""
    steps = []

    def add(t, name, label, secs):
        if secs > 0:
            steps.append({"t": t, "name": name, "label": label, "secs": int(secs), "next": ""})

    n = len(exercises)
    size = -(-n // pods)
    chunks = [exercises[k:k + size] for k in range(0, n, size)]
    for pi, chunk in enumerate(chunks):
        pod = f"Pod {pi+1} · " if len(chunks) > 1 else ""
        rr = pod_rounds[pi] if pod_rounds and pi < len(pod_rounds) else rounds
        nm = names if names and len(names) == len(rr) else [f"Lap {k+1}" for k in range(len(rr))]
        for li, (work, rest) in enumerate(rr):
            for si, ex in enumerate(chunk):
                label = f"{pod}{nm[li]} · Station {si+1}/{len(chunk)}"
                add("work", ex, label, work)
                add("rest", "Rest", label, rest)
        if amrap:
            add("amrap", " → ".join(amrap), f"{pod}AMRAP · as many rounds as possible", amrap_mins * 60)
        if pi < len(chunks) - 1 and brk:
            add("break", "Hydrate", "Between pods", brk)
    for mv in tabata or []:
        for r in range(1, 9):
            add("work", mv, f"Tabata · Round {r}/8", 20)
            add("rest", "Rest", f"Tabata · Round {r}/8", 10)
    while steps and steps[-1]["t"] == "rest":
        steps.pop()
    for k, s in enumerate(steps):
        nxt = next((x["name"] for x in steps[k+1:] if x["t"] != "rest"), "")
        s["next"] = nxt
        key = nxt if s["t"] == "rest" else s["name"]
        if s["t"] in ("work", "rest") and key in FORM:
            s["q"] = FORM[key]["q"]
            s["img"] = imgs(key)
    if steps and prep:
        first = steps[0]
        steps.insert(0, {"t": "ready", "name": first["name"], "label": "Get ready", "secs": int(prep), "next": "",
                         **({"q": first["q"], "img": first["img"]} if first.get("q") else {})})
    return steps


def render_player(steps, title):
    html = (Path(__file__).parent / "player.html").read_text(encoding="utf-8")
    safe = lambda o: json.dumps(o).replace("</", "<\\/")
    html = html.replace("__STEPS__", safe(steps)).replace("__TITLE__", safe(title))
    if hasattr(st, "iframe"):
        st.iframe(html, height=900)
    else:  # older Streamlit versions
        components.html(html, height=900, scrolling=True)


def mmss(secs):
    return f"{secs // 60}:{secs % 60:02d}"


st.title("🏋️ F45 Workout Player")
tab1, tab2 = st.tabs(["Workout library", "Build your own"])

with tab1:
    division = st.selectbox("Division", list(DATA))
    workout = st.selectbox("Workout", list(DATA[division]))
    w = DATA[division][workout]
    seqs = {"Published example": w["stations"], **w.get("alt", {})}
    seq = st.selectbox("Exercise sequence", list(seqs))
    ex = seqs[seq]
    st.caption(w["format"])
    if w.get("conf") == "low":
        st.warning("Low confidence: " + w.get("note", "source details are thin."))
    elif w.get("conf") == "check":
        st.info("Check against your studio: " + w.get("note", "some details were simplified."))
    elif w.get("note"):
        st.info(w["note"])

    rounds, names, pod_rounds = w["rounds"], w.get("names"), w.get("pod_rounds")
    amrap_mins = 4
    with st.expander("Timing options"):
        prep = st.number_input("Get-ready seconds", 0, 60, 10, 5, key="prep1")
        if w.get("amrap"):
            amrap_mins = st.number_input("AMRAP minutes", 1, 10, 4, key="am1",
                                         help="The source lists the AMRAP movements but not always the length; 4 min matches Special Ops.")
        if st.checkbox("Use one custom work/rest for every station"):
            cw = st.number_input("Work seconds", 5, 600, 40, 5)
            cr = st.number_input("Rest seconds", 0, 300, 20, 5)
            laps = st.number_input("Laps", 1, 10, len(rounds))
            rounds, names, pod_rounds = [(int(cw), int(cr))] * int(laps), [f"Lap {k+1}" for k in range(int(laps))], None

    steps = build_steps(ex, rounds, names, w.get("pods", 1), w.get("amrap"), int(amrap_mins),
                        w.get("tabata"), w.get("brk", 0), int(prep), pod_rounds)
    c1, c2 = st.columns(2)
    c1.metric("Stations", len(ex))
    c2.metric("Total time", mmss(sum(s["secs"] for s in steps)))
    with st.expander("Review stations and form"):
        for k, e in enumerate(ex, 1):
            f = FORM.get(e, {})
            c1, c2 = st.columns([1, 3])
            if f.get("id"):
                c1.image(imgs(e)[0], width=90)
            c2.markdown(f"**{k}. {e}**")
            if f.get("how"):
                c2.caption(f"Reference: {f['move']} — " + " ".join(f["how"][:2]))
            if f.get("q"):
                c2.markdown(f"[▶ Form video](https://www.youtube.com/results?search_query={quote(f['q'])})")
    render_player(steps, f"{workout} ({division})")
    st.caption(f"Source: [{workout} breakdown]({w['source']}) · timings and exercises vary by studio.")

    with st.expander("Named workouts with no published exercise list"):
        for div, lst in UNLISTED.items():
            st.markdown(f"**{div}:** " + ", ".join(lst))
        st.caption("The source index names these but has no page for them, so they can't be timed here. Use Build your own.")

with tab2:
    st.write("Type one exercise per line, set the intervals, and run it in the same player.")
    txt = st.text_area("Exercises (one per line)", "Squat Jumps\nPush-Ups\nMountain Climbers\nLunges\nPlank", height=160)
    a, b, c = st.columns(3)
    cw = a.number_input("Work (s)", 5, 600, 40, 5, key="cw2")
    cr = b.number_input("Rest (s)", 0, 300, 20, 5, key="cr2")
    cl = c.number_input("Laps", 1, 10, 3, key="cl2")
    cprep = st.number_input("Get-ready seconds", 0, 60, 10, 5, key="prep2")
    mine = [l.strip() for l in txt.splitlines() if l.strip()]
    if mine:
        s2 = build_steps(mine, [(int(cw), int(cr))] * int(cl), [f"Lap {k+1}" for k in range(int(cl))], prep=int(cprep))
        st.metric("Total time", mmss(sum(s["secs"] for s in s2)))
        render_player(s2, "Custom workout")
    else:
        st.warning("Add at least one exercise.")
