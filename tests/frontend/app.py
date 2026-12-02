from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path
import sqlite3
import time
from uuid import uuid4

import streamlit as st
import streamlit.components.v1 as components

from anatomy import MUSCLE_ANATOMY, render_anatomy_svg
from calculators import calculate_bmi, estimate_daily_calories
from api_client import (
    APIClientError,
    API_BASE_URL,
    ask_question,
    get_document_preview,
    get_documents,
    get_health,
    get_video_jobs,
    get_video_limits,
    list_videos,
    create_video_job,
    delete_video,
    refresh_video_job,
    remove_document as delete_indexed_document,
    retry_video_job,
    save_video_job,
    transcribe_audio,
    upload_document,
    upload_video,
)
from catalog import (
    CHALLENGE_OPTIONS,
    EQUIPMENT_GUIDE,
    EXERCISE_CATEGORIES,
    EXERCISE_LIBRARY,
    MOTIVATIONAL_QUOTES,
    WORKOUT_GOALS,
)
from local_store import (
    add_journal_entry,
    add_body_measurement,
    add_meal_entry,
    add_water_glasses,
    add_workout_log,
    clear_progress,
    complete_challenge_day,
    delete_journal_entry,
    get_challenge_dates,
    get_daily_macros,
    get_setting,
    get_water_glasses,
    get_workout_minutes_by_day,
    get_workout_streak,
    get_workout_totals,
    get_total_workout_count,
    init_store,
    list_body_measurements,
    list_favorites,
    list_journal_entries,
    list_meal_entries,
    list_workout_logs,
    set_setting,
    set_water_glasses,
    toggle_favorite,
)

st.set_page_config(
    page_title="FitZyra | Your AI Fitness Companion",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

ZYRA_VOICE_COMPONENT = components.declare_component(
    "zyra_voice",
    path=str(Path(__file__).parent / "zyra_voice_component"),
)
FORM_ANALYZER_COMPONENT = components.declare_component(
    "zyra_form_analyzer",
    path=str(Path(__file__).parent / "form_analyzer"),
)

PAGES = [
    "Home",
    "Dashboard",
    "Zyra AI",
    "AI Video Studio",
    "My Fitness Videos",
    "Workout Planner",
    "Live Workout",
    "Exercise Library",
    "Beginner Plans",
    "Muscle Map",
    "Form Analyzer",
    "Nutrition",
    "Equipment Guide",
    "Recovery",
    "Fitness Challenges",
    "Fitness Journal",
    "AI Documents",
    "Warm-up",
    "Cool-down & Stretching",
    "Chat History",
    "Safety",
    "Settings",
]
PAGE_ALIASES = {
    "AI Coach – Zyra": "Zyra AI",
    "AI Chat": "Zyra AI",
    "Workouts": "Exercise Library",
    "Equipment": "Equipment Guide",
    "Challenges": "Fitness Challenges",
    "Documents": "AI Documents",
    "Stretching": "Cool-down & Stretching",
    "Video Studio": "AI Video Studio",
    "Fitness Video Library": "My Fitness Videos",
}
SUGGESTED_QUESTIONS = [
    "How to do squats?",
    "How do I start exercising?",
    "Give me a beginner workout.",
    "How to improve my posture?",
]
EXERCISES = [
    {
        "icon": "🦵",
        "name": "Squats",
        "description": "A bodyweight lower-body movement that practices sitting down and standing up with control.",
        "targets": "Quadriceps, glutes and other leg muscles.",
        "benefits": "Practice everyday leg strength and controlled movement.",
        "duration": "About 5–8 minutes",
        "dose": "Start with 1–2 sets of 8–10 comfortable repetitions. Rest between sets.",
        "steps": [
            "Stand with feet about shoulder-width apart and toes turned out slightly if comfortable.",
            "Brace gently and move your hips back as you bend your knees.",
            "Lower only as far as you can while staying balanced and comfortable.",
            "Press through your feet to return to standing.",
        ],
        "mistakes": "Letting the knees collapse inward, rushing, or lowering farther than your comfortable range.",
        "safety": "Use a chair behind you as a guide or hold a stable support. Stop if you feel pain.",
    },
    {
        "icon": "💪",
        "name": "Push-ups",
        "description": "A pushing exercise. A wall or sturdy counter variation makes it easier to begin.",
        "targets": "Chest, shoulders and triceps.",
        "benefits": "Build pushing strength with an adjustable wall or counter version.",
        "duration": "About 5–8 minutes",
        "dose": "Start with 1–2 sets of 6–10 wall or counter push-ups.",
        "steps": [
            "Place your hands on a wall or sturdy raised surface, a little wider than shoulder-width.",
            "Step back and keep your body in a comfortable straight line.",
            "Bend your elbows and bring your chest toward your hands.",
            "Press the surface away to return to the start.",
        ],
        "mistakes": "Letting the hips sag, shrugging the shoulders, or choosing a surface that is not stable.",
        "safety": "Use a fixed surface and shorten the range or move closer to the wall if needed.",
    },
    {
        "icon": "🚶",
        "name": "Lunges",
        "description": "A step-and-lower movement for practicing leg strength and balance.",
        "targets": "Quadriceps and glutes.",
        "benefits": "Practice comfortable single-leg movement and balance.",
        "duration": "About 5–8 minutes",
        "dose": "Start with 1 set of 5–6 small, supported repetitions per side.",
        "steps": [
            "Stand next to a stable support and hold it lightly for balance.",
            "Take a small step forward while keeping both feet pointing comfortably ahead.",
            "Bend both knees a little, only within a comfortable range.",
            "Push back to the starting position and switch sides.",
        ],
        "mistakes": "Taking too large a step, losing balance, or forcing a deep bend.",
        "safety": "Keep the movement shallow at first and use support. Skip it if it causes pain or feels unstable.",
    },
    {
        "icon": "🌿",
        "name": "Plank",
        "description": "A steady core exercise with beginner options at a wall, counter or knees.",
        "targets": "Core and shoulder stabilizing muscles.",
        "benefits": "Practice steady trunk support while breathing normally.",
        "duration": "About 3–5 minutes",
        "dose": "Try 2 holds of 10–20 seconds at a wall or counter. Rest between holds.",
        "steps": [
            "Place your hands or forearms on a wall, counter or floor.",
            "Step back only as far as you can while keeping a comfortable straight line.",
            "Gently brace your middle and keep breathing normally.",
            "End the hold before your position becomes uncomfortable.",
        ],
        "mistakes": "Holding your breath, letting your lower back sag, or trying to hold for too long.",
        "safety": "Raise your hands to make it easier. Stop if you feel pain or cannot maintain a comfortable position.",
    },
    {
        "icon": "🌉",
        "name": "Glute bridge",
        "description": "A floor-based hip lift performed while lying on your back.",
        "targets": "Glutes and the back of the thighs.",
        "benefits": "Practice controlled hip movement and glute engagement.",
        "duration": "About 4–6 minutes",
        "dose": "Start with 1–2 sets of 8–10 slow repetitions.",
        "steps": [
            "Lie on your back with knees bent and feet resting on the floor.",
            "Keep your arms relaxed and gently brace your middle.",
            "Press through your feet and lift your hips a comfortable distance.",
            "Pause briefly, then lower your hips slowly.",
        ],
        "mistakes": "Arching the lower back, pushing through the neck, or lifting higher than feels comfortable.",
        "safety": "Move smoothly and keep your head and shoulders relaxed on the floor. Stop if you feel pain.",
    },
    {
        "icon": "✨",
        "name": "Jumping jacks",
        "description": "A rhythmic full-body movement with a low-impact step-jack option.",
        "targets": "Legs, shoulders and cardiovascular fitness.",
        "benefits": "Raise activity gently with a no-jump step option.",
        "duration": "About 3–5 minutes",
        "dose": "Try 2 rounds of 15–20 seconds at an easy pace, with rest between rounds.",
        "steps": [
            "Stand tall with feet together and arms relaxed.",
            "Step one foot out to the side while lifting your arms comfortably.",
            "Step back to the middle and lower your arms.",
            "Alternate sides at a steady pace. Add a small hop only if comfortable.",
        ],
        "mistakes": "Landing heavily, moving too quickly, or reaching overhead beyond a comfortable range.",
        "safety": "Use the no-jump step version on a clear, non-slip surface. Stop for pain, dizziness or unusual discomfort.",
    },
]

STRETCHES = [
    {
        "name": "Calf stretch",
        "how": "Face a wall for support. Step one foot back, keep that heel comfortably down, and lean forward slightly.",
        "duration": "Hold gently for 15–20 seconds per side.",
    },
    {
        "name": "Seated hamstring stretch",
        "how": "Sit near the front of a chair. Extend one leg with a soft knee and hinge forward slightly from your hips.",
        "duration": "Hold gently for 15–20 seconds per side.",
    },
    {
        "name": "Standing quadriceps stretch",
        "how": "Hold a stable support. Bend one knee and bring the heel back only as far as comfortable; use a strap if helpful.",
        "duration": "Hold gently for 15–20 seconds per side.",
    },
    {
        "name": "Chest opener",
        "how": "Stand tall, place your hands lightly behind your hips, and let your chest open without forcing your shoulders.",
        "duration": "Hold gently for 15–20 seconds.",
    },
    {
        "name": "Seated figure-four stretch",
        "how": "Sit on a stable chair. Rest one ankle over the opposite shin and lean forward slightly while keeping your back relaxed.",
        "duration": "Hold gently for 15–20 seconds per side.",
    },
]

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
    :root {
        --green: #168253;
        --green-dark: #103b2a;
        --green-light: #e8f6ed;
        --ink: #16271e;
        --muted: #6d7f73;
    }
    html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
    .stApp { background: #f6faf7; color: var(--ink); }
    [data-testid="stHeader"] { background: rgba(246,250,247,.92); }
    [data-testid="stSidebar"] { background: #103b2a; }
    [data-testid="stSidebar"] * { color: #f3fbf5; }
    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        padding: .48rem .68rem; border-radius: 10px;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
        background: rgba(255,255,255,.09);
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #d7e9dd; }
    h1, h2, h3 { font-family: 'Manrope', sans-serif; letter-spacing: -.035em; }
    .brand-mark {
        display: inline-flex; align-items: center; gap: .55rem;
        font: 800 1.3rem 'Manrope', sans-serif; letter-spacing: -.04em;
        color: #fff; margin: .25rem 0 .1rem;
    }
    .sidebar-note { color: #c4d9cc; font-size: .88rem; margin-bottom: 1.1rem; }
    .hero {
        position: relative; overflow: hidden; border-radius: 25px;
        padding: clamp(1.7rem, 5vw, 3.5rem); margin: .35rem 0 1.6rem;
        color: white; background: linear-gradient(118deg, #103b2a 4%, #168253 68%, #55bd83);
        box-shadow: 0 18px 38px rgba(24,118,77,.16);
    }
    .hero:after {
        content: '✳'; position: absolute; right: 7%; top: -34%;
        font-size: clamp(10rem, 24vw, 20rem); line-height: 1; opacity: .08;
    }
    .hero-eyebrow { color: #c6ecd5; text-transform: uppercase; letter-spacing: .16em;
        font-size: .76rem; font-weight: 700; }
    .hero h1 { color: white; font-size: clamp(2.2rem, 5vw, 4rem); line-height: 1.08;
        max-width: 720px; margin: .65rem 0 .75rem; }
    .hero p { color: #e0f3e7; font-size: clamp(1rem, 2vw, 1.2rem); max-width: 620px; }
    .section-kicker { color: var(--green); text-transform: uppercase; letter-spacing: .13em;
        font-size: .74rem; font-weight: 700; margin-bottom: .25rem; }
    .feature-card, .info-card {
        background: #fff; border: 1px solid #e6eee8; border-radius: 18px;
        padding: 1.15rem; min-height: 145px; height: 100%;
        box-shadow: 0 5px 18px rgba(24,54,38,.035);
        transition: transform .18s ease, box-shadow .18s ease;
    }
    .feature-card:hover, .info-card:hover { transform: translateY(-2px); box-shadow: 0 10px 24px rgba(24,54,38,.08); }
    .feature-icon { font-size: 1.65rem; }
    .feature-card h3, .info-card h3 {
        font-size: 1.08rem; margin: .55rem 0 .32rem; color: var(--ink);
    }
    .feature-card p, .info-card p {
        color: var(--muted); line-height: 1.55; margin: 0; font-size: .93rem;
    }
    .tag {
        display: inline-block; border-radius: 99px; padding: .28rem .65rem;
        background: var(--green-light); color: var(--green); font-size: .75rem; font-weight: 700;
    }
    .soft-panel {
        background: #edf6f0; border: 1px solid #dcece1; border-radius: 16px;
        padding: 1rem 1.1rem; color: #315440; line-height: 1.6;
    }
    .source-card {
        border-left: 3px solid #18764d; background: #f0f7f2;
        padding: .65rem .8rem; margin: .4rem 0; border-radius: 0 9px 9px 0;
        color: #53645a; font-size: .88rem; line-height: 1.5;
    }
    .demo-badge {
        display: inline-block; padding: .25rem .55rem; background: #eff5f1;
        color: #54705e; border-radius: 99px; font-size: .76rem; font-weight: 600;
    }
    [data-testid="stChatMessage"] {
        border: 1px solid #e5eee7; border-radius: 17px; padding: .45rem .8rem;
        background: #fff; box-shadow: 0 4px 15px rgba(24,54,38,.035);
    }
    div.stButton > button {
        border-radius: 11px; font-weight: 600; transition: .18s ease;
        border-color: #d9e7dd;
    }
    div.stButton > button[kind="primary"] {
        background: #18764d; border-color: #18764d; color: white;
    }
    div.stButton > button:hover { border-color: #18764d; color: #18764d; }
    div.stButton > button[kind="primary"]:hover { background: #125d3c; color: white; }
    [data-testid="stFileUploader"] {
        background: #fff; border: 1px dashed #b8d5c1; border-radius: 16px; padding: .7rem;
    }
    .zyra-welcome {
        display: flex; align-items: center; gap: 1.4rem; margin: .6rem 0 1.5rem;
        padding: 1.25rem 1.5rem; border: 1px solid #dcece1; border-radius: 20px;
        background: linear-gradient(110deg, #fff 0%, #eff9f2 100%);
        box-shadow: 0 8px 26px rgba(24,54,38,.045);
    }
    .home-orb {
        position: relative; flex: 0 0 74px; width: 74px; height: 74px; border-radius: 50%;
        background: radial-gradient(circle at 30% 25%, #dcffe8, #67d895 30%, #168253 74%, #103b2a);
        box-shadow: 0 0 0 9px rgba(38,161,96,.08), 0 10px 26px rgba(29,151,92,.24);
        animation: zyra-glow 2.8s ease-in-out infinite;
    }
    .home-orb:after {
        content: ''; position: absolute; inset: -10px; border: 1px solid rgba(31,143,88,.22);
        border-radius: 50%; animation: zyra-ring 2.8s ease-out infinite;
    }
    .zyra-welcome h3 { margin: 0 0 .3rem; font: 800 1.2rem 'Manrope', sans-serif; }
    .zyra-welcome p { margin: 0; color: var(--muted); line-height: 1.5; }
    .exercise-visual {
        display: flex; align-items: center; gap: .9rem; min-height: 92px;
        padding: 1rem; margin-bottom: .8rem; border-radius: 15px;
        background: radial-gradient(circle at 83% 18%, #d7f3df 0 12%, transparent 13%),
                    linear-gradient(120deg, #eaf7ee, #dcefe2);
    }
    .exercise-visual-icon {
        width: 54px; height: 54px; display: grid; place-items: center; flex: 0 0 54px;
        border-radius: 16px; background: rgba(255,255,255,.82); font-size: 1.8rem;
        box-shadow: 0 5px 14px rgba(24,54,38,.06);
    }
    .exercise-visual strong { display: block; color: #214f36; }
    .exercise-visual small { color: #708377; font-size: .78rem; }
    .plan-card {
        height: 100%; padding: 1.25rem; border: 1px solid #e3eee6; border-radius: 18px;
        background: linear-gradient(145deg, #fff, #f3faf5);
        box-shadow: 0 8px 24px rgba(24,54,38,.045);
    }
    .plan-card h3 { margin: .65rem 0 .4rem; font-size: 1.15rem; }
    .plan-card p { color: var(--muted); line-height: 1.55; }
    @keyframes zyra-glow { 50% { transform: scale(1.035); box-shadow: 0 0 0 13px rgba(38,161,96,.07), 0 12px 30px rgba(29,151,92,.32); } }
    @keyframes zyra-ring { 0% { transform: scale(.85); opacity: .8; } 100% { transform: scale(1.25); opacity: 0; } }
    @media (max-width: 700px) {
        .hero { border-radius: 18px; }
        .feature-card, .info-card { min-height: auto; }
        .zyra-welcome { align-items: flex-start; padding: 1rem; }
        .home-orb { flex-basis: 58px; width: 58px; height: 58px; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Space+Grotesk:wght@500;600;700&display=swap');
    :root {
        --green: #5de6c3;
        --green-dark: #080b16;
        --green-light: #171b30;
        --ink: #f5f6ff;
        --muted: #a7aec4;
        --violet: #8b5cf6;
        --blue: #4e83ff;
        --cyan: #55e8c3;
        --pink: #f472b6;
    }
    html, body, [class*="css"] { font-family: Inter, 'Segoe UI', sans-serif; }
    .stApp, [data-testid="stAppViewContainer"] {
        color: var(--ink) !important;
        background:
            radial-gradient(ellipse at 8% 0%, rgba(108,69,219,.18), transparent 38%),
            radial-gradient(ellipse at 94% 28%, rgba(47,111,205,.14), transparent 36%),
            #080b16 !important;
    }
    [data-testid="stHeader"] { background: rgba(8,11,22,.78) !important; backdrop-filter: blur(18px); }
    [data-testid="stAppViewContainer"] > .main .block-container {
        max-width: 1480px; padding: 2.2rem clamp(1rem, 3.5vw, 3.5rem) 4rem;
        animation: page-enter .28s ease-out both;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg,#101126 0%,#11162b 56%,#0b1020 100%) !important;
        border-right: 1px solid rgba(151,133,229,.2); box-shadow: 12px 0 42px rgba(0,0,0,.24);
    }
    [data-testid="stSidebar"] * { color: #e8e7f2; }
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] {
        display: flex; flex-direction: column; flex-wrap: nowrap; align-items: stretch;
        width: 100%; height: auto; max-height: calc(100vh - 270px);
        overflow-x: hidden; overflow-y: auto; gap: .16rem;
        scrollbar-color: #5c5490 transparent; scrollbar-width: thin;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] > div {
        flex: 0 0 auto; width: 100%;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        padding: .46rem .65rem; border: 1px solid transparent; border-radius: 11px;
        transition: background .18s ease, border-color .18s ease;
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
        background: rgba(111,91,220,.16); border-color: rgba(167,139,250,.24);
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
        background: linear-gradient(100deg,rgba(139,92,246,.3),rgba(62,125,255,.16));
        border-color: rgba(167,139,250,.38); box-shadow: inset 3px 0 #b59aff, 0 6px 20px rgba(81,66,170,.13);
    }
    [data-testid="stSidebar"] [data-testid="stRadio"] input { accent-color: #a78bfa; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #a5a4b8; }
    h1, h2, h3, h4 { color: #f6f5fb; font-family: 'Space Grotesk', Inter, sans-serif; letter-spacing: -.035em; }
    [data-testid="stMarkdownContainer"] p, [data-testid="stCaptionContainer"] { color: #b0afbf; }
    .brand-mark { color: #fff; font: 800 1.34rem 'Space Grotesk',sans-serif; letter-spacing: -.05em; }
    .sidebar-note { color: #a8a6bb; }
    .hero {
        min-height: min(69vh, 640px); display: flex; flex-direction: column; justify-content: center;
        padding: clamp(2rem,7vw,5.5rem); border: 1px solid rgba(168,139,250,.4);
        background-image:
          linear-gradient(108deg,rgba(8,10,23,.9) 0%,rgba(17,15,43,.7) 48%,rgba(13,31,53,.34) 100%),
          url('https://images.unsplash.com/photo-1534438327276-14e5300c3a48?auto=format&fit=crop&w=2000&q=85') !important;
        background-color: #11142a !important; background-size: cover !important; background-position: center !important;
        border-radius: 28px;
        box-shadow: 0 26px 78px rgba(0,0,0,.44), 0 0 50px rgba(92,68,202,.13), inset 0 0 90px rgba(72,113,255,.08);
    }
    .hero-eyebrow { color: #c6b7ff; }
    .hero h1 { max-width: 860px; font-size: clamp(3rem,8vw,6.6rem); text-transform: uppercase; letter-spacing: -.075em; }
    .hero p { color: #e0def0; }
    .section-kicker { color: #8be8d5; letter-spacing: .18em; }
    [data-testid="stMarkdownContainer"] a { color: #9cbdff; }
    [data-testid="stWidgetLabel"] p { color: #d2d3e4; font-weight: 600; }
    .feature-card, .info-card, .plan-card, .zyra-welcome, .soft-panel {
        color: #f4f5ff !important;
        background: linear-gradient(145deg,rgba(25,27,49,.86),rgba(15,24,41,.82)) !important;
        border: 1px solid rgba(143,130,219,.28) !important;
        box-shadow: 0 16px 42px rgba(0,0,0,.25), inset 0 1px rgba(255,255,255,.045) !important;
        backdrop-filter: blur(16px);
        transition: transform .2s ease, border-color .2s ease, box-shadow .2s ease;
    }
    .feature-card:hover, .info-card:hover, .plan-card:hover {
        transform: translateY(-3px); border-color: rgba(113,151,255,.48) !important;
        box-shadow: 0 20px 46px rgba(0,0,0,.3), 0 0 28px rgba(117,91,237,.12) !important;
    }
    .feature-card h3, .info-card h3, .zyra-welcome h3 { color: #f6f5fb !important; }
    .feature-card p, .info-card p, .zyra-welcome p, .plan-card p { color: #b6bad0 !important; }
    .tag, .demo-badge { color: #a8f3df !important; background: rgba(71,193,168,.12) !important; border: 1px solid rgba(99,228,198,.22); }
    .source-card { color: #d0d1e4 !important; border-color: #68e5cf; background: rgba(26,35,55,.82) !important; }
    .dashboard-card, .glass-card { transition: transform .2s ease, border-color .2s ease, box-shadow .2s ease; }
    .dashboard-card:hover, .glass-card:hover {
        transform: translateY(-3px); border-color: rgba(117,151,255,.48);
        box-shadow: 0 20px 46px rgba(0,0,0,.32), 0 0 28px rgba(83,116,255,.1);
    }
    [data-testid="stChatMessage"] {
        color: #f4f5ff; border: 1px solid rgba(139,130,205,.27);
        border-radius: 18px; background: linear-gradient(135deg,rgba(24,25,45,.94),rgba(15,22,38,.92));
        box-shadow: 0 12px 30px rgba(0,0,0,.18);
    }
    [data-testid="stChatMessage"] p { color: #eeeef5; }
    [data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
    [data-testid="stNumberInput"] input, [data-testid="stSelectbox"] [role="combobox"] {
        color: #f5f6ff !important; background: rgba(17,20,36,.94) !important; border-color: #3b3d5d !important;
        border-radius: 12px !important; transition: border-color .18s ease, box-shadow .18s ease;
    }
    [data-testid="stTextInput"] input:focus, [data-testid="stTextArea"] textarea:focus,
    [data-testid="stNumberInput"] input:focus, [data-testid="stSelectbox"] [role="combobox"]:focus,
    .st-key-zyra_message_input input {
        border-color: #9c83ff !important; box-shadow: 0 0 0 3px rgba(139,92,246,.16) !important;
    }
    [data-testid="stFileUploader"], [data-testid="stForm"] {
        background: rgba(16,19,34,.76); border: 1px solid rgba(103,108,151,.34); border-radius: 18px;
    }
    [data-testid="stMetric"] {
        padding: 1rem; border: 1px solid rgba(130,129,190,.28); border-radius: 18px;
        background: linear-gradient(145deg,rgba(26,27,49,.9),rgba(16,22,38,.9));
        box-shadow: 0 12px 32px rgba(0,0,0,.18);
    }
    [data-testid="stMetricValue"] { color: #8cebd7; }
    [data-testid="stProgressBar"] > div > div { background: linear-gradient(90deg,#9a71ff,#527fff,#55e8c3) !important; }
    div.stButton > button {
        min-height: 2.7rem; color: #f2f2fd; background: linear-gradient(135deg,#191a30,#121b2d);
        border: 1px solid rgba(140,132,195,.34); border-radius: 13px; font-weight: 700;
        transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease;
    }
    div.stButton > button:hover {
        color: white; border-color: rgba(166,145,255,.72); box-shadow: 0 8px 24px rgba(92,69,197,.2);
        transform: translateY(-1px);
    }
    div.stButton > button[kind="primary"] {
        color: #fff; border-color: rgba(171,143,255,.78);
        background: linear-gradient(105deg,#7b4ee8 0%,#575de8 58%,#3479d7 100%);
        box-shadow: 0 8px 24px rgba(102,74,218,.22);
    }
    div.stButton > button[kind="primary"]:hover {
        color: white; background: linear-gradient(105deg,#9368ff,#6778ff,#4195e8);
        box-shadow: 0 10px 28px rgba(94,103,236,.28);
    }
    div.stButton > button:focus-visible { outline: 2px solid #8cebd7; outline-offset: 2px; }
    .zyra-welcome {
        background: linear-gradient(115deg,rgba(35,28,66,.88),rgba(19,38,59,.84)) !important;
        border-color: rgba(148,130,229,.34) !important;
    }
    .home-orb {
        background: radial-gradient(circle at 30% 25%,#f1e9ff,#a78bfa 30%,#4775ff 68%,#11172d);
        box-shadow: 0 0 42px rgba(139,92,246,.52),0 0 90px rgba(77,147,255,.2);
    }
    .home-orb:after { border-color: rgba(91,221,207,.58); }
    .exercise-visual { background: linear-gradient(120deg,rgba(34,30,58,.9),rgba(19,39,58,.9)) !important; border: 1px solid #393958; }
    .exercise-visual-icon { color: #93e8da; background: #202238; }
    .exercise-visual strong { color: #f4f4ff; }
    .exercise-visual small { color: #b6bad0; }
    .plan-card h3 { color: #f3f2f8; }
    .dashboard-card, .glass-card {
        padding: 1.2rem; border: 1px solid rgba(139,132,207,.28); border-radius: 20px;
        background: linear-gradient(145deg,rgba(27,28,51,.88),rgba(15,23,39,.88));
        box-shadow: 0 14px 36px rgba(0,0,0,.24), inset 0 1px rgba(255,255,255,.035);
        backdrop-filter: blur(14px);
    }
    .exercise-image {
        min-height: 190px; display: flex; align-items: flex-end; padding: 1.1rem;
        border: 1px solid rgba(153,142,220,.28); border-radius: 18px;
        background-position: center; background-size: cover; background-color: #191b30;
        box-shadow: inset 0 -95px 65px -56px rgba(0,0,0,.94), 0 10px 28px rgba(0,0,0,.2);
        transition: transform .2s ease, border-color .2s ease;
    }
    .exercise-image:hover { transform: translateY(-2px); border-color: rgba(112,155,255,.56); }
    .exercise-image strong { color: #fff; font-size: 1.1rem; text-shadow: 0 2px 9px #000; }
    .neon-number {
        color: #8cebd7; font: 750 2.1rem 'Space Grotesk',sans-serif;
        text-shadow: 0 0 24px rgba(89,226,196,.16); animation: statistic-pop .42s ease-out both;
    }
    .badge-pill { display: inline-block; margin: .2rem; padding: .35rem .7rem; color: #d7d1ff; background: rgba(139,92,246,.17); border: 1px solid rgba(167,139,250,.3); border-radius: 99px; font-size: .78rem; }
    .muscle-map { width: 100%; max-height: 470px; border: 1px solid #393958; border-radius: 20px; background: radial-gradient(circle at 50% 40%,#24203d,#101525); }
    .muscle-map .shape { fill: #38354a; stroke: #8a84a1; stroke-width: 2; }
    .muscle-map .target { fill: #b298ff; filter: drop-shadow(0 0 10px #8f70ff); }
    .anatomy-svg {
        display: block; width: 100%; max-height: 650px; margin: .5rem auto;
        border: 1px solid rgba(139,132,207,.32); border-radius: 22px;
        background: radial-gradient(ellipse at 50% 34%,rgba(81,77,144,.2),transparent 58%),#0e1424;
        box-shadow: 0 18px 46px rgba(0,0,0,.24),inset 0 1px rgba(255,255,255,.035);
    }
    .anatomy-tier { height: 100%; min-height: 190px; }
    .anatomy-tier h3 { font-size: 1.02rem; }
    .next-exercise-card { border-color: rgba(99,228,198,.34); }
    .timer-display { color: #a2f5df; font: 750 clamp(3rem,10vw,6rem) 'Space Grotesk',sans-serif; text-align: center; letter-spacing: -.06em; text-shadow: 0 0 32px rgba(77,225,210,.3); }
    .progress-circle {
        width: 126px; height: 126px; display: grid; place-items: center; margin: .4rem auto 1rem;
        border-radius: 50%; background: conic-gradient(from -90deg,#a078ff 0deg,#52e1c4 var(--progress),#292a45 var(--progress));
        box-shadow: 0 0 32px rgba(115,91,235,.26);
    }
    .progress-circle:before { content: ''; grid-area: 1 / 1; width: 96px; height: 96px; border-radius: 50%; background: #15182a; }
    .progress-circle span { grid-area: 1 / 1; z-index: 1; color: #a2f5df; font: 750 1.4rem 'Space Grotesk',sans-serif; }
    @keyframes neon-pulse { 50% { box-shadow: 0 0 35px rgba(139,92,246,.3), inset 0 0 25px rgba(77,225,210,.08); } }
    @keyframes page-enter { from { opacity: .78; transform: translateY(4px); } to { opacity: 1; transform: none; } }
    @keyframes statistic-pop { from { opacity: .65; transform: translateY(5px) scale(.98); } to { opacity: 1; transform: none; } }
    [data-testid="stProgressBar"] > div > div { transition: width .55s cubic-bezier(.2,.8,.2,1); }
    @media (max-width: 700px) {
        .hero { min-height: 440px; padding: 1.5rem; border-radius: 20px; }
        .hero h1 { font-size: clamp(2.7rem,15vw,4.4rem); }
        .feature-card, .info-card { min-height: auto; }
        .zyra-welcome { align-items: flex-start; padding: 1rem; }
        .home-orb { flex-basis: 58px; width: 58px; height: 58px; }
        [data-testid="stAppViewContainer"] > .main .block-container { padding: 1rem .85rem 2rem; }
        [data-testid="stChatMessage"] { padding: .35rem .55rem; }
        .exercise-image { min-height: 165px; }
    }
    @media (max-width: 520px) {
        .hero { min-height: 390px; padding: 1.25rem; }
        .hero h1 { font-size: clamp(2.45rem,14vw,3.8rem); }
        .dashboard-card, .glass-card { padding: 1rem; }
        .zyra-welcome { gap: .9rem; }
    }
    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after { animation-duration: .01ms !important; animation-iteration-count: 1 !important; scroll-behavior: auto !important; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


FITNESS_THEMES = {
    "Black & Gold": {
        "background": "#0b0b0e",
        "surface": "#161519",
        "sidebar": "#111114",
        "accent": "#f0c45e",
        "accent_alt": "#d99b2b",
        "glow_a": "rgba(224, 169, 57, .15)",
        "glow_b": "rgba(111, 77, 29, .12)",
        "voice_glow": "rgba(224, 169, 57, .40)",
        "border": "rgba(226, 183, 91, .30)",
    },
    "Navy & Electric Blue": {
        "background": "#07101d",
        "surface": "#101a2b",
        "sidebar": "#0b1423",
        "accent": "#69c9ff",
        "accent_alt": "#377dff",
        "glow_a": "rgba(51, 125, 255, .18)",
        "glow_b": "rgba(45, 196, 209, .10)",
        "voice_glow": "rgba(51, 125, 255, .42)",
        "border": "rgba(93, 177, 255, .30)",
    },
}


def current_fitness_theme() -> dict[str, str]:
    name = get_setting("fitness_theme", "Black & Gold")
    return FITNESS_THEMES.get(name, FITNESS_THEMES["Black & Gold"])


def apply_fitness_theme() -> None:
    theme = current_fitness_theme()
    st.markdown(
        f"""
        <style>
        :root {{
          --theme-bg: {theme['background']};
          --theme-surface: {theme['surface']};
          --theme-accent: {theme['accent']};
          --theme-accent-alt: {theme['accent_alt']};
          --theme-border: {theme['border']};
        }}
        .stApp, [data-testid="stAppViewContainer"] {{
          background:
            radial-gradient(ellipse at 8% 0%, {theme['glow_a']}, transparent 38%),
            radial-gradient(ellipse at 94% 28%, {theme['glow_b']}, transparent 36%),
            {theme['background']} !important;
        }}
        [data-testid="stHeader"] {{ background: {theme['background']}cc !important; }}
        [data-testid="stSidebar"] {{
          background: linear-gradient(180deg, {theme['sidebar']}, {theme['surface']} 58%, {theme['background']}) !important;
          border-right-color: {theme['border']} !important;
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {{
          background: linear-gradient(100deg, {theme['glow_a']}, {theme['glow_b']}) !important;
          border-color: {theme['border']} !important;
          box-shadow: inset 3px 0 {theme['accent']}, 0 6px 20px {theme['glow_a']} !important;
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] input {{ accent-color: {theme['accent']}; }}
        .section-kicker, .neon-number, [data-testid="stMetricValue"],
        .timer-display, .progress-circle span {{ color: {theme['accent']} !important; }}
        [data-testid="stMetric"] {{
          border-color: {theme['border']} !important;
          background: linear-gradient(145deg, {theme['surface']}, {theme['background']}) !important;
        }}
        .feature-card, .info-card, .plan-card, .zyra-welcome, .soft-panel,
        .dashboard-card, .glass-card {{
          background: linear-gradient(145deg, {theme['surface']}f2, {theme['background']}ed) !important;
          border-color: {theme['border']} !important;
        }}
        .tag, .demo-badge, .badge-pill {{
          color: {theme['accent']} !important;
          background: {theme['glow_a']} !important;
          border-color: {theme['border']} !important;
        }}
        .source-card {{ border-color: {theme['accent']} !important; }}
        .home-orb {{
          background: radial-gradient(circle at 30% 25%, #fff8df, {theme['accent']} 34%, {theme['accent_alt']} 72%, {theme['background']}) !important;
          box-shadow: 0 0 42px {theme['voice_glow']}, 0 0 90px {theme['glow_b']} !important;
        }}
        .home-orb::after {{ border-color: {theme['border']} !important; }}
        .zyra-welcome {{ border-color: {theme['border']} !important; }}
        .hero {{
          border-color: {theme['border']} !important;
          background-image:
            linear-gradient(108deg, {theme['background']}eb 0%, {theme['surface']}c7 48%, {theme['background']}54 100%),
            url('https://images.unsplash.com/photo-1534438327276-14e5300c3a48?auto=format&fit=crop&w=2000&q=85') !important;
          box-shadow: 0 26px 78px rgba(0,0,0,.44), 0 0 50px {theme['glow_a']} !important;
        }}
        [data-testid="stMarkdownContainer"] a {{ color: {theme['accent']} !important; }}
        [data-testid="stTextInput"] input:focus, [data-testid="stTextArea"] textarea:focus,
        [data-testid="stNumberInput"] input:focus,
        [data-testid="stSelectbox"] [role="combobox"]:focus {{
          border-color: {theme['accent']} !important;
          box-shadow: 0 0 0 3px {theme['glow_a']} !important;
        }}
        div.stButton > button[kind="primary"] {{
          border-color: {theme['accent']} !important;
          background: linear-gradient(105deg, {theme['accent_alt']}, {theme['accent']}) !important;
          color: {theme['background']} !important;
        }}
        [data-testid="stProgressBar"] > div > div {{
          background: linear-gradient(90deg, {theme['accent_alt']}, {theme['accent']}) !important;
        }}
        .muscle-map .target {{ fill: {theme['accent']} !important; }}
        .anatomy-svg {{ border-color: {theme['border']} !important; }}
        @media (prefers-reduced-motion: reduce) {{
          *, *::before, *::after {{ animation-duration: .01ms !important; transition-duration: .01ms !important; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _init_session_state() -> None:
    st.session_state.setdefault("current_page", "Home")
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("recent_questions", [])
    st.session_state.setdefault("pending_question", None)
    st.session_state.setdefault("pending_chat_mode", "coach")
    st.session_state.setdefault("chat_mode", "coach")
    st.session_state.setdefault("fitness_goal", "Build a movement habit")
    st.session_state.setdefault(
        "home_goal", get_setting("fitness_goal", "General fitness")
    )
    st.session_state.setdefault("voice_supported", None)
    st.session_state.setdefault("voice_fallback_enabled", False)
    st.session_state.setdefault("voice_error", None)
    st.session_state.setdefault("voice_muted", False)
    st.session_state.setdefault(
        "speak_responses", get_setting("speak_responses", "true").lower() == "true"
    )
    st.session_state.setdefault("voice_language", "en-IN")
    st.session_state.setdefault("voice_reply_id", None)
    st.session_state.setdefault("voice_replay_id", 0)
    st.session_state.setdefault("last_voice_event_id", None)
    st.session_state.setdefault("audio_uploader_version", 0)
    st.session_state.setdefault("document_notice", None)
    st.session_state.setdefault("document_uploader_version", 0)
    st.session_state.setdefault("generated_plan", [])
    st.session_state.setdefault("plan_build_warning", None)
    st.session_state.setdefault("live_workout", None)
    st.session_state.setdefault("preferred_exercises", [])
    st.session_state.setdefault("workout_target", "Full body")
    st.session_state.setdefault(
        "active_challenge", get_setting("active_challenge", "7-Day Beginner Reset")
    )
    st.session_state.setdefault("form_camera_consented", False)
    st.session_state.setdefault("last_form_event_id", None)
    st.session_state.setdefault("breathing_until", None)
    st.session_state.setdefault("last_workout_summary", None)
    st.session_state.setdefault("journal_form_version", 0)
    st.session_state.setdefault("nutrition_goal_glasses", 8)
    st.session_state.setdefault("workout_search", "")
    st.session_state.setdefault("workout_category", "All")
    st.session_state.setdefault("workout_difficulty", "All")
    if not isinstance(st.session_state.document_uploader_version, int):
        st.session_state.document_uploader_version = 0
    if not isinstance(st.session_state.audio_uploader_version, int):
        st.session_state.audio_uploader_version = 0
    if st.session_state.fitness_goal not in {
        "Build a movement habit",
        "Get stronger",
        "Improve flexibility",
        "Boost everyday energy",
    }:
        st.session_state.fitness_goal = "Build a movement habit"
    if st.session_state.home_goal not in WORKOUT_GOALS:
        st.session_state.home_goal = "General fitness"
    if st.session_state.workout_target not in ("Full body", "Cardio", *MUSCLE_ANATOMY):
        st.session_state.workout_target = "Full body"
    st.session_state.current_page = PAGE_ALIASES.get(
        st.session_state.current_page, st.session_state.current_page
    )
    if st.session_state.current_page not in PAGES:
        st.session_state.current_page = "Home"
    st.session_state.messages = [
        message
        for message in st.session_state.messages
        if isinstance(message, dict)
        and message.get("role") in {"user", "assistant"}
        and isinstance(message.get("content"), str)
    ]
    st.session_state.recent_questions = [
        question
        for question in st.session_state.recent_questions
        if isinstance(question, str)
    ]
    st.session_state.pop("uploaded_documents", None)
    if not isinstance(st.session_state.pending_question, (str, type(None))):
        st.session_state.pending_question = None
    if st.session_state.chat_mode not in {"coach", "documents"}:
        st.session_state.chat_mode = "coach"
    if st.session_state.pending_chat_mode not in {"coach", "documents"}:
        st.session_state.pending_chat_mode = "coach"


def timestamp_now() -> str:
    return datetime.now().astimezone().strftime("%b %d · %I:%M %p")


def add_chat_exchange(question: str, mode: str = "coach") -> None:
    clean_question = question.strip()
    if not clean_question:
        return
    history = [
        {"role": message["role"], "content": message["content"]}
        for message in st.session_state.messages[-8:]
        if not message.get("error")
    ]
    timestamp = timestamp_now()
    st.session_state.messages.append(
        {"role": "user", "content": clean_question, "timestamp": timestamp}
    )
    st.session_state.recent_questions = [
        clean_question,
        *[
            item
            for item in st.session_state.recent_questions
            if item != clean_question
        ],
    ][:8]
    try:
        result = ask_question(clean_question, history, mode)
        if not isinstance(result, dict) or not isinstance(result.get("answer"), str):
            raise APIClientError("The backend returned an invalid chat response.")
        if not result["answer"].strip():
            raise APIClientError("The backend returned an empty chat response.")
        sources = result.get("sources", [])
        if not isinstance(sources, list):
            sources = []
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": result["answer"],
                "timestamp": timestamp_now(),
                "sources": sources,
                "insufficient_context": bool(result.get("insufficient_context", False)),
            }
        )
        st.session_state.voice_reply_id = uuid4().hex
    except APIClientError as error:
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": str(error),
                "timestamp": timestamp_now(),
                "error": True,
                "sources": [],
            }
        )
        st.session_state.voice_reply_id = None


def clear_chat() -> None:
    st.session_state.messages = []
    st.session_state.recent_questions = []
    st.session_state.pending_question = None
    st.session_state.pending_chat_mode = "coach"
    st.session_state.voice_reply_id = None
    st.session_state.voice_error = None


def navigate_to(page: str) -> None:
    st.session_state.current_page = page


def start_chat_with_question(question: str, mode: str = "coach") -> None:
    st.session_state.current_page = "Zyra AI"
    st.session_state.pending_question = question
    st.session_state.pending_chat_mode = mode
    st.session_state.chat_mode = mode


def toggle_voice_mute() -> None:
    st.session_state.voice_muted = not st.session_state.voice_muted


def replay_voice() -> None:
    st.session_state.voice_replay_id += 1


def handle_voice_event(event: object) -> None:
    if not isinstance(event, dict):
        return
    event_id = event.get("id")
    if not event_id or str(event_id) == st.session_state.last_voice_event_id:
        return
    st.session_state.last_voice_event_id = str(event_id)

    kind = event.get("kind")
    if kind == "supported":
        st.session_state.voice_supported = True
        st.session_state.voice_error = None
    elif kind == "unsupported":
        st.session_state.voice_supported = False
        st.session_state.voice_fallback_enabled = True
        st.session_state.voice_error = (
            "Browser speech recognition isn't available here. Record a short question below "
            "and Zyra will transcribe it securely through the backend."
        )
    elif kind == "error":
        st.session_state.voice_error = str(
            event.get("message", "The microphone could not be started.")
        )
        if event.get("fallback"):
            st.session_state.voice_fallback_enabled = True
    elif kind == "transcript":
        question = event.get("text")
        if isinstance(question, str) and question.strip():
            if len(question.strip()) > 2000:
                st.session_state.voice_error = (
                    "That transcript is longer than 2,000 characters. Please ask a shorter question."
                )
            else:
                st.session_state.pending_question = question.strip()
                st.session_state.voice_error = None


def render_card(icon: str, title: str, description: str, tag: str = "") -> None:
    badge = f"<span class='tag'>{escape(tag)}</span>" if tag else ""
    st.markdown(
        f"""
        <div class="feature-card">
          <div class="feature-icon">{escape(icon)}</div>
          {badge}
          <h3>{escape(title)}</h3>
          <p>{escape(description)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sources(sources: list[dict]) -> None:
    if not sources:
        return
    st.markdown("**Sources**")
    for source in sources:
        if not isinstance(source, dict) or not source.get("filename"):
            continue
        filename = escape(str(source["filename"]))
        location = []
        if source.get("page_number") is not None:
            location.append(f"Page {int(source['page_number'])}")
        if source.get("section"):
            location.append(f"Section: {escape(str(source['section']))}")
        location_text = f" · {' · '.join(location)}" if location else ""
        excerpt = escape(str(source.get("excerpt", "")))
        st.markdown(
            f"<div class='source-card'><strong>{filename}</strong>{location_text}<br>{excerpt}</div>",
            unsafe_allow_html=True,
        )


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("<div class='brand-mark'>✦ FitZyra</div>", unsafe_allow_html=True)
        st.markdown(
            "<div class='sidebar-note'>Your AI fitness companion</div>",
            unsafe_allow_html=True,
        )
        st.caption("YOUR TRAINING SPACE")
        st.radio(
            "Navigate",
            PAGES,
            format_func=lambda page: {
                "Home": "⌂   Home",
                "Dashboard": "◉   Dashboard",
                "Zyra AI": "✦   Zyra AI",
                "AI Video Studio": "✧   AI Video Studio",
                "My Fitness Videos": "▣   My Videos",
                "Workout Planner": "⌘   Workouts",
                "Live Workout": "▶   Live Workout",
                "Exercise Library": "▦   Exercise Library",
                "Beginner Plans": "↗   Beginner Plans",
                "Muscle Map": "◉   Muscle Map",
                "Form Analyzer": "◎   Form Analyzer",
                "Nutrition": "✚   Nutrition",
                "Equipment Guide": "⌘   Equipment",
                "Recovery": "≈   Recovery",
                "Fitness Challenges": "✧   Challenges",
                "Fitness Journal": "▤   Fitness Journal",
                "AI Documents": "▧   Documents",
                "Warm-up": "↗   Warm-up",
                "Cool-down & Stretching": "≈   Cool-down",
                "Chat History": "◷   Chat History",
                "Safety": "♡   Safety",
                "Settings": "⚙   Settings",
            }[page],
            key="current_page",
            label_visibility="collapsed",
        )
        st.markdown("---")
        st.caption("RECENT QUESTIONS")
        if st.session_state.recent_questions:
            for index, question in enumerate(st.session_state.recent_questions[:3]):
                st.button(
                    question[:42] + ("…" if len(question) > 42 else ""),
                    key=f"sidebar_recent_{index}",
                    width="stretch",
                    on_click=start_chat_with_question,
                    args=(question,),
                )
        else:
            st.caption("Ask Zyra a question to build your history.")


def render_home() -> None:
    st.markdown(
        """
        <div class="hero">
          <div class="hero-eyebrow">FITZYRA · YOUR AI FITNESS COMPANION</div>
          <h1>YOUR BODY.<br>YOUR POWER.<br>YOUR AI.</h1>
          <p>Train smarter. Move better. Stay consistent.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    start_col, explore_col, _ = st.columns([1.25, 1.1, 2.4])
    with start_col:
        st.button(
            "Start Your Training  →",
            type="primary",
            width="stretch",
            on_click=navigate_to,
            args=("Workout Planner",),
        )
    with explore_col:
        st.button(
            "Explore Workouts",
            key="hero_explore_workouts",
            width="stretch",
            on_click=navigate_to,
            args=("Exercise Library",),
        )

    st.markdown(
        """
        <div class="zyra-welcome">
          <div class="home-orb" aria-hidden="true"></div>
          <div>
            <div class="section-kicker">Intelligence meets movement</div>
            <h3>Hey, I'm Zyra. Ready when you are.</h3>
            <p>Your voice-enabled AI coach for workouts, recovery, and learning from your fitness guides.</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.button(
        "Talk to Zyra  →",
        key="home_talk_to_zyra",
        on_click=navigate_to,
        args=("Zyra AI",),
    )

    today_stats = get_workout_totals()
    today_minutes = today_stats["minutes"]
    metrics = st.columns(4)
    for column, label, value, suffix in zip(
        metrics,
        ["MOVE TODAY", "EST. CALORIES", "WORKOUT STREAK", "TOTAL SESSIONS"],
        [
            today_minutes,
            today_stats["calories"],
            get_workout_streak(),
            get_total_workout_count(),
        ],
        ["min", "kcal", "days", "logged"],
    ):
        with column:
            st.markdown(
                f"<div class='dashboard-card'><div class='section-kicker'>{label}</div>"
                f"<div class='neon-number'>{value}</div><span>{suffix}</span></div>",
                unsafe_allow_html=True,
            )

    st.markdown("<br>", unsafe_allow_html=True)
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown("<div class='section-kicker'>Your next move</div>", unsafe_allow_html=True)
        st.subheader("A plan that fits your day")
        focus = st.selectbox("Training focus", WORKOUT_GOALS, key="home_goal")
        set_setting("fitness_goal", focus)
        recommendation = {
            "Muscle building": "Start with a short, controlled strength session and rest between sets.",
            "Weight management": "Choose enjoyable movement you can repeat; consistency matters more than intensity.",
            "Strength": "Practise a few basic movements with a comfortable range and gradual progression.",
            "Endurance": "Try easy-paced walking or low-impact step jacks, with breaks as needed.",
            "Flexibility": "Pair a gentle warm-up with relaxed, non-forced stretches.",
            "General fitness": "Combine a short warm-up, a few beginner strength movements, and a calm cool-down.",
        }[focus]
        st.markdown(
            f"<div class='soft-panel'><strong>Today's recommendation</strong><br>{escape(recommendation)}</div>",
            unsafe_allow_html=True,
        )
    with right:
        quote = MOTIVATIONAL_QUOTES[date.today().toordinal() % len(MOTIVATIONAL_QUOTES)]
        st.markdown(
            f"<div class='dashboard-card'><div class='section-kicker'>DAILY SIGNAL</div>"
            f"<h3>“{escape(quote)}”</h3><p>Rest and recovery count as progress, too.</p></div>",
            unsafe_allow_html=True,
        )
        st.button(
            "Open your dashboard",
            key="home_dashboard",
            width="stretch",
            on_click=navigate_to,
            args=("Dashboard",),
        )

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("<div class='section-kicker'>Explore the FitZyra platform</div>", unsafe_allow_html=True)
    destinations = [
        ("✦", "Workout Planner", "Build a session around your time, goal, and equipment."),
        ("◎", "Form Analyzer", "Try client-side squat landmark tracking with your camera."),
        ("▤", "Fitness Journal", "Save private notes and see your training history."),
        ("▧", "AI Documents", "Upload guides and ask grounded questions with citations."),
    ]
    cards = st.columns(4)
    for column, (icon, page, description) in zip(cards, destinations):
        with column:
            render_card(icon, page, description, "OPEN")
            st.button(
                f"Open {page}",
                key=f"home_open_{page}",
                width="stretch",
                on_click=navigate_to,
                args=(page,),
            )


def render_chat() -> None:
    header, clear_col = st.columns([5, 1])
    with header:
        st.markdown("<div class='section-kicker'>FITZYRA · YOUR PERSONAL FITNESS INTELLIGENCE</div>", unsafe_allow_html=True)
        st.title("FitZyra AI")
        st.markdown(
            "<span class='demo-badge'>VOICE ENABLED · TRAINING, NUTRITION & RECOVERY</span>",
            unsafe_allow_html=True,
        )
    with clear_col:
        st.markdown("<br>", unsafe_allow_html=True)
        st.button(
            "Clear chat",
            key="clear_chat_page",
            on_click=clear_chat,
            width="stretch",
        )

    st.markdown(
        "Hey! I'm Zyra, your fitness companion. Ask for general coaching or answers grounded in your uploaded guides."
    )
    mode = st.selectbox(
        "Conversation mode",
        ["coach", "documents"],
        format_func={
            "coach": "Zyra Coach · general fitness guidance",
            "documents": "Document Q&A · answers grounded in your guides",
        }.get,
        key="chat_mode",
    )
    latest_reply = next(
        (
            message
            for message in reversed(st.session_state.messages)
            if message.get("role") == "assistant" and not message.get("error")
        ),
        None,
    )
    language_col, _ = st.columns([1, 2])
    with language_col:
        st.selectbox(
            "Voice recognition language",
            ["en-IN", "hi-IN", "en-US", "en-GB"],
            format_func={
                "en-IN": "English · India",
                "hi-IN": "Hindi",
                "en-US": "English · US",
                "en-GB": "English · UK",
            }.get,
            key="voice_language",
        )
    voice_theme = current_fitness_theme()
    voice_event = ZYRA_VOICE_COMPONENT(
        language=st.session_state.voice_language,
        reply=latest_reply["content"] if latest_reply else "",
        reply_id=st.session_state.voice_reply_id or "",
        replay_id=str(st.session_state.voice_replay_id),
        muted=st.session_state.voice_muted,
        speak=st.session_state.speak_responses,
        theme_accent=voice_theme["accent"],
        theme_secondary=voice_theme["accent_alt"],
        theme_glow=voice_theme["voice_glow"],
        key="zyra_voice",
        default=None,
    )
    handle_voice_event(voice_event)

    mute_col, replay_col, speak_col = st.columns([1, 1, 2])
    with mute_col:
        st.button(
            "🔇 Unmute" if st.session_state.voice_muted else "🔊 Mute",
            key="zyra_mute_button",
            on_click=toggle_voice_mute,
            width="stretch",
        )
    with replay_col:
        st.button(
            "↻ Replay voice",
            key="zyra_replay_button",
            on_click=replay_voice,
            disabled=latest_reply is None,
            width="stretch",
        )
    with speak_col:
        st.checkbox("Speak new replies automatically", key="speak_responses")

    if st.session_state.voice_error:
        st.warning(st.session_state.voice_error)
    if st.session_state.voice_fallback_enabled:
        fallback_col, reset_col = st.columns([4, 1])
        with fallback_col:
            st.info(
                "Record a short question below. Zyra will send the audio to the backend for "
                "transcription, then use your selected conversation mode."
            )
        with reset_col:
            if st.session_state.voice_supported and st.button(
                "Use browser mic",
                key="disable_audio_fallback",
                width="stretch",
            ):
                st.session_state.voice_fallback_enabled = False
                st.session_state.voice_error = None
                st.rerun()
        audio_file = st.audio_input(
            "Record your question for Zyra",
            sample_rate=16000,
            key=f"zyra_audio_{st.session_state.audio_uploader_version}",
            help="Your recording is sent to the backend only for transcription and is not stored.",
        )
        if audio_file is not None:
            if audio_file.size > 20 * 1024 * 1024:
                st.error("This recording is larger than the 20 MB limit.")
            elif st.button(
                "Transcribe and ask Zyra",
                key="transcribe_zyra_audio",
                type="primary",
            ):
                try:
                    with st.spinner("Transcribing your question securely..."):
                        transcription = transcribe_audio(
                            audio_file.name or "voice-question.wav",
                            audio_file.getvalue(),
                            audio_file.type or "audio/wav",
                        )
                    question = transcription.get("text", "").strip()
                    if not question:
                        st.error("No clear speech was detected. Please record your question again.")
                    elif len(question) > 2000:
                        st.error("That transcript is longer than 2,000 characters. Please ask a shorter question.")
                    else:
                        st.session_state.pending_question = question
                        st.session_state.voice_error = None
                        st.session_state.audio_uploader_version += 1
                        st.rerun()
                except APIClientError as error:
                    st.error(str(error))

    pending = st.session_state.pending_question
    pending_mode = st.session_state.pending_chat_mode
    st.session_state.pending_question = None
    st.session_state.pending_chat_mode = st.session_state.chat_mode
    if pending:
        with st.spinner("Zyra is preparing your answer..."):
            add_chat_exchange(pending, pending_mode)
        st.rerun()

    if not st.session_state.messages:
        st.markdown(
            "<div class='soft-panel'>Hi there! 👋 Ask Zyra about beginner exercises, warm-ups, "
            "posture, or getting started. Answers use relevant passages from your uploaded "
            "fitness guides, and Zyra will say when those guides don't contain enough information.</div>",
            unsafe_allow_html=True,
        )

    for message in st.session_state.messages:
        avatar = "🙂" if message["role"] == "user" else "✨"
        with st.chat_message(message["role"], avatar=avatar):
            if message.get("error"):
                st.error(message["content"])
            else:
                st.markdown(message["content"])
            st.caption(message.get("timestamp", "Earlier this session"))
            if message["role"] == "assistant":
                render_sources(message.get("sources", []))

    st.markdown("**Suggested questions**")
    suggestions = (
        SUGGESTED_QUESTIONS
        if mode == "coach"
        else [
            "What does my guide say about warm-ups?",
            "Summarize the workout advice in my documents.",
            "What recovery guidance is in my uploaded guides?",
            "Which exercises are described in my documents?",
        ]
    )
    suggestion_columns = st.columns(2)
    for index, suggested in enumerate(suggestions):
        with suggestion_columns[index % 2]:
            st.button(
                suggested,
                key=f"suggestion_{index}",
                width="stretch",
                on_click=start_chat_with_question,
                args=(suggested, mode),
            )

    with st.form("chat_form", clear_on_submit=True):
        input_col, send_col = st.columns([5, 1])
        with input_col:
            question = st.text_input(
                "Message Zyra",
                placeholder="Type a fitness question or use your microphone above...",
                label_visibility="collapsed",
                key="zyra_message_input",
            )
        with send_col:
            submitted = st.form_submit_button(
                "Send  ↑",
                type="primary",
                width="stretch",
            )
    if submitted and question.strip():
        with st.spinner("Zyra is preparing your answer..."):
            add_chat_exchange(question.strip(), mode)
        st.rerun()
    elif submitted:
        st.warning("Type a question before sending.")


def queue_exercise_for_planner(exercise_name: str) -> None:
    preferred = st.session_state.setdefault("preferred_exercises", [])
    if exercise_name not in preferred:
        preferred.append(exercise_name)
    st.session_state.current_page = "Workout Planner"


def toggle_library_favorite(exercise_name: str) -> None:
    toggle_favorite(exercise_name)


def render_library_card(exercise: dict, favorite_names: set[str], index: int) -> None:
    image_url = escape(exercise["image"], quote=True)
    name = escape(exercise["name"])
    st.markdown(
        f"<div class='exercise-image' role='img' aria-label='{name} exercise image; "
        f"gradient remains visible if the image cannot load' "
        f"style=\"background-image:linear-gradient(0deg,rgba(8,8,15,.94),rgba(8,8,15,.02) 80%),url('{image_url}')\">"
        f"<strong>{escape(exercise['icon'])} &nbsp; {name}</strong></div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"<span class='badge-pill'>{escape(exercise['category'])}</span>"
        f"<span class='badge-pill'>{escape(exercise['difficulty'])}</span>",
        unsafe_allow_html=True,
    )
    st.caption(
        f"Muscles: {exercise['muscle']} · Equipment: {exercise['equipment']}"
    )
    st.markdown(
        f"**{exercise['sets']} sets × {exercise['reps']}**  ·  Rest {exercise['rest']}"
    )
    with st.expander(f"Instructions and safety · {exercise['name']}"):
        st.write(exercise["instructions"])
        st.markdown(f"**Common mistakes:** {exercise['mistakes']}")
        st.warning(f"**Safety:** {exercise['safety']}")
    action_col, favorite_col = st.columns(2)
    with action_col:
        st.button(
            "Add to planner",
            key=f"library_plan_{index}",
            width="stretch",
            on_click=queue_exercise_for_planner,
            args=(exercise["name"],),
        )
    with favorite_col:
        saved = exercise["name"] in favorite_names
        st.button(
            "★ Saved" if saved else "☆ Save",
            key=f"library_favorite_{index}",
            width="stretch",
            on_click=toggle_library_favorite,
            args=(exercise["name"],),
        )


def render_workouts() -> None:
    st.markdown("<div class='section-kicker'>Train with intention</div>", unsafe_allow_html=True)
    st.title("Exercise Library")
    st.write(
        "Search by name, filter by muscle group, and save favorites. Visuals use remote "
        "fitness photography with a resilient gradient fallback."
    )
    library_tab, form_tab = st.tabs(["Exercise library", "Beginner form guide"])
    with library_tab:
        search_col, category_col, difficulty_col, favorites_col = st.columns([2, 1, 1, 1])
        with search_col:
            search = st.text_input(
                "Search exercises",
                placeholder="Search name, muscle, or equipment",
                key="workout_search",
            ).strip().casefold()
        with category_col:
            category = st.selectbox(
                "Muscle group",
                EXERCISE_CATEGORIES,
                key="workout_category",
            )
        with difficulty_col:
            difficulty = st.selectbox(
                "Difficulty",
                ["All", "Beginner", "Intermediate", "Advanced"],
                key="workout_difficulty",
            )
        with favorites_col:
            favorites_only = st.checkbox("Favorites only", key="favorites_only")
        favorite_names = list_favorites()
        exercises = [
            exercise
            for exercise in EXERCISE_LIBRARY
            if (category == "All" or exercise["category"] == category)
            and (difficulty == "All" or exercise["difficulty"] == difficulty)
            and (
                not search
                or search
                in " ".join(
                    [
                        exercise["name"],
                        exercise["category"],
                        exercise["muscle"],
                        exercise["equipment"],
                    ]
                ).casefold()
            )
            and (not favorites_only or exercise["name"] in favorite_names)
        ]
        if not exercises:
            st.info("No exercises match these filters. Try another category or search.")
        for start in range(0, len(exercises), 3):
            columns = st.columns(3)
            for column, exercise in zip(columns, exercises[start : start + 3]):
                with column:
                    render_library_card(
                        exercise,
                        favorite_names,
                        EXERCISE_LIBRARY.index(exercise),
                    )

    with form_tab:
        st.write(
            "Beginner cues are educational examples. Use a comfortable range, and ask a "
            "qualified coach if you need individual technique feedback."
        )
        for start in range(0, len(EXERCISES), 2):
            columns = st.columns(2)
            for column, exercise in zip(columns, EXERCISES[start : start + 2]):
                with column:
                    with st.expander(exercise["name"], expanded=False):
                        st.write(exercise["description"])
                        st.markdown(f"**Target muscles:** {exercise['targets']}")
                        st.markdown(f"**Beginner starting point:** {exercise['dose']}")
                        st.markdown("**Step by step**")
                        for index, step in enumerate(exercise["steps"], start=1):
                            st.markdown(f"{index}. {step}")
                        st.markdown(f"**Common mistakes:** {exercise['mistakes']}")
                        st.warning(f"**Safety:** {exercise['safety']}")


def render_beginner_plans() -> None:
    st.markdown("<div class='section-kicker'>Small steps, steady progress</div>", unsafe_allow_html=True)
    st.title("Beginner Workout Plans")
    st.write(
        "Pick a gentle structure that fits your space and energy. These are flexible examples; "
        "rest days are part of a routine, and you can stop or adapt any movement."
    )
    plans = [
        {
            "icon": "🌱",
            "name": "3-Day Foundation",
            "tag": "10–15 MIN · BODYWEIGHT",
            "description": "A simple strength routine on three non-consecutive days, with easy movement or rest between sessions.",
            "schedule": [
                "**Day 1:** 5-minute warm-up, then 1–2 comfortable sets of chair squats, wall push-ups, and glute bridges.",
                "**Day 2:** Rest or take an easy walk if that feels comfortable.",
                "**Day 3:** Repeat Day 1, or substitute a supported shallow lunge and a short wall plank.",
                "**Day 4:** Rest or gentle stretching.",
                "**Day 5:** Choose the easier session that felt best and repeat it.",
            ],
        },
        {
            "icon": "🏠",
            "name": "Small-Space Starter",
            "tag": "8–12 MIN · NO EQUIPMENT",
            "description": "A low-impact option for a clear room or hostel space, using a wall and bodyweight.",
            "schedule": [
                "**Warm-up:** March gently for 3 minutes and roll your shoulders.",
                "**Round 1:** 30 seconds of easy marching, 6–8 chair squats, and 6–10 wall push-ups.",
                "**Rest:** Pause until your breathing feels comfortable.",
                "**Optional round 2:** Repeat only if you feel good; otherwise finish with easy stretches.",
            ],
        },
        {
            "icon": "🧘",
            "name": "Mobility & Reset",
            "tag": "8–10 MIN · GENTLE",
            "description": "A lighter session for days when comfortable movement and flexibility are the goal.",
            "schedule": [
                "**Warm-up:** March easily for 2 minutes and do relaxed shoulder rolls.",
                "**Move:** Try small supported leg swings and easy arm circles.",
                "**Stretch:** Hold calf, seated hamstring, and chest stretches gently for 15–20 seconds.",
                "**Finish:** Breathe normally and ease out of each stretch without bouncing.",
            ],
        },
    ]
    for start in range(0, len(plans), 3):
        columns = st.columns(3)
        for column, plan in zip(columns, plans[start : start + 3]):
            with column:
                st.markdown(
                    f"<div class='plan-card'><div class='feature-icon'>{plan['icon']}</div>"
                    f"<span class='tag'>{escape(plan['tag'])}</span>"
                    f"<h3>{escape(plan['name'])}</h3>"
                    f"<p>{escape(plan['description'])}</p></div>",
                    unsafe_allow_html=True,
                )
                with st.expander(f"See {plan['name']} routine"):
                    for item in plan["schedule"]:
                        st.markdown(f"- {item}")
                st.button(
                    "Ask Zyra about this plan",
                    key=f"ask_plan_{start}_{plan['name']}",
                    width="stretch",
                    on_click=start_chat_with_question,
                    args=(f"How can I adapt the {plan['name']} for a complete beginner?",),
                )
    st.warning(
        "Start with the easiest version, take breaks, and stop if you experience pain, "
        "dizziness, or unusual discomfort."
    )


def render_warmup() -> None:
    st.markdown("<div class='section-kicker'>Prepare to move</div>", unsafe_allow_html=True)
    st.title("A Gentle Warm-up")
    st.write("Keep the movement easy and controlled. Use support for balance if helpful.")
    warmups = [
        ("⭕", "Arm circles", "Make small, relaxed circles with your arms. Gradually make them a little larger if comfortable."),
        ("🚶", "Marching", "Walk gently on the spot, lifting each foot comfortably and letting your arms swing naturally."),
        ("🌿", "Shoulder rolls", "Lift your shoulders gently, roll them back, and let them relax down. Repeat slowly."),
        ("🦶", "Leg swings", "Hold a stable support and swing one leg a short distance forward and back. Switch sides."),
        ("🧘", "Light stretching", "Finish with gentle, easy-range movements. Avoid bouncing or forcing a stretch."),
    ]
    columns = st.columns(2)
    for index, (icon, title, description) in enumerate(warmups):
        with columns[index % 2]:
            render_card(icon, title, description, "EASY MOVEMENT")

    st.markdown("### Your simple 5-minute routine")
    routine = [
        ("0:00–1:00", "March gently in place."),
        ("1:00–2:00", "Make relaxed arm circles and shoulder rolls."),
        ("2:00–3:00", "Do small, supported leg swings, switching sides halfway through."),
        ("3:00–4:00", "Continue marching or step gently side to side."),
        ("4:00–5:00", "Finish with light, comfortable stretches and easy breathing."),
    ]
    for time, activity in routine:
        st.markdown(f"- **{time}** — {activity}")
    st.info("A warm-up should feel easy. Stop if you experience pain, dizziness or unusual discomfort.")


def render_stretching() -> None:
    st.markdown("<div class='section-kicker'>Find a comfortable range</div>", unsafe_allow_html=True)
    st.title("Cool-down & Stretching")
    st.write(
        "After a workout, let your breathing settle with a few minutes of easy movement. Stretch "
        "slowly and breathe normally; each position should feel gentle, never sharp or forced."
    )
    columns = st.columns(2)
    for index, stretch in enumerate(STRETCHES):
        with columns[index % 2]:
            render_card("🧘", stretch["name"], stretch["how"], "GENTLE HOLD")
            st.caption(stretch["duration"])
    st.markdown("### A simple 4-minute cool-down")
    cool_down = [
        ("Minute 1", "Walk slowly or march gently until your breathing begins to settle."),
        ("Minute 2", "Roll your shoulders and move your arms through a comfortable range."),
        ("Minute 3", "Try a gentle calf or seated hamstring stretch, switching sides halfway through."),
        ("Minute 4", "Finish with a relaxed chest opener and normal, easy breathing."),
    ]
    for time, activity in cool_down:
        st.markdown(f"- **{time}** — {activity}")
    st.markdown(
        """
        <div class="soft-panel"><strong>Stretch safely</strong><br>
        Do not bounce or force a position. Ease out if you feel pain, tingling, dizziness or
        unusual discomfort. Use a stable support where needed, and ask a qualified professional
        for advice if an injury or health condition affects your movement.
        </div>
        """,
        unsafe_allow_html=True,
    )


def load_document_preview(document_id: str) -> None:
    try:
        st.session_state.document_preview = {
            "id": document_id,
            **get_document_preview(document_id),
        }
        st.session_state.document_preview_error = None
    except APIClientError as error:
        st.session_state.document_preview_error = str(error)


def render_documents() -> None:
    st.markdown("<div class='section-kicker'>Your personal library</div>", unsafe_allow_html=True)
    st.title("AI Document Assistant")
    st.write(
        "Upload a PDF or TXT guide. The backend indexes its text, retrieves relevant excerpts "
        "for Zyra, and shows source references. Original files stay in the local backend storage."
    )
    notice = st.session_state.pop("document_notice", None)
    if notice:
        st.success(notice)

    uploader_key = f"fitness_document_uploader_{st.session_state.document_uploader_version}"
    uploaded_file = st.file_uploader(
        "Choose a fitness guide",
        type=["pdf", "txt"],
        help="PDF and UTF-8 TXT files up to 10 MB.",
        key=uploader_key,
    )
    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        if not file_bytes:
            st.error("This file is empty. Choose a PDF or TXT guide with content.")
        elif len(file_bytes) > 10 * 1024 * 1024:
            st.error("This file is larger than the 10 MB upload limit.")
        elif st.button("Upload & index guide", type="primary", key="upload_document"):
            try:
                with st.spinner("Extracting text and indexing your guide..."):
                    result = upload_document(uploaded_file.name, file_bytes)
                st.session_state.document_notice = (
                    f"{escape(result['filename'])} indexed successfully "
                    f"({result['chunks']} text chunks)."
                )
                st.session_state.document_uploader_version += 1
                st.rerun()
            except APIClientError as error:
                st.error(str(error))
            except (KeyError, TypeError) as error:
                st.error("The backend returned an invalid upload response.")

    st.markdown("### Indexed fitness guides")
    try:
        documents = get_documents()
        if not isinstance(documents, list):
            st.error("The backend returned an invalid document list.")
            return
    except APIClientError as error:
        st.error(f"Could not load indexed documents: {error}")
        return

    if not documents:
        st.markdown(
            "<div class='soft-panel'>No indexed documents yet. Upload a guide above to get started.</div>",
            unsafe_allow_html=True,
        )
        return

    for document in documents:
        if not isinstance(document, dict) or not document.get("id"):
            st.warning("An indexed document entry is incomplete.")
            continue
        info_col, status_col, preview_col, remove_col = st.columns([3, 1.6, 1, 1])
        document_id = str(document["id"])
        with info_col:
            st.markdown(f"**📄 {escape(str(document.get('filename', 'Fitness guide')))}**")
            st.caption(f"{int(document.get('chunks', 0))} indexed text chunks")
        with status_col:
            st.caption("Indexed · Ready for retrieval")
        with preview_col:
            st.button(
                "Preview",
                key=f"preview_document_{document_id}",
                width="stretch",
                on_click=load_document_preview,
                args=(document_id,),
            )
        with remove_col:
            if st.button(
                "Remove",
                key=f"remove_document_{document_id}",
                width="stretch",
            ):
                try:
                    with st.spinner("Removing indexed guide..."):
                        delete_indexed_document(document_id)
                    if (
                        isinstance(st.session_state.get("document_preview"), dict)
                        and st.session_state.document_preview.get("id") == document_id
                    ):
                        st.session_state.document_preview = None
                    st.session_state.document_notice = "The document was removed."
                    st.rerun()
                except APIClientError as error:
                    st.error(str(error))
    preview_error = st.session_state.pop("document_preview_error", None)
    if preview_error:
        st.error(preview_error)
    preview = st.session_state.get("document_preview")
    if isinstance(preview, dict):
        st.markdown(f"### Preview · {escape(str(preview.get('filename', 'Fitness guide')))}")
        for section in preview.get("sections", []):
            location = []
            if section.get("page_number") is not None:
                location.append(f"Page {section['page_number']}")
            if section.get("section"):
                location.append(f"Section: {section['section']}")
            st.markdown(
                f"<div class='dashboard-card'><div class='section-kicker'>"
                f"{escape(' · '.join(location) or 'DOCUMENT TEXT')}</div>"
                f"<p>{escape(str(section.get('text', '')))}</p></div>",
                unsafe_allow_html=True,
            )


def render_history() -> None:
    st.markdown("<div class='section-kicker'>Your consistency, at a glance</div>", unsafe_allow_html=True)
    title_col, clear_col = st.columns([5, 2])
    with title_col:
        st.title("Chat History")
    with clear_col:
        st.markdown("<br>", unsafe_allow_html=True)
        st.button(
            "Clear chat history",
            key="clear_history_page",
            disabled=not st.session_state.messages,
            on_click=clear_chat,
            width="stretch",
        )

    questions = [
        message
        for message in reversed(st.session_state.messages)
        if message.get("role") == "user"
    ]
    if not questions:
        st.markdown(
            "<div class='soft-panel'>Your questions from this session will appear here after you start a chat.</div>",
            unsafe_allow_html=True,
        )
        return
    for index, message in enumerate(questions, start=1):
        st.markdown(
            f"<div class='info-card' style='min-height:0;margin:.55rem 0'>"
            f"<span class='tag'>QUESTION {index}</span>"
            f"<h3>{escape(message['content'])}</h3>"
            f"<p>{escape(message.get('timestamp', 'Earlier this session'))}</p>"
            f"</div>",
            unsafe_allow_html=True,
        )


def render_safety() -> None:
    st.markdown("<div class='section-kicker'>A thoughtful reminder</div>", unsafe_allow_html=True)
    st.title("Move Safely")
    st.markdown(
        """
        <div class="soft-panel">
          <strong>Fitness safety disclaimer</strong><br>
          Fitzyra provides general educational information, not medical advice or a
          personalized training plan. Exercise within your comfort level, use a clear space,
          and choose a beginner variation when helpful. Stop if you experience pain, dizziness
          or unusual discomfort. If you have an injury, health concern, or are unsure whether
          an exercise is right for you, consult a qualified healthcare or fitness professional.
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("### Keep it comfortable")
    reminders = [
        ("Go gradually", "Focus on learning each movement before increasing effort."),
        ("Take breaks", "Rest when you need to; do not push through pain or unusual discomfort."),
        ("Use stable support", "Choose a clear space and hold a stable surface if balance is a concern."),
    ]
    columns = st.columns(3)
    for column, (title, description) in zip(columns, reminders):
        with column:
            render_card("✓", title, description)


def make_default_plan() -> list[dict]:
    selected = EXERCISE_LIBRARY[:4]
    return [
        {
            **exercise,
            "planned_sets": 2,
            "target_reps": 8,
            "rest_seconds": 60,
        }
        for exercise in selected
    ]


def build_workout_plan(
    level: str,
    goal: str,
    venue: str,
    available_equipment: list[str],
    duration: int,
    target: str,
    selected_exercises: list[str] | None = None,
) -> list[dict]:
    candidates = []
    manual_selection = list(dict.fromkeys(selected_exercises or []))
    if manual_selection:
        library_by_name = {item["name"]: item for item in EXERCISE_LIBRARY}
        source_exercises = [
            library_by_name[name]
            for name in manual_selection
            if name in library_by_name
        ]
        targeted_names = None
    else:
        source_exercises = EXERCISE_LIBRARY
        if target == "Cardio":
            targeted_names = {
                item["name"]
                for item in EXERCISE_LIBRARY
                if item["category"] == "Cardio"
            }
        elif target == "Full body":
            targeted_names = None
        else:
            targeted_names = set(MUSCLE_ANATOMY[target]["library_exercises"])

    for exercise in source_exercises:
        if not manual_selection and exercise["category"] == "Stretching" and goal not in {
            "Flexibility",
            "General fitness",
        }:
            continue
        if targeted_names and exercise["name"] not in targeted_names:
            continue
        gear = exercise["equipment"].casefold()
        has_bodyweight = any(
            word in gear for word in ("bodyweight", "none", "wall", "chair", "mat", "support")
        )
        has_selected_gear = any(
            token.casefold().rstrip("s") in gear
            for token in available_equipment
            if token != "Bodyweight"
        )
        if venue == "Home" and not has_bodyweight and not has_selected_gear:
            continue
        if venue == "Gym" and not has_bodyweight and not has_selected_gear:
            continue
        candidates.append(exercise)

    preferred = st.session_state.get("preferred_exercises", [])
    if preferred and not manual_selection:
        candidates.sort(key=lambda item: item["name"] not in preferred)
    if not candidates:
        if manual_selection:
            return []
        candidates = [
            item for item in EXERCISE_LIBRARY if item["equipment"] == "Bodyweight"
        ]
    count = max(3, min(7, duration // 8))
    chosen = candidates[:10] if manual_selection else candidates[:count]
    level_settings = {
        "Beginner": (2, 8, 60),
        "Intermediate": (3, 10, 75),
        "Advanced": (3, 12, 90),
    }
    sets, reps, rest = level_settings[level]
    return [
        {
            **exercise,
            "planned_sets": sets,
            "target_reps": reps,
            "rest_seconds": rest,
        }
        for exercise in chosen
    ]


def start_live_workout() -> None:
    plan = st.session_state.generated_plan or make_default_plan()
    st.session_state.live_workout = {
        "name": st.session_state.get("generated_plan_name", "FitZyra Training Session"),
        "exercises": [dict(item) for item in plan],
        "index": 0,
        "completed_sets": {},
        "status": "running",
        "started_at": time.time(),
        "elapsed_before_pause": 0,
        "rest_until": None,
        "notes": "",
        "completed": False,
    }
    st.session_state.current_page = "Live Workout"


def live_elapsed_seconds(session: dict) -> int:
    elapsed = float(session.get("elapsed_before_pause", 0))
    if session.get("status") == "running" and session.get("started_at") is not None:
        elapsed += max(0, time.time() - float(session["started_at"]))
    return int(elapsed)


def pause_live_workout() -> None:
    session = st.session_state.live_workout
    if session and session.get("status") == "running":
        session["elapsed_before_pause"] = live_elapsed_seconds(session)
        session["started_at"] = None
        session["status"] = "paused"


def resume_live_workout() -> None:
    session = st.session_state.live_workout
    if session and session.get("status") == "paused":
        session["started_at"] = time.time()
        session["status"] = "running"


def update_live_index(step: int) -> None:
    session = st.session_state.live_workout
    if session:
        last_index = len(session["exercises"]) - 1
        session["index"] = max(0, min(last_index, session["index"] + step))


def complete_live_set(exercise_name: str, set_number: int, reps: int) -> None:
    session = st.session_state.live_workout
    if not session:
        return
    key = exercise_name
    completed = session["completed_sets"].setdefault(key, [])
    if set_number not in [item["set"] for item in completed]:
        completed.append({"set": set_number, "reps": reps})
    exercise = session["exercises"][session["index"]]
    session["rest_until"] = time.time() + int(exercise["rest_seconds"])


def finish_live_workout() -> None:
    session = st.session_state.live_workout
    if not session or session.get("completed"):
        return
    elapsed = live_elapsed_seconds(session)
    minutes = max(1, (elapsed + 59) // 60)
    exercises = []
    for exercise in session["exercises"]:
        completed = session["completed_sets"].get(exercise["name"], [])
        if completed:
            exercises.append(
                {
                    "name": exercise["name"],
                    "sets_completed": len(completed),
                    "reps": [item["reps"] for item in completed],
                }
            )
    calories = round(minutes * 4)
    log_id = add_workout_log(
        session["name"],
        minutes,
        calories,
        exercises,
        st.session_state.get("live_session_note", session.get("notes", "")),
    )
    session["status"] = "complete"
    session["completed"] = True
    session["elapsed_before_pause"] = elapsed
    session["started_at"] = None
    st.session_state.last_workout_summary = {
        "id": log_id,
        "name": session["name"],
        "minutes": minutes,
        "calories": calories,
        "exercises": exercises,
    }


@st.fragment(run_every=1)
def render_live_clock() -> None:
    session = st.session_state.get("live_workout")
    if not session:
        return
    elapsed = live_elapsed_seconds(session)
    minutes, seconds = divmod(elapsed, 60)
    st.markdown(
        f"<div class='timer-display'>{minutes:02d}:{seconds:02d}</div>",
        unsafe_allow_html=True,
    )
    rest_until = session.get("rest_until")
    if rest_until and session.get("status") == "running":
        remaining = max(0, int(float(rest_until) - time.time()))
        if remaining:
            exercise = session["exercises"][int(session["index"])]
            rest_seconds = max(1, int(exercise.get("rest_seconds", 60)))
            st.progress(
                min(1.0, max(0.0, 1 - remaining / rest_seconds)),
                text=f"REST · {remaining // 60:02d}:{remaining % 60:02d}",
            )
        else:
            session["rest_until"] = None
            st.success("Rest complete. Continue when you're ready.")
    st.caption(
        "Timer runs while this session is active. Calorie totals are rough estimates, not measurements."
    )


@st.fragment(run_every=1)
def render_breathing_timer() -> None:
    until = st.session_state.get("breathing_until")
    if not until:
        st.caption("Start a 60-second paced-breathing timer when you're ready.")
        return
    remaining = max(0, int(float(until) - time.time()))
    if not remaining:
        st.session_state.breathing_until = None
        st.success("Breathing session complete. Return to your normal, comfortable breathing.")
        return
    phase = "Breathe in gently" if (60 - remaining) % 8 < 4 else "Breathe out slowly"
    st.markdown(
        f"<div class='timer-display'>{remaining:02d}</div><div style='text-align:center;color:#75e9dd'>{phase}</div>",
        unsafe_allow_html=True,
    )


@st.fragment(run_every=1)
def render_recovery_timer() -> None:
    until = st.session_state.get("recovery_until")
    if not until:
        st.caption("Start a 5-minute recovery timer for an easy cool-down.")
        return
    remaining = max(0, int(float(until) - time.time()))
    if not remaining:
        st.session_state.recovery_until = None
        st.success("Recovery timer complete. Continue resting if you need more time.")
        return
    st.markdown(
        f"<div class='timer-display'>{remaining // 60:02d}:{remaining % 60:02d}</div>",
        unsafe_allow_html=True,
    )


def render_dashboard() -> None:
    st.markdown("<div class='section-kicker'>Your training signal</div>", unsafe_allow_html=True)
    st.title("Fitness Dashboard")
    today = get_workout_totals()
    week = get_workout_minutes_by_day(7)
    streak = get_workout_streak()
    daily_goal = int(get_setting("daily_workout_goal", "30"))
    goal_col, save_col = st.columns([1, 1])
    with goal_col:
        daily_goal = st.number_input(
            "Daily movement goal · minutes",
            min_value=5,
            max_value=180,
            value=max(5, min(180, daily_goal)),
            step=5,
            key="dashboard_daily_goal",
        )
    with save_col:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Save daily goal", key="save_daily_goal"):
            set_setting("daily_workout_goal", str(int(daily_goal)))
            st.success("Your daily goal was saved.")

    metric_cols = st.columns(4)
    for column, label, value, suffix in zip(
        metric_cols,
        ["MOVE TODAY", "EST. CALORIES", "SESSIONS TODAY", "WORKOUT STREAK"],
        [today["minutes"], today["calories"], today["sessions"], streak],
        ["min", "estimated kcal", "sessions", "days"],
    ):
        with column:
            st.markdown(
                f"<div class='dashboard-card'><div class='section-kicker'>{label}</div>"
                f"<div class='neon-number'>{value}</div><span>{suffix}</span></div>",
                unsafe_allow_html=True,
            )

    progress = min(1.0, today["minutes"] / daily_goal) if daily_goal else 0
    st.markdown("### Daily movement goal")
    ring_col, goal_col = st.columns([1, 2])
    with ring_col:
        angle = int(progress * 360)
        st.markdown(
            f"<div class='progress-circle' style='--progress:{angle}deg'>"
            f"<span>{int(progress * 100)}%</span></div>",
            unsafe_allow_html=True,
        )
    with goal_col:
        st.progress(progress, text=f"{today['minutes']} / {daily_goal} minutes")
        st.caption("Adjust the target to a level that feels realistic for you.")
        st.button(
            "Plan today's session",
            key="dashboard_plan_today",
            on_click=navigate_to,
            args=("Workout Planner",),
        )
    if not any(week.values()):
        st.info("Your weekly chart will fill in as you finish and log workouts.")
    dates = [
        (date.today() - timedelta(days=offset)).isoformat()
        for offset in range(6, -1, -1)
    ]
    chart_data = {
        "Day": [datetime.strptime(day, "%Y-%m-%d").strftime("%a") for day in dates],
        "Minutes": [week.get(day, 0) for day in dates],
    }
    st.markdown("### Weekly activity")
    st.bar_chart(
        chart_data,
        x="Day",
        y="Minutes",
        color=current_fitness_theme()["accent"],
        alt="Workout minutes by day over the past week",
    )

    recent_logs = list_workout_logs(100)
    today_logs = [
        item for item in recent_logs if item["completed_at"][:10] == date.today().isoformat()
    ]
    today_card, next_card = st.columns(2)
    with today_card:
        if today_logs:
            workout = today_logs[0]
            st.markdown(
                f"<div class='dashboard-card'><div class='section-kicker'>TODAY'S WORKOUT</div>"
                f"<h3>{escape(workout['workout_name'])}</h3>"
                f"<p>{workout['duration_minutes']} min · {len(workout['exercises'])} exercises logged</p></div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                "<div class='dashboard-card'><div class='section-kicker'>TODAY'S WORKOUT</div>"
                "<h3>Start with a comfortable session</h3><p>A warm-up and a few controlled movements are enough.</p></div>",
                unsafe_allow_html=True,
            )
    with next_card:
        st.markdown(
            "<div class='dashboard-card'><div class='section-kicker'>UP NEXT</div>"
            "<h3>Recovery is part of the plan</h3><p>Choose an easy walk, mobility, or a full rest day as needed.</p></div>",
            unsafe_allow_html=True,
        )
        st.button(
            "Open recovery center",
            key="dashboard_recovery",
            on_click=navigate_to,
            args=("Recovery",),
        )

    active_challenge = st.session_state.get("active_challenge", "7-Day Beginner Reset")
    start_text = get_setting(f"challenge_start:{active_challenge}", date.today().isoformat())
    completed_days = len(
        [day for day in get_challenge_dates(active_challenge) if day >= start_text]
    )
    challenge_length = CHALLENGE_OPTIONS.get(active_challenge, 7)
    left, right = st.columns(2)
    with left:
        st.markdown(
            f"<div class='dashboard-card'><div class='section-kicker'>ACTIVE CHALLENGE</div>"
            f"<h3>{escape(active_challenge)}</h3><p>{completed_days} of {challenge_length} days logged</p></div>",
            unsafe_allow_html=True,
        )
        st.progress(min(1.0, completed_days / challenge_length))
        st.button(
            "Continue challenge",
            key="dashboard_challenge",
            on_click=navigate_to,
            args=("Fitness Challenges",),
        )
    with right:
        logs = list_workout_logs(100)
        total_sessions = get_total_workout_count()
        badges = []
        if total_sessions >= 1:
            badges.append("First session")
        if total_sessions >= 5:
            badges.append("Five sessions")
        if streak >= 3:
            badges.append("Three-day streak")
        if completed_days >= 7:
            badges.append("Challenge finisher")
        st.markdown(
            "<div class='dashboard-card'><div class='section-kicker'>ACHIEVEMENTS</div>"
            + (
                "".join(f"<span class='badge-pill'>✦ {escape(badge)}</span>" for badge in badges)
                if badges
                else "<p>Complete a workout or challenge day to unlock your first badge.</p>"
            )
            + f"<p>{total_sessions} total sessions · {len(logs)} recent logs</p></div>",
            unsafe_allow_html=True,
        )

    st.markdown("### Body measurements & weight trend")
    st.caption(
        "Only measurements you enter are stored. These personal records stay in your local SQLite database."
    )
    with st.expander("Log a measurement", expanded=False):
        with st.form("body_measurement_form", clear_on_submit=True):
            measured_on = st.date_input(
                "Measurement date", value=date.today(), key="body_measurement_date"
            )
            measurement_cols = st.columns(2)
            with measurement_cols[0]:
                weight_kg = st.number_input(
                    "Weight · kg",
                    min_value=0.1,
                    max_value=500.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    key="body_weight_kg",
                )
                height_cm = st.number_input(
                    "Height · cm",
                    min_value=0.1,
                    max_value=500.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    key="body_height_cm",
                )
                chest_cm = st.number_input(
                    "Chest · cm",
                    min_value=0.1,
                    max_value=500.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    key="body_chest_cm",
                )
            with measurement_cols[1]:
                waist_cm = st.number_input(
                    "Waist · cm",
                    min_value=0.1,
                    max_value=500.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    key="body_waist_cm",
                )
                hips_cm = st.number_input(
                    "Hips · cm",
                    min_value=0.1,
                    max_value=500.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    key="body_hips_cm",
                )
            save_measurement = st.form_submit_button(
                "Save measurement", type="primary", key="save_body_measurement"
            )
        if save_measurement:
            try:
                add_body_measurement(
                    measured_on,
                    weight_kg=weight_kg,
                    height_cm=height_cm,
                    chest_cm=chest_cm,
                    waist_cm=waist_cm,
                    hips_cm=hips_cm,
                )
                st.success("Your measurement was saved locally.")
            except ValueError as error:
                st.error(str(error))

    measurements = list_body_measurements(60)
    if measurements:
        latest = measurements[0]
        measurement_metrics = st.columns(5)
        for column, label, key, unit in zip(
            measurement_metrics,
            ["WEIGHT", "HEIGHT", "CHEST", "WAIST", "HIPS"],
            ["weight_kg", "height_cm", "chest_cm", "waist_cm", "hips_cm"],
            ["kg", "cm", "cm", "cm", "cm"],
        ):
            value = latest.get(key)
            with column:
                st.metric(
                    label,
                    f"{float(value):.1f} {unit}" if value is not None else "—",
                )
        bmi_weight = next(
            (item["weight_kg"] for item in measurements if item["weight_kg"] is not None),
            None,
        )
        bmi_height = next(
            (item["height_cm"] for item in measurements if item["height_cm"] is not None),
            None,
        )
        if bmi_weight is not None and bmi_height is not None:
            st.metric(
                "BMI estimate · latest entered height and weight",
                f"{calculate_bmi(float(bmi_weight), float(bmi_height)):.1f}",
            )
            st.caption("BMI is a screening estimate, not a medical assessment.")
        weight_history = [
            item for item in reversed(measurements) if item["weight_kg"] is not None
        ]
        if len(weight_history) > 1:
            st.line_chart(
                {
                    "Date": [item["measured_on"] for item in weight_history],
                    "Weight (kg)": [float(item["weight_kg"]) for item in weight_history],
                },
                x="Date",
                y="Weight (kg)",
                color=current_fitness_theme()["accent_alt"],
                alt="User-entered body-weight measurements over time",
            )
    else:
        st.info("Log a measurement to see your personal body metrics, BMI estimate, and weight trend.")

    quote = MOTIVATIONAL_QUOTES[date.today().toordinal() % len(MOTIVATIONAL_QUOTES)]
    st.markdown(f"<div class='soft-panel'>“{escape(quote)}”</div>", unsafe_allow_html=True)


def render_workout_planner() -> None:
    st.markdown("<div class='section-kicker'>Built around your day</div>", unsafe_allow_html=True)
    st.title("Smart Workout Builder")
    st.write(
        "Choose a goal and available equipment. FitZyra builds a practical routine from its "
        "exercise library; it is a general template, not a medical or individualized prescription."
    )
    with st.form("workout_builder"):
        level_col, goal_col = st.columns(2)
        with level_col:
            level = st.selectbox("Experience", ["Beginner", "Intermediate", "Advanced"])
        with goal_col:
            goal = st.selectbox("Primary goal", WORKOUT_GOALS)
        venue_col, muscle_col = st.columns(2)
        with venue_col:
            venue = st.selectbox("Training space", ["Home", "Gym"])
            equipment = st.multiselect(
                "Available equipment",
                ["Bodyweight", "Dumbbells", "Resistance bands", "Gym machines"],
                default=["Bodyweight"],
            )
        with muscle_col:
            target = st.selectbox(
                "Target muscle group",
                ["Full body", "Cardio", *MUSCLE_ANATOMY],
                key="workout_target",
            )
            duration = st.select_slider(
                "Available time",
                options=[15, 20, 30, 45, 60],
                value=30,
                format_func=lambda value: f"{value} min",
            )
        exercise_selection = st.multiselect(
            "Custom exercise selection · optional",
            [exercise["name"] for exercise in EXERCISE_LIBRARY],
            default=st.session_state.get("preferred_exercises", []),
            max_selections=10,
            help="Choose up to 10 exercises. A custom selection replaces automatic muscle filtering; equipment availability still applies.",
        )
        submitted = st.form_submit_button("Generate my workout", type="primary")
    if submitted:
        st.session_state.generated_plan = build_workout_plan(
            level, goal, venue, equipment, duration, target, exercise_selection
        )
        st.session_state.plan_build_warning = (
            "None of the selected exercises match the available equipment. Update equipment or choose another exercise."
            if exercise_selection and not st.session_state.generated_plan
            else None
        )
        st.session_state.generated_plan_name = (
            f"Custom · {goal}" if exercise_selection else f"{level} · {goal}"
        )
        st.session_state.plan_preferences = {
            "level": level,
            "goal": goal,
            "venue": venue,
            "duration": duration,
            "target": target,
        }
        st.session_state.preferred_exercises = []

    plan = st.session_state.generated_plan
    if not plan:
        if st.session_state.plan_build_warning:
            st.warning(st.session_state.plan_build_warning)
        else:
            st.info("Choose your preferences and generate a plan. Select exercises for a custom routine or let FitZyra build one from your focus.")
        preferred = st.session_state.get("preferred_exercises", [])
        if preferred:
            st.caption("Queued from your library: " + ", ".join(preferred))
        return

    prefs = st.session_state.get("plan_preferences", {})
    st.markdown(
        f"### {escape(st.session_state.get('generated_plan_name', 'Your training plan'))}"
    )
    if prefs:
        st.caption(
            f"{prefs.get('duration', 30)} minutes · {prefs.get('venue', 'Home')} · "
            f"{prefs.get('target', 'Full body')} · {prefs.get('level', 'Beginner')}"
        )
    for index, exercise in enumerate(plan, start=1):
        with st.expander(f"{index}. {exercise['name']} · {exercise['muscle']}", expanded=index == 1):
            image_url = escape(exercise["image"], quote=True)
            st.markdown(
                f"<div class='exercise-image' role='img' aria-label='{escape(exercise['name'])} exercise photo' "
                f"style=\"background-image:linear-gradient(0deg,rgba(8,8,15,.94),rgba(8,8,15,.02) 80%),url('{image_url}')\">"
                f"<strong>{escape(exercise['name'])}</strong></div>",
                unsafe_allow_html=True,
            )
            st.markdown(
                f"**{exercise['planned_sets']} sets × {exercise['target_reps']} reps**"
                f" · Rest {exercise['rest_seconds']} sec"
            )
            st.markdown(f"**Posture and movement cues:** {exercise['instructions']}")
            st.markdown(f"**Common mistakes:** {exercise['mistakes']}")
            st.caption(
                f"Target: {exercise['muscle']} · Equipment: {exercise['equipment']} · "
                f"Difficulty: {exercise['difficulty']}"
            )
            st.info(
                "Beginner modification: use a lighter resistance, shorter range, or stable support."
            )
            st.warning(exercise["safety"])
    start_col, ask_col = st.columns(2)
    with start_col:
        st.button(
            "Start live workout",
            type="primary",
            width="stretch",
            on_click=start_live_workout,
        )
    with ask_col:
        st.button(
            "Ask Zyra about this plan",
            width="stretch",
            on_click=start_chat_with_question,
            args=(f"What safety tips in my uploaded guides apply to a {prefs.get('level', 'beginner')} {prefs.get('goal', 'general fitness')} workout?",),
        )


def render_live_workout() -> None:
    st.markdown("<div class='section-kicker'>Your session, your pace</div>", unsafe_allow_html=True)
    st.title("Live Workout")
    session = st.session_state.live_workout
    if not session:
        st.info("Build a workout first, then start a session here.")
        st.button("Open workout builder", on_click=navigate_to, args=("Workout Planner",))
        return
    if session.get("completed"):
        summary = st.session_state.get("last_workout_summary", {})
        if not session.get("celebrated"):
            st.balloons()
            session["celebrated"] = True
        st.markdown(
            f"<div class='dashboard-card'><div class='section-kicker'>SESSION COMPLETE</div>"
            f"<h2>{escape(summary.get('name', session['name']))}</h2>"
            f"<p>{summary.get('minutes', 0)} minutes · ~{summary.get('calories', 0)} kcal estimate · "
            f"{len(summary.get('exercises', []))} exercises recorded</p></div>",
            unsafe_allow_html=True,
        )
        st.button(
            "Start another session",
            type="primary",
            on_click=start_live_workout,
        )
        return

    render_live_clock()
    total_sets = sum(int(item["planned_sets"]) for item in session["exercises"])
    done_sets = sum(len(items) for items in session["completed_sets"].values())
    st.progress(done_sets / total_sets if total_sets else 0, text=f"{done_sets} / {total_sets} sets complete")
    current_index = int(session["index"])
    exercise = session["exercises"][current_index]
    st.markdown(f"## {current_index + 1:02d} / {len(session['exercises']):02d} · {escape(exercise['name'])}")
    image_url = escape(exercise["image"], quote=True)
    st.markdown(
        f"<div class='exercise-image live-exercise-image' role='img' "
        f"aria-label='{escape(exercise['name'])} exercise photo' "
        f"style=\"background-image:linear-gradient(0deg,rgba(8,8,15,.94),rgba(8,8,15,.02) 80%),url('{image_url}')\">"
        f"<strong>{escape(exercise['name'])}</strong></div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"<div class='dashboard-card'><span class='badge-pill'>{escape(exercise['muscle'])}</span>"
        f"<span class='badge-pill'>{escape(exercise['difficulty'])}</span>"
        f"<h3>{exercise['planned_sets']} sets × {exercise['target_reps']} reps · "
        f"{exercise['rest_seconds']} sec rest</h3>"
        f"<p>{escape(exercise['instructions'])}</p></div>",
        unsafe_allow_html=True,
    )
    st.warning(exercise["safety"])
    st.caption("Enter repetitions manually. Zyra does not automatically count reps in this session.")
    if current_index + 1 < len(session["exercises"]):
        next_exercise = session["exercises"][current_index + 1]
        st.markdown(
            f"<div class='dashboard-card next-exercise-card'><div class='section-kicker'>NEXT UP</div>"
            f"<h3>{escape(next_exercise['name'])}</h3>"
            f"<p>{escape(next_exercise['muscle'])} · {next_exercise['planned_sets']} sets × "
            f"{next_exercise['target_reps']} reps</p></div>",
            unsafe_allow_html=True,
        )
    completed_for_exercise = session["completed_sets"].get(exercise["name"], [])
    set_col, reps_col, complete_col = st.columns([1, 1, 1.3])
    next_set = min(
        (
            number
            for number in range(1, int(exercise["planned_sets"]) + 1)
            if number not in [item["set"] for item in completed_for_exercise]
        ),
        default=None,
    )
    with set_col:
        st.metric("Set", f"{next_set or exercise['planned_sets']} / {exercise['planned_sets']}")
    with reps_col:
        reps = st.number_input(
            "Reps completed",
            min_value=1,
            max_value=100,
            value=int(exercise["target_reps"]),
            key=f"live_reps_{current_index}_{next_set or 1}",
        )
    with complete_col:
        st.markdown("<br>", unsafe_allow_html=True)
        st.button(
            "Complete set",
            disabled=next_set is None or session.get("status") != "running",
            width="stretch",
            on_click=complete_live_set,
            args=(exercise["name"], next_set or 1, int(reps)),
        )
    nav_cols = st.columns(4)
    with nav_cols[0]:
        st.button(
            "← Previous",
            disabled=current_index == 0,
            on_click=update_live_index,
            args=(-1,),
        )
    with nav_cols[1]:
        st.button(
            "Next →",
            disabled=current_index >= len(session["exercises"]) - 1,
            on_click=update_live_index,
            args=(1,),
        )
    with nav_cols[2]:
        if session.get("status") == "running":
            st.button("Pause", on_click=pause_live_workout, width="stretch")
        else:
            st.button("Resume", on_click=resume_live_workout, width="stretch")
    with nav_cols[3]:
        st.button("Finish session", type="primary", on_click=finish_live_workout, width="stretch")
    session["notes"] = st.text_area(
        "Session note",
        value=session.get("notes", ""),
        max_chars=2000,
        key="live_session_note",
        placeholder="How did the session feel?",
    )


def open_library_search(exercise_name: str) -> None:
    st.session_state.workout_search = exercise_name
    st.session_state.workout_category = "All"
    st.session_state.current_page = "Exercise Library"


def select_muscle(muscle: str) -> None:
    st.session_state.muscle_map_target = muscle


def plan_for_muscle(muscle: str) -> None:
    profile = MUSCLE_ANATOMY[muscle]
    st.session_state.preferred_exercises = profile["library_exercises"].copy()
    st.session_state.workout_target = muscle
    st.session_state.current_page = "Workout Planner"


def render_muscle_map() -> None:
    st.markdown("<div class='section-kicker'>Explore anatomy · train with precision</div>", unsafe_allow_html=True)
    st.title("Interactive Muscle Map")
    st.caption("Original illustrative vector anatomy for education; not a medical reference.")
    aliases = {
        "Chest": "Chest / Pectorals",
        "Back": "Upper Back",
        "Shoulders": "Front Deltoids",
        "Abs": "Upper Abs",
        "Quads": "Quadriceps",
    }
    previous = st.session_state.get("muscle_map_target")
    if previous not in MUSCLE_ANATOMY:
        st.session_state.muscle_map_target = aliases.get(previous, "Chest / Pectorals")
    selected = st.selectbox(
        "Choose a muscle group",
        list(MUSCLE_ANATOMY),
        key="muscle_map_target",
    )
    map_col, details_col = st.columns([1.1, 1])
    with map_col:
        st.markdown(render_anatomy_svg(selected), unsafe_allow_html=True)
    with details_col:
        profile = MUSCLE_ANATOMY[selected]
        st.markdown(
            f"<div class='dashboard-card anatomy-detail-card'><div class='section-kicker'>SELECTED MUSCLE</div>"
            f"<h2>{escape(selected)}</h2><p>{escape(profile['location'])}</p>"
            f"<p><strong>Primary:</strong> {escape(profile['primary'])}</p>"
            f"<p><strong>Secondary:</strong> {escape(profile['secondary'])}</p></div>",
            unsafe_allow_html=True,
        )
    st.markdown("### Exercise progression")
    dose = {
        "Beginner": ("2 sets", "8–10 reps", "60–90 sec"),
        "Intermediate": ("3 sets", "8–12 reps", "75–90 sec"),
        "Advanced": ("3 sets", "6–10 reps", "90–120 sec"),
    }
    tier_columns = st.columns(3)
    for column, level in zip(tier_columns, dose):
        exercise_name, equipment = profile["levels"][level]
        with column:
            st.markdown(
                f"<div class='dashboard-card anatomy-tier'><div class='section-kicker'>{level.upper()}</div>"
                f"<h3>{escape(exercise_name)}</h3><p>{dose[level][0]} · {dose[level][1]}</p>"
                f"<span class='badge-pill'>Rest {dose[level][2]}</span>"
                f"<p>Equipment: {escape(equipment)}</p></div>",
                unsafe_allow_html=True,
            )
    instructions_col, posture_col = st.columns(2)
    with instructions_col:
        st.markdown(f"**Movement instructions:** {profile['instructions']}")
        st.markdown(f"**Common mistakes:** {profile['mistakes']}")
    with posture_col:
        st.markdown(f"**Posture guidance:** {profile['posture']}")
        st.markdown(f"**Beginner modification:** {profile['modification']}")

    with st.expander("Choose from all 23 muscle groups"):
        for label, views in (
            ("FRONT · ANTERIOR", {"front", "both"}),
            ("BACK · POSTERIOR", {"back", "both"}),
        ):
            st.markdown(f"**{label}**")
            choices = [
                name
                for name, item in MUSCLE_ANATOMY.items()
                if item["view"] in views
            ]
            for start in range(0, len(choices), 4):
                button_columns = st.columns(4)
                for column, name in zip(button_columns, choices[start : start + 4]):
                    with column:
                        st.button(
                            name,
                            key=f"muscle_select_{label}_{name}",
                            type="primary" if name == selected else "secondary",
                            width="stretch",
                            on_click=select_muscle,
                            args=(name,),
                        )

    st.markdown("### Matched exercise library")
    library_columns = st.columns(min(3, len(profile["library_exercises"])))
    for column, name in zip(library_columns, profile["library_exercises"]):
        with column:
            st.button(
                f"Browse {name}",
                key=f"muscle_exercise_{selected}_{name}",
                width="stretch",
                on_click=open_library_search,
                args=(name,),
            )
    st.button(
        "Build a workout for this muscle",
        type="primary",
        on_click=plan_for_muscle,
        args=(selected,),
        key=f"muscle_plan_{selected}",
    )


def render_form_analyzer() -> None:
    st.markdown("<div class='section-kicker'>Real-time pose landmarks · device-side</div>", unsafe_allow_html=True)
    st.title("AI Camera Form Assistant")
    st.markdown(
        "<div class='soft-panel'>FitZyra uses MediaPipe Pose Landmarker in your browser for basic squat "
        "landmark tracking and rep estimates. Camera video and landmarks are not saved or sent to the "
        "backend. The model files are downloaded from Google's MediaPipe host when you start analysis. "
        "This is an educational estimate—not a diagnosis or substitute for coaching.</div>",
        unsafe_allow_html=True,
    )
    consent = st.checkbox(
        "I understand and consent to activate my camera only when I press Start inside the analyzer.",
        key="form_camera_consented",
    )
    if not consent:
        st.info("Camera remains off until you provide consent and start it.")
        return
    result = FORM_ANALYZER_COMPONENT(
        key="zyra_form_analyzer",
        default=None,
    )
    if isinstance(result, dict):
        event_id = result.get("id")
        if event_id and event_id != st.session_state.get("last_form_event_id"):
            st.session_state.last_form_event_id = event_id
            if result.get("kind") == "error":
                st.error(result.get("message", "The camera analyzer could not start."))
    st.caption(
        "Use a well-lit area, keep your full body in view, and stop if movement causes pain, "
        "dizziness, or unusual discomfort. Browser camera access requires localhost or HTTPS."
    )


def log_water_glass() -> None:
    add_water_glasses(1)


def reset_water_tracker() -> None:
    set_water_glasses(0)


def save_meal_idea(meal: str, selection: str) -> None:
    add_journal_entry(
        "note",
        f"Meal idea · {meal}",
        f"Planned: {selection}",
    )


def render_nutrition() -> None:
    st.markdown("<div class='section-kicker'>Fuel and hydration · no extreme plans</div>", unsafe_allow_html=True)
    st.title("Nutrition Center")
    st.write(
        "General food education only. Nutrition needs vary; consult a registered dietitian or "
        "qualified clinician for advice tailored to your health."
    )
    st.markdown("### Daily meal and macro log")
    st.caption(
        "Log estimates you provide; these values are not calculated or verified by FitZyra."
    )
    with st.form("meal_log_form"):
        meal_date = st.date_input("Log date", value=date.today(), key="meal_log_date")
        meal_col, food_col = st.columns([1, 2])
        with meal_col:
            logged_meal = st.selectbox(
                "Meal",
                ["Breakfast", "Lunch", "Dinner", "Snack"],
                key="meal_log_type",
            )
        with food_col:
            food_name = st.text_input(
                "Food or meal", max_chars=160, key="meal_log_food"
            )
        calorie_col, protein_col, carb_col, fat_col = st.columns(4)
        with calorie_col:
            logged_calories = st.number_input(
                "Calories · kcal", min_value=0.0, max_value=10000.0,
                value=0.0, step=10.0, key="meal_log_calories",
            )
        with protein_col:
            logged_protein = st.number_input(
                "Protein · g", min_value=0.0, max_value=1000.0,
                value=0.0, step=1.0, key="meal_log_protein",
            )
        with carb_col:
            logged_carbs = st.number_input(
                "Carbohydrates · g", min_value=0.0, max_value=1000.0,
                value=0.0, step=1.0, key="meal_log_carbs",
            )
        with fat_col:
            logged_fat = st.number_input(
                "Fat · g", min_value=0.0, max_value=1000.0,
                value=0.0, step=1.0, key="meal_log_fat",
            )
        save_meal = st.form_submit_button("Add meal to log", type="primary")
    if save_meal:
        try:
            add_meal_entry(
                meal_date,
                logged_meal,
                food_name,
                logged_calories,
                logged_protein,
                logged_carbs,
                logged_fat,
            )
            st.success("Meal saved to your local nutrition log.")
        except ValueError as error:
            st.error(str(error))
    daily_macros = get_daily_macros(meal_date)
    macro_columns = st.columns(4)
    for column, label, value, unit in zip(
        macro_columns,
        ["Calories", "Protein", "Carbohydrates", "Fat"],
        [
            daily_macros["calories"],
            daily_macros["protein_g"],
            daily_macros["carbs_g"],
            daily_macros["fat_g"],
        ],
        ["kcal", "g", "g", "g"],
    ):
        with column:
            st.metric(label, f"{value:.0f} {unit}", border=True)
    meal_entries = list_meal_entries(meal_date)
    if meal_entries:
        for entry in meal_entries:
            st.markdown(
                f"**{escape(entry['meal_type'])} · {escape(entry['food_name'])}**  \n"
                f"{entry['calories']:.0f} kcal · P {entry['protein_g']:.1f} g · "
                f"C {entry['carbs_g']:.1f} g · F {entry['fat_g']:.1f} g"
            )
    else:
        st.caption("No meals recorded for this date yet.")

    water_goal = int(get_setting("daily_water_goal_glasses", "8"))
    goal_col, note_col = st.columns([1, 2])
    with goal_col:
        water_goal = st.number_input(
            "Your water reminder goal · glasses",
            min_value=1,
            max_value=30,
            value=max(1, min(30, water_goal)),
            key="water_goal_input",
        )
        set_setting("daily_water_goal_glasses", str(int(water_goal)))
    with note_col:
        glasses = get_water_glasses()
        st.markdown(
            f"<div class='dashboard-card'><div class='section-kicker'>TODAY'S WATER LOG</div>"
            f"<div class='neon-number'>{glasses} / {int(water_goal)}</div>"
            f"<p>This is your personal reminder tracker, not a prescribed hydration target.</p></div>",
            unsafe_allow_html=True,
        )
        st.progress(min(1.0, glasses / water_goal))
        add_col, reset_col = st.columns(2)
        with add_col:
            st.button("＋ Add one glass", key="water_add", on_click=log_water_glass)
        with reset_col:
            st.button("Reset today", key="water_reset", on_click=reset_water_tracker)

    st.markdown("### Protein guide")
    protein_cols = st.columns(3)
    for column, title, description in zip(
        protein_cols,
        ["Plant-based", "Dairy & eggs", "Fish & meat"],
        [
            "Beans, lentils, tofu, tempeh, peas, nuts, and seeds.",
            "Milk, yogurt, cottage cheese, and eggs.",
            "Fish, poultry, and lean meat can be options for people who eat them.",
        ],
    ):
        with column:
            render_card("✦", title, description, "FOOD EXAMPLES")
    st.caption(
        "Protein needs are individual; these are food examples, not a recommended amount or meal plan."
    )

    st.markdown("### Meal planner")
    meals = {
        "Breakfast": ["Oats with yogurt and fruit", "Eggs or tofu with whole-grain toast", "Bean and vegetable wrap"],
        "Lunch": ["Lentil bowl with rice and vegetables", "Tofu or chicken grain bowl", "Bean salad with whole-grain bread"],
        "Dinner": ["Vegetable and bean chili", "Fish or tofu with potatoes and greens", "Chickpea curry with rice"],
        "Snack": ["Fruit with yogurt", "Roasted chickpeas", "A small handful of nuts with fruit"],
    }
    meal_col, food_col = st.columns([1, 2])
    with meal_col:
        meal = st.selectbox("Meal", list(meals), key="meal_type")
    with food_col:
        meal_idea = st.selectbox(
            "Choose a balanced meal idea",
            meals[meal],
            key=f"meal_idea_{meal}",
        )
    if st.button("Save meal idea to journal", key="save_meal_idea"):
        save_meal_idea(meal, meal_idea)
        st.success("Meal idea saved in your private journal.")

    food_search = st.text_input("Search food examples", key="nutrition_search")
    food_examples = [
        "Lentils", "Beans", "Tofu", "Yogurt", "Eggs", "Oats", "Brown rice",
        "Leafy vegetables", "Fruit", "Nuts", "Seeds", "Fish",
    ]
    matches = [
        item for item in food_examples
        if food_search.casefold() in item.casefold()
    ] if food_search else food_examples
    st.caption("Food examples: " + (", ".join(matches) if matches else "No matches; try another search."))
    st.markdown("### Ask Zyra about nutrition")
    st.caption("Nutrition answers still use your uploaded documents; upload a trusted nutrition guide for document-grounded answers.")
    st.button(
        "Ask about my uploaded nutrition guide",
        key="nutrition_ask_zyra",
        on_click=start_chat_with_question,
        args=("What nutrition guidance is available in my uploaded documents?", "documents"),
    )

    st.markdown("### Body and energy estimates")
    st.caption(
        "These are general estimates, not diagnoses or personalized medical advice."
    )
    bmi_tab, calorie_tab = st.tabs(["BMI calculator", "Daily calorie estimate"])
    with bmi_tab:
        weight_col, height_col = st.columns(2)
        with weight_col:
            bmi_weight = st.number_input(
                "Weight · kg",
                min_value=10.0,
                max_value=300.0,
                value=65.0,
                step=0.5,
                key="bmi_weight_kg",
            )
        with height_col:
            bmi_height = st.number_input(
                "Height · cm",
                min_value=100.0,
                max_value=250.0,
                value=165.0,
                step=1.0,
                key="bmi_height_cm",
            )
        bmi = calculate_bmi(bmi_weight, bmi_height)
        if bmi < 18.5:
            bmi_category = "Below the typical adult range"
        elif bmi < 25:
            bmi_category = "Within the typical adult range"
        elif bmi < 30:
            bmi_category = "Above the typical adult range"
        else:
            bmi_category = "High adult screening range"
        result_col, category_col = st.columns(2)
        with result_col:
            st.metric("BMI estimate", f"{bmi:.1f}", border=True)
        with category_col:
            st.metric("Screening range", bmi_category, border=True)
        st.caption(
            "Adult BMI is a screening measure, not a diagnosis. It is not intended for "
            "children or pregnancy and may not suit every individual."
        )

    with calorie_tab:
        weight_col, height_col, age_col = st.columns(3)
        with weight_col:
            calorie_weight = st.number_input(
                "Weight · kg",
                min_value=10.0,
                max_value=300.0,
                value=65.0,
                step=0.5,
                key="calorie_weight_kg",
            )
        with height_col:
            calorie_height = st.number_input(
                "Height · cm",
                min_value=100.0,
                max_value=250.0,
                value=165.0,
                step=1.0,
                key="calorie_height_cm",
            )
        with age_col:
            age = st.number_input(
                "Age · years",
                min_value=18,
                max_value=100,
                value=30,
                key="calorie_age_years",
            )
        formula_sex = st.selectbox(
            "Sex used by the equation",
            ["female", "male"],
            format_func={
                "female": "Female equation constant",
                "male": "Male equation constant",
            }.get,
            key="calorie_formula_sex",
            help="Mifflin–St Jeor uses different constants; choose the one appropriate for the equation.",
        )
        activity_levels = {
            "Sedentary · little structured exercise": 1.2,
            "Lightly active · 1–3 days per week": 1.375,
            "Moderately active · 3–5 days per week": 1.55,
            "Very active · 6–7 days per week": 1.725,
        }
        activity = st.selectbox(
            "Typical activity",
            list(activity_levels),
            key="calorie_activity_level",
        )
        resting, maintenance = estimate_daily_calories(
            calorie_weight,
            calorie_height,
            int(age),
            formula_sex,
            activity_levels[activity],
        )
        resting_col, maintenance_col = st.columns(2)
        with resting_col:
            st.metric("Estimated resting energy", f"{resting:,} kcal/day", border=True)
        with maintenance_col:
            st.metric(
                "Estimated maintenance energy",
                f"{maintenance:,} kcal/day",
                border=True,
            )
        st.caption(
            "Mifflin–St Jeor estimates are approximate and do not prescribe a calorie "
            "target. Needs vary; consult a registered dietitian or clinician for guidance."
        )


def render_equipment_guide() -> None:
    st.markdown("<div class='section-kicker'>Know your gym floor</div>", unsafe_allow_html=True)
    st.title("Gym Equipment Guide")
    st.write("Learn basic purpose and safety checks. Ask gym staff for a demonstration before using unfamiliar equipment.")
    for start in range(0, len(EQUIPMENT_GUIDE), 3):
        columns = st.columns(3)
        for index, (column, item) in enumerate(zip(columns, EQUIPMENT_GUIDE[start : start + 3])):
            name, purpose, target, safety, icon = item
            with column:
                image = EXERCISE_LIBRARY[(start + index) % len(EXERCISE_LIBRARY)]["image"]
                st.markdown(
                    f"<div class='exercise-image' role='img' aria-label='{escape(name)} equipment image placeholder' "
                    f"style=\"background-image:linear-gradient(0deg,rgba(8,8,15,.95),rgba(8,8,15,.06) 80%),url('{escape(image, quote=True)}')\">"
                    f"<strong>{icon} &nbsp; {escape(name)}</strong></div>",
                    unsafe_allow_html=True,
                )
                st.write(purpose)
                st.caption(f"Targets: {target}")
                with st.expander(f"Use {name} safely"):
                    st.write(safety)
                st.button(
                    "Find related exercises",
                    key=f"equipment_exercises_{start}_{index}",
                    on_click=open_library_search,
                    args=(name,),
                )


def render_recovery() -> None:
    st.markdown("<div class='section-kicker'>Reset, restore, return</div>", unsafe_allow_html=True)
    st.title("Recovery Center")
    st.write("Recovery can include rest, easy movement, regular meals, sleep, and gentle mobility.")
    left, right = st.columns(2)
    with left:
        st.markdown("### Dynamic warm-up")
        for item, duration in [
            ("Easy marching", "1 minute"),
            ("Shoulder rolls and arm circles", "1 minute"),
            ("Supported small leg swings", "1 minute"),
            ("Easy side steps", "1 minute"),
        ]:
            st.markdown(f"- **{item}** · {duration}")
        st.button("Open full warm-up", key="recovery_warmup", on_click=navigate_to, args=("Warm-up",))
    with right:
        st.markdown("### Post-workout cooldown")
        st.markdown(
            "- Walk slowly until breathing settles.\n"
            "- Try a gentle calf or hamstring stretch.\n"
            "- Breathe normally; do not bounce or force a stretch."
        )
        st.button(
            "Open cooldown and stretching",
            key="recovery_stretching",
            on_click=navigate_to,
            args=("Cool-down & Stretching",),
        )

    st.markdown("### Breathing reset")
    if st.button("Start 60-second breathing timer", key="start_breathing"):
        st.session_state.breathing_until = time.time() + 60
    if st.button("Stop breathing timer", key="stop_breathing"):
        st.session_state.breathing_until = None
    render_breathing_timer()

    st.markdown("### Recovery timer")
    timer_start, timer_stop = st.columns(2)
    with timer_start:
        if st.button("Start 5-minute recovery", key="start_recovery_timer"):
            st.session_state.recovery_until = time.time() + 300
    with timer_stop:
        if st.button("Stop recovery timer", key="stop_recovery_timer"):
            st.session_state.recovery_until = None
    render_recovery_timer()

    st.markdown("### Rest-day signal")
    st.markdown(
        "<div class='soft-panel'>A rest day is a valid part of a routine. Consider easy movement "
        "only if it feels comfortable. Stop and seek qualified advice for persistent pain or concerning symptoms.</div>",
        unsafe_allow_html=True,
    )


def render_challenges() -> None:
    st.markdown("<div class='section-kicker'>Make consistency visible</div>", unsafe_allow_html=True)
    st.title("Fitness Challenges")
    challenge = st.selectbox(
        "Choose a challenge",
        list(CHALLENGE_OPTIONS),
        key="active_challenge",
    )
    set_setting("active_challenge", challenge)
    start_key = f"challenge_start:{challenge}"
    start_date = get_setting(start_key, "")
    if not start_date:
        start_date = date.today().isoformat()
        set_setting(start_key, start_date)
    checkins = get_challenge_dates(challenge)
    challenge_length = CHALLENGE_OPTIONS[challenge]
    days_logged = len([day for day in checkins if start_date <= day <= date.today().isoformat()])
    st.markdown(
        f"<div class='dashboard-card'><div class='section-kicker'>YOUR JOURNEY</div>"
        f"<h2>{escape(challenge)}</h2><p>{days_logged} of {challenge_length} daily check-ins</p></div>",
        unsafe_allow_html=True,
    )
    st.progress(min(1.0, days_logged / challenge_length))
    today = date.today().isoformat()
    if today in checkins and start_date <= today:
        st.success("Today's check-in is complete. Nice work showing up.")
    else:
        st.button(
            "Complete today's check-in",
            key="challenge_checkin",
            type="primary",
            on_click=complete_challenge_day,
            args=(challenge,),
        )
    restart_col, badge_col = st.columns([1, 2])
    with restart_col:
        if st.button("Restart challenge", key="restart_challenge"):
            set_setting(start_key, today)
            st.rerun()
    with badge_col:
        if days_logged >= challenge_length:
            st.markdown("<span class='badge-pill'>✦ Challenge complete</span>", unsafe_allow_html=True)
        elif days_logged >= 3:
            st.markdown("<span class='badge-pill'>✦ Three check-ins</span>", unsafe_allow_html=True)
        else:
            st.caption("Log a day when you complete an activity that feels right for you.")
    st.markdown("### Challenge menu")
    challenge_cards = st.columns(4)
    for column, name, length in zip(challenge_cards, CHALLENGE_OPTIONS, CHALLENGE_OPTIONS.values()):
        with column:
            render_card("✧", name, f"{length}-day, self-paced progress tracker.", "OPTIONAL")
    st.caption("No streak penalty: skip days when you need rest and continue when ready.")


def render_journal() -> None:
    st.markdown("<div class='section-kicker'>Your progress, privately saved</div>", unsafe_allow_html=True)
    st.title("Fitness Journal")
    st.caption("Workout logs, challenge check-ins, favorites, and journal notes are stored locally in the project database.")
    log_tab, journal_tab, history_tab = st.tabs(["Log a workout", "Journal notes", "Workout history"])
    with log_tab:
        with st.form("manual_workout_log"):
            workout_name = st.text_input("Workout name", placeholder="e.g. Full-body starter")
            workout_minutes = st.number_input("Duration · minutes", min_value=1, max_value=300, value=20)
            workout_calories = st.number_input(
                "Optional calorie estimate", min_value=0, max_value=3000, value=0,
                help="Leave at 0 if you do not want to record an estimate.",
            )
            workout_notes = st.text_area("Exercises or notes", max_chars=2000)
            save_workout = st.form_submit_button("Save workout log", type="primary")
        if save_workout:
            if not workout_name.strip():
                st.error("Enter a workout name.")
            else:
                add_workout_log(
                    workout_name,
                    int(workout_minutes),
                    int(workout_calories),
                    [{"name": workout_notes[:2000]}] if workout_notes.strip() else [],
                    workout_notes,
                )
                st.success("Workout saved to your local history.")

    with journal_tab:
        with st.form("journal_entry_form", clear_on_submit=True):
            entry_type = st.selectbox("Entry type", ["note", "progress", "workout"])
            title = st.text_input("Title", max_chars=120)
            body = st.text_area("Your note", max_chars=4000)
            submitted = st.form_submit_button("Save journal entry", type="primary")
        if submitted:
            if not title.strip() or not body.strip():
                st.error("Add a title and a note before saving.")
            else:
                add_journal_entry(entry_type, title, body)
                st.success("Your note was saved locally.")
        for entry in list_journal_entries(30):
            with st.expander(f"{entry['title']} · {entry['created_at'][:10]}"):
                st.write(entry["body"])
                st.caption(entry["entry_type"].title())
                st.button(
                    "Delete entry",
                    key=f"delete_journal_{entry['id']}",
                    on_click=delete_journal_entry,
                    args=(entry["id"],),
                )

    with history_tab:
        logs = list_workout_logs(100)
        if not logs:
            st.info("Completed live sessions and manual logs appear here.")
        for index, entry in enumerate(logs):
            with st.expander(
                f"{entry['workout_name']} · {entry['completed_at'][:16].replace('T', ' ')}"
            ):
                st.markdown(
                    f"**{entry['duration_minutes']} min** · "
                    f"~{entry['calories_estimate']} kcal estimate"
                )
                if entry["notes"]:
                    st.write(entry["notes"])
                for item in entry["exercises"]:
                    if item.get("name"):
                        st.caption(
                            f"{item['name']} · {item.get('sets_completed', 0)} sets completed"
                        )


def _render_video_collection(kind: str) -> None:
    filter_col, query_col, sort_col = st.columns([1, 2, 1])
    with filter_col:
        muscle_filter = st.selectbox(
            "Muscle group",
            ["All", *MUSCLE_ANATOMY.keys()],
            key=f"video_muscle_{kind}",
        )
    with query_col:
        query = st.text_input(
            "Search videos",
            placeholder="Search title, description, or tags",
            key=f"video_search_{kind}",
        )
    with sort_col:
        sort = st.selectbox(
            "Sort",
            ["newest", "oldest"],
            format_func=lambda value: value.capitalize(),
            key=f"video_sort_{kind}",
        )
    category_col, difficulty_col = st.columns(2)
    with category_col:
        category = st.selectbox(
            "Category",
            ["All", "Exercise demonstration", "Workout clip", "Form reference", "Other"],
            key=f"video_category_{kind}",
        )
    with difficulty_col:
        difficulty = st.selectbox(
            "Difficulty",
            ["All", "Beginner", "Intermediate", "Advanced"],
            key=f"video_difficulty_{kind}",
        )
    try:
        videos = list_videos(
            kind=kind,
            q=query.strip(),
            muscle_group="" if muscle_filter == "All" else muscle_filter,
            category="" if category == "All" else category,
            difficulty="" if difficulty == "All" else difficulty,
            sort=sort,
        )
    except APIClientError as error:
        st.error(str(error))
        return
    if not videos:
        st.info("No videos match these filters yet.")
        return
    for start in range(0, len(videos), 2):
        columns = st.columns(2)
        for column, video in zip(columns, videos[start : start + 2]):
            with column:
                with st.container(border=True):
                    st.video(
                        f"{API_BASE_URL}/api/videos/{video['id']}/stream",
                        alt=f"{video['title']} fitness video",
                    )
                    st.markdown(f"#### {escape(video['title'])}")
                    st.caption(
                        f"{escape(video['kind'].capitalize())} · "
                        f"{escape(video['muscle_group'] or 'General fitness')} · "
                        f"{escape(video['difficulty'])} · "
                        f"{video['size_bytes'] / (1024 * 1024):.1f} MB"
                    )
                    if video["description"]:
                        st.write(video["description"])
                    if video["tags"]:
                        st.caption("Tags: " + ", ".join(escape(tag) for tag in video["tags"]))
                    action_col, delete_col = st.columns([1, 1])
                    with action_col:
                        st.link_button(
                            "Download",
                            f"{API_BASE_URL}/api/videos/{video['id']}/download",
                            width="stretch",
                        )
                    with delete_col:
                        confirm_delete = st.checkbox(
                            "Confirm delete",
                            key=f"confirm_delete_video_{video['id']}",
                        )
                        if st.button(
                            "Delete",
                            key=f"delete_video_{video['id']}",
                            disabled=not confirm_delete,
                            width="stretch",
                        ):
                            try:
                                delete_video(str(video["id"]))
                                st.success("Video removed from your library.")
                                st.rerun()
                            except APIClientError as error:
                                st.error(str(error))


def render_video_studio() -> None:
    st.markdown(
        "<div class='section-kicker'>Create a coaching visual</div>",
        unsafe_allow_html=True,
    )
    st.title("FitZyra AI Video Studio")
    st.write(
        "Create a short exercise demonstration through a real queued video-generation provider. "
        "Generated movement is illustrative and may contain form inaccuracies."
    )
    try:
        limits = get_video_limits()
    except APIClientError as error:
        st.error(f"FastAPI video service is unavailable: {error}")
        return
    st.caption(
        f"Provider: {limits['generation_provider']} · model: {limits['generation_model']} · "
        "generation may incur provider charges."
    )
    st.warning(
        "The exercise prompt and selected options are sent to the external provider. "
        "Do not include personal or sensitive information. Review the provider's current "
        "billing and data-handling terms before generating."
    )
    if not limits.get("generation_available"):
        st.info(
            "Generation is disabled until the backend owner configures FAL_KEY in the project .env."
        )
    with st.form("zyra_video_generation_form"):
        exercise_name = st.text_input(
            "Exercise to demonstrate",
            value="Bodyweight squat",
            max_chars=120,
            key="video_exercise_name",
        )
        muscle_col, type_col, level_col = st.columns(3)
        with muscle_col:
            muscle_group = st.selectbox(
                "Target muscle group",
                list(MUSCLE_ANATOMY),
                key="video_target_muscle",
            )
        with type_col:
            exercise_type = st.selectbox(
                "Exercise type",
                ["Strength", "Bodyweight", "Cardio", "Mobility", "Flexibility"],
                key="video_exercise_type",
            )
        with level_col:
            fitness_level = st.selectbox(
                "Fitness level",
                ["Beginner", "Intermediate", "Advanced"],
                key="video_fitness_level",
            )
        angle_col, style_col, length_col = st.columns(3)
        with angle_col:
            camera_angle = st.selectbox(
                "Camera angle",
                ["Front view", "Side view", "Three-quarter view", "Close-up"],
                key="video_camera_angle",
            )
        with style_col:
            video_style = st.selectbox(
                "Visual style",
                ["Realistic gym demo", "Clean instructional", "3D anatomy animation"],
                key="video_visual_style",
            )
        with length_col:
            duration = st.selectbox(
                "Duration",
                [4, 6, 8],
                index=2,
                format_func=lambda value: f"{value} seconds",
                key="video_duration",
            )
        ratio_col, resolution_col = st.columns(2)
        with ratio_col:
            aspect_ratio = st.selectbox(
                "Video orientation",
                ["16:9", "9:16"],
                key="video_aspect_ratio",
            )
        with resolution_col:
            resolution = st.selectbox(
                "Resolution",
                ["720p", "1080p"],
                key="video_resolution",
            )
        custom_prompt = st.text_area(
            "Optional extra direction",
            max_chars=500,
            placeholder="For example: show a clear side view and a controlled tempo.",
            key="video_custom_prompt",
        )
        acknowledge_cost = st.checkbox(
            "I understand this sends a prompt to an external provider and may incur charges.",
            key="acknowledge_video_cost",
        )
        submit_generation = st.form_submit_button(
            "Generate exercise video", type="primary", disabled=not limits.get("generation_available")
        )
    if submit_generation:
        if not acknowledge_cost:
            st.error("Confirm the provider disclosure before generating.")
        elif not exercise_name.strip():
            st.error("Enter an exercise name.")
        else:
            payload = {
                "exercise_name": exercise_name.strip(),
                "muscle_group": muscle_group,
                "fitness_level": fitness_level,
                "exercise_type": exercise_type,
                "camera_angle": camera_angle,
                "style": video_style,
                "duration_seconds": duration,
                "aspect_ratio": aspect_ratio,
                "resolution": resolution,
                "custom_prompt": custom_prompt.strip(),
            }
            try:
                with st.spinner("Submitting your video job to the provider queue..."):
                    job = create_video_job(payload)
                if job["status"] == "failed":
                    st.error(str(job.get("error") or "The provider could not accept this job."))
                else:
                    st.success(f"Video job queued · provider job ID: {job['provider_job_id']}")
            except (APIClientError, KeyError) as error:
                st.error(f"Could not submit the video job: {error}")

    st.markdown("### Generation jobs")
    try:
        jobs = get_video_jobs()
    except APIClientError as error:
        st.warning(f"Could not load previous jobs: {error}")
        return
    if not jobs:
        st.caption("Your generation jobs will appear here.")
        return
    for job in jobs:
        with st.container(border=True):
            st.markdown(f"#### {escape(job['exercise_name'])} · {escape(job['status'].capitalize())}")
            st.caption(
                f"Target: {escape(job['muscle_group'])} · "
                f"{job['duration_seconds']} seconds · {escape(job['resolution'])} · "
                f"Created {escape(job['created_at'])}"
            )
            if job.get("provider_job_id"):
                st.caption(f"Provider job ID: `{escape(job['provider_job_id'])}`")
            if job["status"] == "queued":
                queue_text = (
                    f"Queue position: {job['queue_position']}"
                    if job.get("queue_position") is not None
                    else "Waiting in the provider queue."
                )
                st.info(queue_text)
            elif job["status"] == "processing":
                st.info("The provider is generating this video.")
            if job["status"] in {"queued", "processing"}:
                if st.button("Refresh job status", key=f"refresh_video_job_{job['id']}"):
                    try:
                        with st.spinner("Checking the provider queue..."):
                            refresh_video_job(str(job["id"]))
                        st.rerun()
                    except APIClientError as error:
                        st.error(str(error))
            elif job["status"] == "completed":
                st.video(
                    f"{API_BASE_URL}/api/video-jobs/{job['id']}/preview",
                    alt=f"Generated {job['exercise_name']} demonstration",
                )
                st.link_button(
                    "Download video",
                    f"{API_BASE_URL}/api/video-jobs/{job['id']}/download",
                )
                if job.get("saved_video_id"):
                    st.success("Saved in My Fitness Videos · AI-generated demos.")
                elif st.button("Save to my video library", key=f"save_video_job_{job['id']}"):
                    try:
                        save_video_job(str(job["id"]))
                        st.success("Saved in My Fitness Videos.")
                        st.rerun()
                    except APIClientError as error:
                        st.error(str(error))
            elif job["status"] == "failed":
                st.error(str(job.get("error") or "Video generation failed."))
                confirm_retry = st.checkbox(
                    "I understand retrying may incur a new charge.",
                    key=f"ack_retry_video_{job['id']}",
                )
                if st.button(
                    "Retry generation",
                    key=f"retry_video_job_{job['id']}",
                    disabled=not confirm_retry or not limits.get("generation_available"),
                ):
                    try:
                        retry_video_job(str(job["id"]))
                        st.success("A new provider job was submitted.")
                        st.rerun()
                    except APIClientError as error:
                        st.error(str(error))


def render_video_library() -> None:
    st.markdown(
        "<div class='section-kicker'>Your local media collection</div>",
        unsafe_allow_html=True,
    )
    st.title("My Fitness Videos")
    st.write(
        "Uploads and saved AI demonstrations are stored locally in separate collections. "
        "Only use this app on a trusted local machine; it has no account-level authentication."
    )
    try:
        limits = get_video_limits()
    except APIClientError as error:
        st.error(f"FastAPI video service is unavailable: {error}")
        return
    max_upload_mb = max(1, limits["max_upload_bytes"] // (1024 * 1024))
    with st.expander("Upload a personal video", expanded=False):
        with st.form("personal_video_upload_form"):
            uploaded_file = st.file_uploader(
                f"Choose MP4, MOV, or WebM · max {max_upload_mb} MB",
                type=["mp4", "mov", "webm"],
                key="fitness_video_upload",
            )
            title = st.text_input(
                "Title", max_chars=120, key="fitness_video_title"
            )
            description = st.text_area(
                "Description", max_chars=1000, key="fitness_video_description"
            )
            muscle_group = st.selectbox(
                "Muscle group",
                ["General", *MUSCLE_ANATOMY.keys()],
                key="fitness_video_muscle",
            )
            category = st.selectbox(
                "Category",
                ["Exercise demonstration", "Workout clip", "Form reference", "Other"],
                key="fitness_video_category",
            )
            difficulty = st.selectbox(
                "Difficulty",
                ["Beginner", "Intermediate", "Advanced"],
                key="fitness_video_difficulty",
            )
            tags = st.text_input(
                "Tags · comma separated", max_chars=500, key="fitness_video_tags"
            )
            permission = st.checkbox(
                "I own this video or have permission to store it.",
                key="fitness_video_permission",
            )
            submit_upload = st.form_submit_button(
                "Upload to local library", type="primary"
            )
        if submit_upload:
            if uploaded_file is None:
                st.error("Choose a video before uploading.")
            elif not permission:
                st.error("Confirm you have permission to store this video.")
            elif uploaded_file.size > limits["max_upload_bytes"]:
                st.error(f"This file exceeds the {max_upload_mb} MB upload limit.")
            elif not title.strip():
                st.error("Enter a title for this video.")
            else:
                try:
                    result = upload_video(
                        uploaded_file.name,
                        uploaded_file.getvalue(),
                        uploaded_file.type or "application/octet-stream",
                        {
                            "title": title.strip(),
                            "description": description.strip(),
                            "muscle_group": "" if muscle_group == "General" else muscle_group,
                            "category": category,
                            "difficulty": difficulty,
                            "tags": tags.strip(),
                        },
                    )
                    st.success(f"Saved {result['title']} to your local uploads.")
                    st.rerun()
                except APIClientError as error:
                    st.error(str(error))
    st.caption(
        f"Local storage limit: {limits['max_storage_bytes'] // (1024 * 1024)} MB. "
        "Videos are not uploaded to the AI provider."
    )
    uploads_tab, generated_tab = st.tabs(
        ["Personal uploads", "Saved AI-generated demos"]
    )
    with uploads_tab:
        _render_video_collection("uploaded")
    with generated_tab:
        _render_video_collection("generated")


def render_settings() -> None:
    st.markdown("<div class='section-kicker'>Your private training space</div>", unsafe_allow_html=True)
    st.title("Settings")
    st.markdown(
        "<div class='soft-panel'>Your journal, workout history, favorites, water log, and challenge check-ins "
        "are saved in a local SQLite file in this project. Groq credentials stay in the backend .env; "
        "the frontend never reads or displays them.</div>",
        unsafe_allow_html=True,
    )
    st.markdown("### Appearance")
    saved_theme = get_setting("fitness_theme", "Black & Gold")
    if saved_theme not in FITNESS_THEMES:
        saved_theme = "Black & Gold"
    with st.form("fitness_theme_form"):
        theme_choice = st.selectbox(
            "Choose your fitness theme",
            list(FITNESS_THEMES),
            index=list(FITNESS_THEMES).index(saved_theme),
            key="fitness_theme_choice",
        )
        save_theme = st.form_submit_button("Save theme", type="primary")
    if save_theme:
        set_setting("fitness_theme", theme_choice)
        st.success(f"{theme_choice} theme saved.")
        st.rerun()
    st.markdown("### Coaching preferences")
    speak = st.checkbox("Speak new Zyra replies automatically", key="speak_responses")
    if st.button("Save voice preference", key="save_voice_preference"):
        set_setting("speak_responses", "true" if speak else "false")
        st.success("Preference saved for this session.")
    st.markdown("### Backend connection")
    if st.button("Check FastAPI connection", key="check_backend"):
        try:
            health = get_health()
            if health.get("status") == "ok":
                st.success("FastAPI backend is reachable.")
            else:
                st.error("Backend returned an unexpected health response.")
        except APIClientError as error:
            st.error(str(error))
    st.markdown("### AI video provider")
    st.caption(
        "Video prompts are sent to the configured provider only after you submit a generation. "
        "Personal library uploads remain on this computer and are not sent to the provider."
    )
    try:
        limits = get_video_limits()
        if limits.get("generation_available"):
            st.success(
                f"{limits.get('generation_provider')} is configured · "
                f"{limits.get('generation_model')}"
            )
        else:
            st.info(
                "AI video generation is unavailable until FAL_KEY is configured in the backend .env."
            )
        st.caption(
            f"Local video upload limit: {limits['max_upload_bytes'] // (1024 * 1024)} MB per file."
        )
    except (APIClientError, KeyError, TypeError) as error:
        st.warning(f"Video service settings are unavailable: {error}")
    st.markdown("### Local progress data")
    confirm = st.checkbox(
        "I understand this permanently clears workout logs, body measurements, meal logs, journal entries, challenge progress, favorites, and hydration history.",
        key="confirm_clear_progress",
    )
    if st.button(
        "Clear local progress",
        key="clear_local_progress",
        disabled=not confirm,
    ):
        clear_progress()
        st.session_state.live_workout = None
        st.session_state.last_workout_summary = None
        st.session_state.confirm_clear_progress = False
        st.success("Local progress data cleared. Your backend documents were not changed.")
def main() -> None:
    try:
        init_store()
    except sqlite3.Error as error:
        st.error(f"Could not open the local fitness database: {error}")
        st.stop()
    _init_session_state()
    apply_fitness_theme()
    render_sidebar()

    page = st.session_state.current_page
    if page != "Zyra AI":
        st.session_state.voice_reply_id = None
    if page == "Home":
        render_home()
    elif page == "Dashboard":
        render_dashboard()
    elif page == "Zyra AI":
        render_chat()
    elif page == "AI Video Studio":
        render_video_studio()
    elif page == "My Fitness Videos":
        render_video_library()
    elif page == "Workout Planner":
        render_workout_planner()
    elif page == "Live Workout":
        render_live_workout()
    elif page == "Exercise Library":
        render_workouts()
    elif page == "Beginner Plans":
        render_beginner_plans()
    elif page == "Muscle Map":
        render_muscle_map()
    elif page == "Form Analyzer":
        render_form_analyzer()
    elif page == "Nutrition":
        render_nutrition()
    elif page == "Equipment Guide":
        render_equipment_guide()
    elif page == "Recovery":
        render_recovery()
    elif page == "Fitness Challenges":
        render_challenges()
    elif page == "Fitness Journal":
        render_journal()
    elif page == "AI Documents":
        render_documents()
    elif page == "Warm-up":
        render_warmup()
    elif page == "Cool-down & Stretching":
        render_stretching()
    elif page == "Chat History":
        render_history()
    elif page == "Safety":
        render_safety()
    elif page == "Settings":
        render_settings()


main()
