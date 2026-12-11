import json
import re
from urllib.parse import quote
import streamlit as st
import streamlit.components.v1 as components
from pathlib import Path

st.set_page_config(page_title="Burnout Site", page_icon="🏋️", layout="centered")

# Workout data was compiled from the public index at ectomorphing.com/all-f45-named-workouts/
# (not an official or exhaustive F45 archive). See workouts.json.
import master

# The workout library lives in this Google Sheet (tabs: Programs, Pods, Exercises; "anyone with the link can view").
# Override with st.secrets["sheet_id"] if you move it. master_snapshot.json is the offline fallback.
SHEET_ID = "1Gew8y790dVreoBDYzVxgCjK5w27dX3bjFaC2Yl4Inic"


@st.cache_data(ttl=300, show_spinner=False)
def load_library(sheet_id):
    """Sheet first; if it can't be reached or read, fall back to the bundled snapshot."""
    try:
        data, warn = master.load_live(sheet_id)
        if not data:
            raise ValueError("no playable programs: " + "; ".join(warn[:3]))
        return data, warn, "sheet"
    except Exception as e:  # network, permissions, bad format
        data, warn = master.load_snapshot(Path(__file__).parent / "master_snapshot.json")
        code = getattr(e, "code", None)
        hint = {400: "a tab is missing or misnamed (they must be called Programs, Pods and Exercises)",
                401: "the sheet is not shared (set General access to Anyone with the link, Viewer)",
                403: "the sheet is not shared (set General access to Anyone with the link, Viewer)",
                404: "the sheet ID in app.py is wrong or the sheet was deleted"}.get(code, "")
        msg = f"Could not read the Google Sheet ({type(e).__name__}{f' {code}' if code else ''}"
        msg += f": {hint}" if hint else (f": {str(e)[:250]}" if not code else "")
        return data, [msg + "); showing the built-in copy."] + warn, "built-in"


try:
    _sid = st.secrets.get("sheet_id", SHEET_ID)
except Exception:
    _sid = SHEET_ID
_ALL, SHEET_WARN, LIB_SRC = load_library(_sid)
UNLISTED = {}
try:
    CLIP_BASE = str(st.secrets.get("clip_base", "")).rstrip("/")
except Exception:
    CLIP_BASE = ""


@st.cache_data(ttl=300, show_spinner=False)
def load_clipmap(sheet_id):
    """Optional 'Clips' tab: Exercise | Clip (file name without .mp4). Lets many exercises share one clip."""
    try:
        import csv, io
        rows = list(csv.reader(io.StringIO(master.fetch(sheet_id, "Clips"))))
        return {r[0].strip().lower(): r[1].strip() for r in rows[1:] if len(r) > 1 and r[0].strip() and r[1].strip()}
    except Exception:
        return {}


CLIPMAP = load_clipmap(_sid) if CLIP_BASE else {}
FORM = json.loads((Path(__file__).parent / "form.json").read_text(encoding="utf-8"))
CDN = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/"


def form_for(ex):
    """Form info for an exercise: exact match, else a close name that starts with it."""
    if ex in FORM:
        return FORM[ex]
    low = ex.lower()
    for k, v in FORM.items():
        if k.lower().startswith(low) or low.startswith(k.lower()):
            return v
    return {}


def imgs(ex):
    f = form_for(ex)
    return [f"{CDN}{f['id']}/{k}.jpg" for k in (0, 1)] if f.get("id") else []


def video_q(ex):
    q = re.split(r"\s\+\s|\s/\s", ex)[0]
    q = re.sub(r"\(.*?\)|\b\d+\s*[xX]\b|\b[xX]\s*\d+\b|\b\d+\b|Tempo 4-0-1|Partnered|Revo|REVO", "", q)
    return f"how to do {re.sub(r' +', ' ', q).strip()} exercise form"


# Machines this studio doesn't have are swapped for a bike, treadmill or bodyweight move.
SWAP = [
    (r"ski erg.*", "Treadmill Sprint"),
    (r"rowing \+ cycling", "Bike Seated + Treadmill Sprint"),
    (r"(high-intensity )?rowing( machine)?( partnered)?|rowers", "Bike Seated"),
    (r"bike erg seated", "Bike Seated"),
    (r"rower knee tuck", "Feet Up Crunches"),
    (r"sled pushes \+ skipping", "Bear Crawls + Skipping"),
    (r"sled push", "Bear Crawls"),
]


def adapt(ex, on):
    if on:
        for pat, new in SWAP:
            if re.fullmatch(pat, ex.strip(), re.I):
                return new
    return ex


DATA = _ALL


def arch(e):
    """Pick a stick-figure animation for an exercise name (None when no good match)."""
    f = re.split(r"\s\+\s|\s/\s", e.lower())[0]
    f = re.sub(r"\(.*?\)|\b\d+\s*x\b|\bx\s*\d+\b|\b\d+\b", "", f)
    has = lambda p: re.search(p, f)
    if has(r"shoot[- ]?throughs?|triple switch|point hold"): return "climber"
    if has(r"straights|hammer fists?|drop punch|power kicks?|lying boxing"): return "punch"
    if has(r"a-?steps|single knees|revo (overhead )?running|treadmill|s run|pulling \w* ?steps"): return "run"
    if has(r"jackknives|flutter kicks?|heel touch|straight leg hold|scissor kicks?|knee tucks?|hamstring tucks"): return "crunch"
    if has(r"90/90|hip switch"): return "hip_circle"
    if has(r"single leg bound|forward.*jump|^forward\s*$|^skaters|cross over"): return "hop"
    if has(r"hang pull|high row"): return "clean"
    if has(r"hip thrusts?"): return "bridge"
    if has(r"bulgarian"): return "lunge"
    if has(r"halo"): return "arm_circle"
    if has(r"skull crushers?"): return "tri_ext"
    if has(r"hamstring curl|leg curl|glute bridge|bridge|figure|pigeon|butterfly stretch"): return "bridge"
    if has(r"manmaker|maneater"): return "burpee"
    if has(r"reverse fly|rear delt|sub scap|bent over fly|prone plates"): return "rev_fly"
    if has(r"\bfly\b"): return "fly"
    if has(r"bench|chest press|incline|swiss ball.*press"): return "bench_press"
    if has(r"kick ?backs"): return "kickback"
    if has(r"tricep|triceps extension|dips"): return "tri_ext" if not has(r"stretch") else "tri"
    if has(r"pull[- ]?ups?|\bchins?\b|lat pulldown|rope climb|scapula"): return "pullup"
    if has(r"ski erg"): return "ski"
    if has(r"rowing|rowers?\b|bike erg"): return "row_erg" if not has(r"knee tuck") else "crunch"
    if has(r"bike|cycling"): return "bike"
    if has(r"battle rope"): return "ropes"
    if has(r"punch|boxing shield|uppercut|ground and pound"): return "punch"
    if has(r"sled|\bpush\b$"): return "sled"
    if has(r"shoulder taps?|shoulder touch|opposite shoulder|midline taps|toe taps|heel taps|ground touch|heel touch"): return "taps"
    if has(r"shoot ?throughs?|shoot ups|bear crawl|spiderman|knee to elbow|knee touches|duck walk|jackknife|windscreen|ab wheel"): return "climber" if not has(r"jackknive?s?|windscreen|knee to elbow|ab wheel") else ("crunch" if not has(r"ab wheel") else "plank")
    if has(r"inchworm|hand walks"): return "inchworm"
    if has(r"clean|snatch|high pull"): return "clean"
    if has(r"calf raise|ankle rock"): return "calf_raise"
    if has(r"superman|back extension"): return "superman"
    if has(r"wood chop|round the world|over (the )?shoulder"): return "chop" if not has(r"throw") else "slam"
    if has(r"raise") : return "raise"
    if has(r"bicep|pulses"): return "curl"
    if has(r"^jump$|hop|jump on|jumping on|jump rope|jumps|lateral jump|180|plyo jump|crouch start|in & out|in-out"): return "hop" if not has(r"crouch") else "jump_squat"
    if has(r"shuffle|shuttle|cones|ladder|lateral run|back pedal|backward movement|reverse shuffle|defensive|knee hugs|slides pike|medicine ball shuffle|ikky"): return "run"
    if has(r"leg press"): return "squat"
    if has(r"glute kicks"): return "run"
    if has(r"\bpress\b") and not has(r"press up"): return "press"
    if has(r"cat[- ]cow|cat stretch|child|bird dog|downward dog|thread the needle"): return "catcow"
    if has(r"world.s greatest"): return "wgs"
    if has(r"torso twist|thoracic|rotation"): return "side_bend"
    if has(r"90/90|cossack"): return "cossack"
    if has(r"arm circle|shoulder circle"): return "arm_circle"
    if has(r"hip circle"): return "hip_circle"
    if has(r"shoulder roll|neck|chest doorway|cross-body|walking quad"): return "shoulder_roll" if has(r"roll|neck stretch") else ("chest" if has(r"chest|cross-body") else "quad")
    if has(r"hamstring sweep|standing hamstring"): return "fold"
    if has(r"hip flexor"): return "hipflex"
    if has(r"spinal twist|lying spinal"): return "lying_twist"
    if has(r"calf stretch"): return "calf"
    if has(r"quad stretch"): return "quad"
    if has(r"burpee|sprawl"): return "burpee"
    if has(r"mountain climb"): return "climber"
    if has(r"push[- ]?up|press[- ]?up|yogy"): return "pushup"
    if has(r"\bplank\b|hollow"): return "plank"
    if has(r"star jump|seal jack|jumping jack"): return "jump_star"
    if has(r"jump squat|squat jump|speed squat"): return "jump_squat"
    if has(r"tuck jump|box jump|broad jump|jump lunge|plyo lunge") : return "jump_tuck"
    if has(r"squat|thruster|wall ball") and not has(r"press up"): return "squat"
    if has(r"lunge|step[- ]?up"): return "lunge"
    if has(r"deadlift|romanian|good morning|rdl"): return "hinge"
    if has(r"swing") and not has(r"swing into"): return "swing"
    if has(r"\brows?\b") and not has(r"rowing|rower"): return "row"
    if has(r"shoulder press|push press|overhead press|arnold|hoffman"): return "press"
    if has(r"curl") and not has(r"leg curl|hamstring|\bleg\b"): return "curl"
    if has(r"v sit|sit[- ]?up"): return "situp"
    if has(r"crunch|bicycle|flutter|leg raise|jackknife|russian"): return "crunch"
    if has(r"slam"): return "slam"
    if has(r"high knee|sprint|skipping|butt kick|fast feet|heel click|ice skater|a steps|quick step"): return "run"
    return None


def has_weight(e):
    return bool(re.search(r"dumbbell|kettlebell|\bkb\b|\bdb\b|barbell|\bbb\b|plate|sandbag|deadball|dball|medicine ball|ybell|y-bell|revo|sledgehammer", e.lower()))


HI = (r"burpee|jump|sprint|bike|cycling|skipping|jump rope|mountain climb|battle rope|shuttle|ski erg|rowing|rower|"
      r"high knee|butt kick|punch|boxing|plyo|hop|shuffle|sled|bear crawl|star jump|jack|treadmill|run\b|sprawl|"
      r"shoot|slam|swing|thruster|manmaker|maneater|ice skater|fast feet|agility|ladder|cones|climb")


def burn(w, division):
    """Rough 0-3 flame estimate from the mix of exercises and the work:rest ratio. Not a calorie count."""
    if division == "Recovery":
        return 0, "Mobility and stretching, so not a calorie-burn session."
    moves = list(w["stations"]) + [m for b in w.get("blocks") or [] for m in b["moves"]] + list(w.get("amrap") or [])
    flat = [p for m in moves for p in re.split(r"\s/\s|\s\+\s", m)]
    hi = sum(bool(re.search(HI, m.lower())) for m in flat) / max(1, len(flat))
    slow = sum(bool(re.search(r"tempo|pause|pulse|partials|hold", m.lower())) for m in flat) / max(1, len(flat))
    if w.get("blocks"):
        work = sum(b["secs"] for b in w["blocks"])
        rest = sum(b.get("rest", 0) for b in w["blocks"])
    else:
        work = sum(a for a, _ in w["rounds"])
        rest = sum(b for _, b in w["rounds"])
    ratio = work / max(1, work + rest)
    if w.get("pod_rounds"):
        ratio = sum(a for r in w["pod_rounds"] for a, _ in r) / max(1, sum(a + b for r in w["pod_rounds"] for a, b in r))
    score = 0.55 * hi + 0.45 * min(1, max(0, (ratio - 0.5) / 0.3)) - 0.25 * slow
    if w.get("amrap") or w.get("blocks") or w.get("tabata"):
        score += 0.08
    n = 3 if score >= 0.70 else 2 if score >= 0.40 else 1
    mix = "mostly cardio and jumping" if hi >= 0.55 else "a cardio and strength mix" if hi >= 0.25 else "mostly strength moves"
    rest_txt = "short rests" if ratio >= 0.7 else "medium rests" if ratio >= 0.6 else "long rests"
    tempo = ", slow tempo reps" if slow >= 0.3 else ""
    return n, f"{mix}, {rest_txt}{tempo}."


def build_steps(exercises, rounds, names, pods=1, amrap=None, amrap_mins=4, tabata=None, brk=0, prep=10, pod_rounds=None, blocks=None, finisher=None, repeats=1):
    """Flatten a workout into a list of timed steps the browser player runs."""
    steps = []

    def add(t, name, label, secs):
        if secs > 0:
            steps.append({"t": t, "name": name, "label": label, "secs": int(secs), "next": ""})

    n = len(exercises)
    size = max(1, -(-n // pods))
    chunks = [] if blocks else [exercises[k:k + size] for k in range(0, n, size)]
    for bi, b in enumerate(blocks or []):
        sep = " ⇄ " if b.get("pair") else " → "
        add("amrap", sep.join(b["moves"]), f"Block {bi+1}/{len(blocks)} · {b['secs']//60} min", b["secs"])
        if bi < len(blocks) - 1 and b.get("rest"):
            add("break", "Rest", "Between blocks", b["rest"])
    for pi, chunk in enumerate(chunks):
        pod = f"Pod {pi+1} · " if len(chunks) > 1 else ""
        rr = pod_rounds[pi] if pod_rounds and pi < len(pod_rounds) else rounds
        nm = names if names and len(names) == len(rr) else [f"Lap {k+1}" for k in range(len(rr))]
        for li, (work, rest) in enumerate(rr):
            for si, ex in enumerate(chunk):
                for rep in range(repeats):
                    label = f"{pod}{nm[li]} · Station {si+1}/{len(chunk)}" + (f" · Set {rep+1}/{repeats}" if repeats > 1 else "")
                    add("work", ex, label, work)
                    add("rest", "Rest", label, rest)
        if amrap:
            add("amrap", " → ".join(amrap), f"{pod}AMRAP · as many rounds as possible", amrap_mins * 60)
        if pi < len(chunks) - 1 and brk:
            add("break", "Hydrate", "Between pods", brk)
    if finisher:
        add("amrap", finisher["name"], "Finisher", finisher["secs"])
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
        if s["t"] in ("work", "rest") and key:
            f = form_for(key)
            s["q"] = f.get("q") or video_q(key)
            if imgs(key):
                s["img"] = imgs(key)
        if s["t"] in ("work", "rest"):
            an = arch(key)
            if an:
                s["anim"], s["wt"] = an, has_weight(key)
    if steps and prep:
        first = steps[0]
        steps.insert(0, {"t": "ready", "name": first["name"], "label": "Get ready", "secs": int(prep), "next": "",
                         **({"q": first["q"], "img": first.get("img", [])} if first.get("q") else {}),
                         **({"anim": first["anim"], "wt": first["wt"]} if first.get("anim") else {})})
    return steps


WARM = [("Arm Circles", "arm_circle"), ("Side Bends", "side_bend"), ("Leg Swings (Front)", "leg_swing"),
        ("Leg Swings (Side)", "leg_swing"), ("Hip Circles", "hip_circle"), ("Cat-Cow", "catcow"),
        ("Inchworm Walkout", "inchworm"), ("World's Greatest Stretch", "wgs"), ("Cossack Squat", "cossack"),
        ("Walking Lunge with Twist", "lunge"), ("High Knees (Easy)", "run"), ("Butt Kicks", "run"),
        ("Glute Bridge", "bridge"), ("Shoulder Rolls", "shoulder_roll"), ("Deep Squat Hold", "deep_squat")]
COOL = [("Cross-Body Shoulder Stretch", "chest"), ("Chest Opener", "chest"), ("Triceps Stretch", "tri"),
        ("Standing Quad Stretch", "quad"), ("Standing Hamstring Fold", "fold"), ("Hip Flexor Lunge Stretch", "hipflex"),
        ("Calf Stretch", "calf"), ("Figure-4 Glute Stretch", "bridge"), ("Lying Spinal Twist", "lying_twist"),
        ("Child's Pose", "catcow")]


def stretch_steps(items, t, secs, label):
    out = []
    for k, (nm, an) in enumerate(items, 1):
        d = {"t": t, "name": nm, "label": f"{label} · {k}/{len(items)}", "secs": secs, "anim": an, "wt": False,
             "q": f"how to do {nm} stretch"}
        out.append(d)
    for k, d in enumerate(out):
        d["next"] = out[k + 1]["name"] if k + 1 < len(out) else ""
    return out


def demo_steps(moves, secs=4):
    seen, out = [], []
    for m in moves:
        for part in re.split(r"\s/\s|\s\+\s", m):
            part = part.strip()
            if part and part not in seen and part.lower() not in ("rest", "hydrate"):
                seen.append(part)
    for k, nm in enumerate(seen, 1):
        d = {"t": "demo", "name": nm, "label": f"Exercise preview · {k}/{len(seen)}", "secs": secs,
             "next": seen[k] if k < len(seen) else "", "q": form_for(nm).get("q") or video_q(nm)}
        if imgs(nm):
            d["img"] = imgs(nm)
        an = arch(nm)
        if an:
            d["anim"], d["wt"] = an, has_weight(nm)
        out.append(d)
    return out


def wrap_class(core, moves, demo=True, warm=True, cool=True):
    """Demo -> stretch -> workout -> cool-down."""
    pre = (demo_steps(moves) if demo else []) + (stretch_steps(WARM, "warm", 20, "Warm-up") if warm else [])
    post = stretch_steps(COOL, "cool", 30, "Cool-down") if cool else []
    for k, d in enumerate(pre):
        nxt = pre[k + 1]["name"] if k + 1 < len(pre) else (core[0]["name"] if core else "")
        d["next"] = ("Stretch: " + nxt) if (d["t"] == "demo" and k + 1 < len(pre) and pre[k + 1]["t"] == "warm") else nxt
    if post and core:
        core[-1]["next"] = "Cool-down: " + post[0]["name"]
    return pre + core + post


def apply_choose(steps):
    """Paired 'A / B' stations: show both options, animate both, no voice."""
    for s_ in steps:
        s_["mute"] = True
        key = s_.get("next", "") if s_["t"] == "rest" else s_["name"]
        if " / " in key:
            a, b = [x.strip() for x in key.split(" / ", 1)]
            s_["choose"] = [a, b]
            s_.pop("img", None)
            s_["anim"], s_["wt"] = arch(a), has_weight(a)
            s_["anim2"], s_["wt2"] = arch(b), has_weight(b)
            s_["q"] = form_for(a).get("q") or video_q(a)
            for k_ in ("anim", "anim2"):
                if not s_[k_]:
                    s_.pop(k_)
    return steps


def render_player(steps, title):
    html = (Path(__file__).parent / "player.html").read_text(encoding="utf-8")
    safe = lambda o: json.dumps(o).replace("</", "<\\/")
    html = html.replace("__STEPS__", safe(steps)).replace("__TITLE__", safe(title)).replace("__CLIPS__", safe({"base": CLIP_BASE, "map": CLIPMAP}))
    if hasattr(st, "iframe"):
        st.iframe(html, height=900)
    else:  # older Streamlit versions
        components.html(html, height=900, scrolling=True)


def decorate(steps, prep=10):
    """Add next-up, form links, pictures and stick-figure animation; put a get-ready step first."""
    for k, s in enumerate(steps):
        s.setdefault("next", "")
        nxt = next((x["name"] for x in steps[k+1:] if x["t"] not in ("rest",)), "")
        s["next"] = nxt
        key = nxt if s["t"] == "rest" else s["name"]
        if s["t"] in ("work", "rest") and key and key != "Hydrate":
            f = form_for(key)
            s["q"] = f.get("q") or video_q(key)
            if imgs(key):
                s["img"] = imgs(key)
            an = arch(key)
            if an:
                s["anim"], s["wt"] = an, has_weight(key)
    if steps and prep:
        first = steps[0]
        steps.insert(0, {"t": "ready", "name": first["name"], "label": "Get ready", "secs": int(prep), "next": "",
                         **({"q": first["q"], "img": first.get("img", [])} if first.get("q") else {}),
                         **({"anim": first["anim"], "wt": first["wt"]} if first.get("anim") else {})})
    return steps


def burn_steps(steps, division):
    """Rough 0-3 flame estimate from the moves actually played and the real work:rest. Not a calorie count."""
    if division == "Recovery":
        return 0, "Mobility and stretching, so not a calorie-burn session."
    moves = [p for s in steps if s["t"] in ("work", "amrap") for p in re.split(r"\s/\s|\s\+\s|\s→\s", s["name"])]
    hi = sum(bool(re.search(HI, m.lower())) for m in moves) / max(1, len(moves))
    slow = sum(bool(re.search(r"tempo|pause|pulse|partials|hold", m.lower())) for m in moves) / max(1, len(moves))
    work = sum(s["secs"] for s in steps if s["t"] in ("work", "amrap"))
    rest = sum(s["secs"] for s in steps if s["t"] in ("rest", "break"))
    ratio = work / max(1, work + rest)
    score = 0.55 * hi + 0.45 * min(1, max(0, (ratio - 0.5) / 0.3)) - 0.25 * slow
    score += 0.08 if any(s["t"] == "amrap" for s in steps) else 0
    n = 3 if score >= 0.70 else 2 if score >= 0.40 else 1
    mix = "mostly cardio and jumping" if hi >= 0.55 else "a cardio and strength mix" if hi >= 0.25 else "mostly strength moves"
    rest_txt = "short rests" if ratio >= 0.7 else "medium rests" if ratio >= 0.6 else "long rests"
    return n, f"{mix}, {rest_txt}" + (", slow tempo reps." if slow >= 0.3 else ".")


@st.cache_data(show_spinner=False)
def flames(_lib_id, division, name):
    p = DATA[division][name]
    try:
        return burn_steps(master.build(p, p["versions"][0], None, lambda x: x), division)[0]
    except Exception:
        return 0


def mmss(secs):
    return f"{secs // 60}:{secs % 60:02d}"



def install_hint():
    """Best effort: let phones install the page as a full-screen app (needs static/ and .streamlit/config.toml)."""
    code = ("""<script>
    try{const d=window.parent.document,h=d.head;
    const add=(t,a)=>{const e=d.createElement(t);for(const k in a)e.setAttribute(k,a[k]);h.appendChild(e)};
    if(!d.querySelector('link[rel=manifest]')){
      add('link',{rel:'manifest',href:'/app/static/manifest.json'});
      add('link',{rel:'apple-touch-icon',href:'/app/static/icon-192.png'});
      add('meta',{name:'theme-color',content:'#16a34a'});
      add('meta',{name:'apple-mobile-web-app-capable',content:'yes'});
      add('meta',{name:'mobile-web-app-capable',content:'yes'});
      add('meta',{name:'apple-mobile-web-app-title',content:'Burnout Site'});}
    }catch(e){}
    </script>""")
    if hasattr(st, "iframe"):
        st.iframe(code, height=1)
    else:
        components.html(code, height=0)


install_hint()
st.markdown("<style>div.block-container{padding-top:1.2rem}</style>", unsafe_allow_html=True)

# ---- Screen 1: pick ----
st.markdown("""<style>
.st-key-hdr [data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important;gap:.4rem!important;align-items:center}
.st-key-hdr [data-testid="stColumn"]{min-width:0!important;width:auto!important;flex:0 0 auto!important}
.st-key-hdr [data-testid="stColumn"]:first-child{flex:1 1 auto!important}
.st-key-hdr button{padding:.25rem .6rem!important;min-height:2.2rem}
</style>""", unsafe_allow_html=True)
hdr = st.container(key="hdr")
h1, h2, h3 = hdr.columns([6, 1, 1], vertical_alignment="center")
h1.markdown("### 🏋️ Burnout Site")
if h2.button("↻", help="Reload the Google Sheet now"):
    load_library.clear()
    st.rerun()
with h3.popover("⚙", help="Settings"):
    studio = st.checkbox("My studio only has a bike and treadmill for cardio machines", value=True,
                         help="Swaps rowing, ski erg and sled stations for a bike, treadmill or bodyweight move.")
    st.caption("Library: live from your Google Sheet" if LIB_SRC == "sheet" else "Library: built-in copy (sheet unreachable)")
    if SHEET_WARN:
        st.markdown(f"**Sheet check ({len(SHEET_WARN)})**")
        for _m in SHEET_WARN:
            st.caption("• " + _m)
if LIB_SRC != "sheet":
    st.caption("⚠️ Using the built-in copy; tap ⚙ for details.")

division = st.radio("Division", list(DATA), horizontal=True, label_visibility="collapsed")
workout = st.selectbox(
    "Workout", list(DATA[division]),
    format_func=lambda n: n + ("  " + "🔥" * flames(LIB_SRC + str(len(SHEET_WARN)), division, n) if division != "Recovery" else ""))
p = DATA[division][workout]
c1, c2 = st.columns(2)
version = c1.selectbox("Version", p["versions"], disabled=len(p["versions"]) < 2)
side = None
if p["sides"]:
    both = "Both (this or that)"
    pick = c2.selectbox("Option", [both] + p["sides"])
    side = None if pick == both else pick
else:
    c2.selectbox("Option", ["One exercise per station"], disabled=True)
summary = st.empty()

swaps = set()
def adapt_n(x):
    y = adapt(x, studio)
    if y != x:
        swaps.add(x)
    return y

try:
    core = master.build(p, version, side, adapt_n)
except ValueError as e:
    st.error(f"This program can't be played: {e}. Fix its rows in the sheet and tap ↻.")
    st.stop()

# ---- Screen 2: details ----
with st.expander("Details"):
    if p["conf"] == "low":
        st.warning("Low confidence: " + (p["note"] or "source details are thin."))
    elif p["conf"] == "standin":
        st.info("Stand-in session: " + (p["note"] or "built from F45's description, not the real class."))
    elif p["note"]:
        st.info(p["note"])
    nb, why = burn_steps(core, division)
    st.caption((f"{'🔥' * nb} Burn estimate: {why} (my estimate from the moves and rest, not a calorie count.)") if nb else why)
    if swaps:
        st.caption(f"Adapted for your studio: {len(swaps)} machine exercise(s) swapped.")
    t1, t2 = st.columns(2)
    use_demo = t1.toggle("Exercise demo (4 s each)", True)
    use_warm = t2.toggle("Warm-up (15 × 20 s)", True)
    use_cool = t1.toggle("Cool-down (10 × 30 s, extra)", True)
    prep = t2.number_input("Get-ready seconds", 0, 60, 10, 5, key="prep1")
    preview_box = st.container()

choose = p["choose"] and side is None
core = decorate(core, int(prep))
if choose:
    apply_choose(core)
moves = [m.strip() for s in core if s["t"] in ("work", "amrap") for m in s["name"].split(" → ")]
steps = wrap_class(core, moves, demo=use_demo, warm=use_warm, cool=use_cool)
cool_secs = sum(s["secs"] for s in steps if s["t"] == "cool")
class_secs = sum(s["secs"] for s in steps) - cool_secs
circ = [q for q in p["pods"] if q["type"].lower() == "circuit"]
seqs = list(dict.fromkeys(q["seq"] for q in p["pods"] if q["seq"]))
summary.markdown(
    f"**{round(class_secs / 60)} min** class"
    + (f" &nbsp;+ {round(cool_secs / 60)} min cool-down" if cool_secs else "")
    + f"<br><span style='opacity:.7;font-size:.9em'>{len(p['pods'])} pod{'s' if len(p['pods']) > 1 else ''}"
    + (f" · {sum(q['stations'] for q in circ)} stations" if circ else "") + f" · {', '.join(seqs)}</span>",
    unsafe_allow_html=True)

with preview_box:
    with st.popover("Class preview (every step)", use_container_width=True):
        t, rows = 0, []
        for s in steps:
            rows.append({"Start": mmss(t), "Part": {"demo": "Demo", "warm": "Warm-up", "cool": "Cool-down", "ready": "Get ready",
                                                   "work": "Work", "rest": "Rest", "break": "Break", "amrap": "Timed block"}.get(s["t"], s["t"]),
                         "Where": s.get("label", ""), "Exercise": s["name"] if s["t"] != "rest" else f"Rest → {s.get('next', '')}",
                         "Seconds": s["secs"]})
            t += s["secs"]
        st.dataframe(rows, hide_index=True)
    with st.popover("Exercises and form videos", use_container_width=True):
        uniq = list(dict.fromkeys(p_.strip() for m in moves for p_ in m.split(" / ")))
        for k, e in enumerate(uniq, 1):
            f = form_for(e)
            a1, a2 = st.columns([1, 3])
            if f.get("id"):
                a1.image(imgs(e)[0], width=80)
            a2.markdown(f"**{k}. {e}**  \n[▶ Form video](https://www.youtube.com/results?search_query={quote(f.get('q') or video_q(e))})")
    if p["src"].startswith("http"):
        st.caption(f"Source: [{workout} breakdown]({p['src']}) · timings and exercises vary by studio.")
    elif p["src"]:
        st.caption(p["src"])

# ---- Player (Start, Pause, Skip and Full screen live inside it) ----
render_player(steps, f"{workout} ({division})")

with st.expander("Build your own workout"):
    st.write("Type one exercise per line, set the intervals, and run it in the same player.")
    txt = st.text_area("Exercises (one per line)", "Squat Jumps\nPush-Ups\nMountain Climbers\nLunges\nPlank", height=160)
    a_, b_, c_ = st.columns(3)
    cw = a_.number_input("Work (s)", 5, 600, 40, 5, key="cw2")
    cr = b_.number_input("Rest (s)", 0, 300, 20, 5, key="cr2")
    cl = c_.number_input("Laps", 1, 10, 3, key="cl2")
    mine = [l.strip() for l in txt.splitlines() if l.strip()]
    if mine and st.toggle("Load my workout into a second player", False):
        s2 = build_steps(mine, [(int(cw), int(cr))] * int(cl), [f"Lap {k+1}" for k in range(int(cl))], prep=10)
        st.caption(f"Total time {mmss(sum(s['secs'] for s in s2))}")
        render_player(s2, "Custom workout")
