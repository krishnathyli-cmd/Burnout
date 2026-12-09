import time
import pandas as pd
import streamlit as st

st.set_page_config(page_title="F45 Workout Player", page_icon="🏋️", layout="wide")

# Publicly published examples, not a live or exhaustive official F45 programme.
DATA = {
    "Cardio": {
        "Varsity": {
            "format": "9 stations · 3 people per station",
            "rounds": [(20,10),(20,10),(20,10),(40,20),(60,30)],
            "round_names": ["Lap 1 · Set 1","Lap 1 · Set 2","Lap 1 · Set 3","Lap 2","Lap 3"],
            "source": "https://ectomorphing.com/f45-varsity-workout/",
            "examples": {
                "Published example": ["Kettlebell Swing","10 Speed Squats + 2 Shoot Ups","Step Trainer Plyo Jump Overs","Sled Push","Medicine Ball Shuffle with Rotation","Rowing Machine","Skipping","Box Jumps","10 Mountain Climbers + 6 Opposite Shoulder Touches"]
            }},
        "Triple Threat": {
            "format": "12 stations · progressive interval intensity",
            "rounds": [(20,10),(40,20),(60,30)], "round_names": ["Lap 1","Lap 2","Lap 3"],
            "source": "https://ectomorphing.com/f45-triple-threat-workout/",
            "examples": {
                "Published example": ["Revo Bar Jump Squats","Russian Twists","10 Bicycle Crunches + 10 Mountain Climbers","Sit Down then Box Jumps","Lateral Jumps over Cone","Kettlebell Squat and Pull-Up","Speed Squats + Shoot Ups","Bike Hover","Bench Hops","Deadball Round the World + 2 Jumping Lunges","Bear Crawls","10 Quick Steps + Burpee + Lateral Jump"]
            }},
        "22": {
            "format": "18-station published example",
            "rounds": [(40,15),(40,25)], "round_names": ["Work set","Clean & move"],
            "source": "https://ectomorphing.com/f45-22-workout/",
            "examples": {
                "Published example": ["Ladder Deep Squat Jump In/Outs","Ladder Medicine Ball Lateral Shuffle","10 Dumbbell Punches + 2 Forward Lunges","Dumbbell Maneater","Deadball Combo Curl + Press","Deadball Lateral Movement Power Slam","Suspension Trainer: 2 Jump Squats + 4 Shuffle","Kettlebell Single-Arm Clean from Floor","10 Frog Squats + 2 Inchworms","10 Bicycle Kicks + 2 Hip Thrusters","Kettlebell Single-Arm Swing into High Pulls","Agility Box Midline Taps","Cones Defensive Line Shuffle","Soft Box Explosive Step-Ups","Revo 10 Shuffle + 2 Squat Press","Revo Push Press","Slides Plank Jack","Plyo Lunge"]
            }},
        "Marathon": {
            "format": "3 blocks · station circuit, AMRAP, Tabata finisher",
            "rounds": [(40,15)]*3, "round_names": ["Pod 1 · Lap 1","Pod 1 · Lap 2","Pod 1 · Lap 3"],
            "source": "https://ectomorphing.com/f45-marathon-workout/",
            "examples": {
                "Published sample": ["Battle Ropes (40s)","Burpees (40s)","Rowing Machine (40s)","Jump Lunges (40s)","Bicycle Crunches (40s)","Treadmill Sprint (40s)","AMRAP: Kettlebell Swings (15 reps)","AMRAP: Dumbbell Step-Ups (12/side)","AMRAP: Burpee Broad Jumps (10 reps)","AMRAP: Shuttle Runs (20m x 5)","AMRAP: Plank to Push-Up (10 reps)","Tabata: High-Knee Sprints (20/10 x 8)","Tabata: Mountain Climbers (20/10 x 8)"]
            }}
    },
    "Resistance": {
        "The Piston": {
            "format": "12 stations · 3 laps",
            "rounds": [(35,25),(35,25),(40,20)], "round_names": ["Lap 1","Lap 2","Lap 3"],
            "source": "https://ectomorphing.com/f45-piston-workout/",
            "examples": {
                "Published example": ["Good Mornings","Incline Chest Press","Foot Tap Sit-Ups","TRX Row","Dead Ball Squat","Racked Step-Ups on Soft Box","Row","Side Lunge with Dumbbells","Spider-Man Push-Up","Dumbbell Deadlift Squat","Shoulder Press + Biceps Curl","Russian Twists"]
            }}
    },
    "Hybrid": {
        "SoCal": {
            "format": "12 stations · 2 pods · 3 laps per pod · bodyweight finishers",
            "rounds": [(60,30),(40,20),(20,10)], "round_names": ["Lap 1","Lap 2","Lap 3"],
            "source": "https://ectomorphing.com/f45-socal-workout/",
            "examples": {
                "Example 1": ["3 Single Knees + 1 Sprawl","Dumbbell Hammer Curl + Shoulder Press","Step Trainer Sprawl Lateral Shuffle","Y-bell Double Clean + Squat Outer Grip","Bike Erg Seated","Medicine Ball Shuffle + Squat Jump","Suspension Trainer Close Grip Row + Pulse","5 Deadball Slams + 2 Prisoner Squats","5 Sprawls + 2 Push-Ups","Kettlebell Duck Walk Into Burpee","Agility Box Side Hop Squats","Dumbbell Romanian Deadlift x 2 + Row"],
                "Example 2": ["Explosive Crouch Starts","Dumbbell Alternate Lunge and Overhead Press","Star Jumps + Push-Up + Wide Mountain Climber","Soft Box Step-Up + Reverse Lunge","Bike Seated Sprints","Suspension Trainer Neutral Grip Row","Barbell Romanian Deadlift + Underhand Grip Row","Agility Ladder Deadball In-Out Jumps","Ski Erg Explosive","Sandbag Clean + Burpee","Dumbbell Bench Press 1½ Pulses","Lateral Fast Feet + Ground Touch"]
            },
            "extra": "The published session includes bodyweight circuits after each pod and a 60-second hydration break between pods."
        },
        "Special Ops": {
            "format": "12 stations · 2 pods · 3 laps per pod · 4-minute AMRAP after each pod",
            "rounds": [(20,10),(40,20),(60,30)], "round_names": ["Lap 1","Lap 2","Lap 3"],
            "source": "https://ectomorphing.com/f45-special-ops-workout/",
            "examples": {
                "Published example": ["Yogy Push-Up","10 Frog Squats + 2 Plyo Lunges","Revo Leg Raises","Box Jump + Burpee","Bike Erg Seated","10 Mountain Climbers + 2 Shoot Throughs","Burpee + 180 Jump","Jump Squat","Bicycle Ab Crunch","Dumbbell Renegade Row","Barbell Squat Press","Plate Jackknives","AMRAP: Dumbbell Manmaker","AMRAP: Ski Erg Standing","AMRAP: Bear Crawls Back and Forward"]
            },
            "extra": "4-minute AMRAP after each pod; 60-second water break."
        },
        "Pipeline": {
            "format": "9 stations · 4 laps in the published example",
            "rounds": [(40,20)]*4, "round_names": ["Lap 1","Lap 2","Lap 3","Lap 4"],
            "source": "https://ectomorphing.com/f45-pipeline-workout/",
            "examples": {
                "Published example": ["Balance Trainer Squat Pulse","Inchworm + 2 Sprawls","Cones Triangle Run","Y-bell Single Sprawl Lateral Jump","Russian Twists + Mountain Climbers","Soft Box Glute Kicks","Ski Erg Staggered Stance","Medicine Ball Shuffle + Rotation","Shuttle Run with Mountain Climbers at Each End"]
            }}
    }
}

st.title("🏋️ F45 Workout Library & Player")
st.write("Pick a division, choose a workout and exercise sequence, then run the session with an automatic work/rest timer.")

st.info("These are published workout examples, not a live F45 studio timetable or a complete official archive. Exercise lists and timing can change by studio and programming phase.")

division = st.selectbox("1 · Select division", list(DATA.keys()))
workout_name = st.selectbox("2 · Select workout", list(DATA[division].keys()))
w = DATA[division][workout_name]
example_name = st.selectbox("3 · Select exercise sequence", list(w["examples"].keys()))
exercises = w["examples"][example_name]
default_rounds = w["rounds"]
default_names = w["round_names"]

st.subheader(f"{workout_name} · {division}")
m1,m2,m3 = st.columns(3)
m1.metric("Stations / movements", len(exercises))
m2.metric("Laps / sets", len(default_rounds))
m3.metric("Intervals", f"{default_rounds[0][0]}s work / {default_rounds[0][1]}s rest")
st.caption(w["format"])
if w.get("extra"): st.info(w["extra"])

with st.expander("Review station order"):
    st.dataframe(pd.DataFrame({"Station": range(1,len(exercises)+1),"Exercise":exercises}), hide_index=True, use_container_width=True)

st.divider()
st.subheader("4 · Workout player")
st.caption("The player runs each station in order, changes from work to rest, then advances to the next station and lap.")

with st.expander("Adjust the programme timing", expanded=False):
    use_custom = st.checkbox("Use one custom work/rest interval for all stations")
    if use_custom:
        custom_work = st.number_input("Work seconds", min_value=5, max_value=600, value=40, step=5)
        custom_rest = st.number_input("Rest / transition seconds", min_value=0, max_value=300, value=20, step=5)
        lap_count = st.number_input("Number of laps / sets", min_value=1, max_value=10, value=len(default_rounds))
    else:
        custom_work, custom_rest, lap_count = None, None, len(default_rounds)

# Reset state whenever selected workout or settings change.
session_key = f"{division}|{workout_name}|{example_name}|{use_custom}|{custom_work}|{custom_rest}|{lap_count}"
if st.session_state.get("session_key") != session_key:
    st.session_state.session_key = session_key
    st.session_state.player = {"running":False,"phase":"WORK","lap":0,"station":0,"end":None,"remaining":None,"done":False}

p = st.session_state.player

def interval_duration():
    if use_custom: return int(custom_work if p["phase"] == "WORK" else custom_rest)
    work, rest = default_rounds[p["lap"]]
    return work if p["phase"] == "WORK" else rest

def start():
    p = st.session_state.player
    if p["done"]:
        p.update(running=False,phase="WORK",lap=0,station=0,end=None,remaining=None,done=False)
    if p["remaining"] is None: p["remaining"] = interval_duration()
    p["end"] = time.time() + p["remaining"]
    p["running"] = True

def pause():
    p = st.session_state.player
    if p["running"] and p["end"] is not None:
        p["remaining"] = max(0, int(p["end"] - time.time()))
    p["running"] = False
    p["end"] = None

def advance():
    p = st.session_state.player
    if p["phase"] == "WORK":
        p["phase"] = "REST"
    else:
        p["phase"] = "WORK"
        if p["station"] < len(exercises)-1:
            p["station"] += 1
        else:
            p["station"] = 0
            max_laps = int(lap_count) if use_custom else len(default_rounds)
            if p["lap"] < max_laps-1:
                p["lap"] += 1
            else:
                p.update(done=True,running=False,end=None,remaining=0)
                return
    p["remaining"] = interval_duration()

b1,b2,b3,b4 = st.columns(4)
if b1.button("▶ Start / Resume", type="primary", use_container_width=True): start()
if b2.button("⏸ Pause", use_container_width=True): pause()
if b3.button("↻ Restart", use_container_width=True):
    p.update(running=False,phase="WORK",lap=0,station=0,end=None,remaining=None,done=False)
if b4.button("⏭ Skip interval", use_container_width=True):
    if p["done"]:
        p.update(running=False,phase="WORK",lap=0,station=0,end=None,remaining=None,done=False)
    else:
        advance()
        if p["running"]: p["end"] = time.time() + p["remaining"]

@st.fragment(run_every="1s")
def render_player():
    p = st.session_state.player
    if p["done"]:
        st.success("Workout complete — great work!")
        return
    if p["running"] and p["end"] is not None:
        remaining = max(0, int(p["end"] - time.time()))
        p["remaining"] = remaining
        if remaining <= 0:
            advance()
            p = st.session_state.player
            if p["running"] and not p["done"]:
                p["end"] = time.time() + p["remaining"]
    if p["done"]:
        st.success("Workout complete — great work!")
        return
    current = exercises[p["station"]]
    lap_name = f"Lap {p['lap']+1}" if use_custom else default_names[p["lap"]]
    st.markdown(f"### {lap_name} · Station {p['station']+1} of {len(exercises)}")
    st.markdown(f"## {current}")
    st.markdown(f"### {p['phase']}")
    seconds = p["remaining"] if p["remaining"] is not None else interval_duration()
    mins, secs = divmod(int(seconds),60)
    st.markdown(f"<div style='font-size:clamp(3.5rem,12vw,6rem);font-weight:800;text-align:center;padding:0.6rem;border:2px solid #888;border-radius:18px'>{mins:02d}:{secs:02d}</div>", unsafe_allow_html=True)
    total = len(exercises) * (int(lap_count) if use_custom else len(default_rounds)) * 2
    done = (p["lap"]*len(exercises)+p["station"])*2 + (1 if p["phase"]=="REST" else 0)
    st.progress(min(1,done/max(1,total)))
    st.caption(("Running" if p["running"] else "Paused / ready") + f" · {done} of {total} intervals completed")

render_player()

st.divider()
st.subheader("Workout details")
st.markdown(f"**Published interval format:** {', '.join(f'{name}: {work}s work / {rest}s rest' for name,(work,rest) in zip(default_names,default_rounds))}")
st.markdown(f"**Source:** [{workout_name} workout breakdown]({w['source']})")
st.caption("Timer behaviour: work → rest → next station → next lap. Special blocks such as AMRAP, Tabata and finishers are noted separately and are not yet included in the automatic station timer.")
