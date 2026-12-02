from html import escape


def _profile(
    view: str,
    location: str,
    primary: str,
    secondary: str,
    beginner: tuple[str, str],
    intermediate: tuple[str, str],
    advanced: tuple[str, str],
    library_exercises: list[str],
    equipment: str,
    instructions: str,
    posture: str,
    mistakes: str,
    modification: str,
) -> dict:
    return {
        "view": view,
        "location": location,
        "primary": primary,
        "secondary": secondary,
        "levels": {
            "Beginner": beginner,
            "Intermediate": intermediate,
            "Advanced": advanced,
        },
        "library_exercises": library_exercises,
        "equipment": equipment,
        "instructions": instructions,
        "posture": posture,
        "mistakes": mistakes,
        "modification": modification,
    }


MUSCLE_ANATOMY = {
    "Chest / Pectorals": _profile(
        "front", "Upper front torso, from breastbone toward the shoulders.",
        "Pectoralis major", "Front deltoids, triceps",
        ("Wall push-up", "Wall"), ("Incline push-up", "Sturdy bench"),
        ("Dumbbell floor press", "Light dumbbells"),
        ["Incline push-up", "Dumbbell floor press"], "Wall, bench, or light dumbbells",
        "Press forward smoothly, then return with control.",
        "Keep wrists comfortable and shoulders away from the ears.",
        "Flaring elbows or using an unstable support.",
        "Stand closer to the wall or use a higher, fixed surface.",
    ),
    "Front Deltoids": _profile(
        "front", "Front of the shoulder, where the upper arm meets the torso.",
        "Anterior deltoid", "Pectorals, triceps",
        ("Wall shoulder slide", "Wall"), ("Seated front raise", "Very light dumbbells"),
        ("Standing front raise", "Light dumbbells"),
        ["Seated lateral raise", "Incline push-up"], "Wall or light dumbbells",
        "Raise the arms forward only through a comfortable shoulder range.",
        "Use soft elbows and keep the ribs relaxed.",
        "Shrugging, swinging, or lifting through shoulder pain.",
        "Use no weight and reduce the lifting height.",
    ),
    "Side Deltoids": _profile(
        "both", "Outer shoulder cap on each side of the upper arm.",
        "Middle deltoid", "Front and rear deltoids, upper trapezius",
        ("Seated lateral raise", "No weight or very light dumbbells"),
        ("Standing lateral raise", "Light dumbbells"),
        ("Cable lateral raise", "Cable machine, light load"),
        ["Seated lateral raise"], "Chair, light dumbbells, or cable machine",
        "Lift the arms slightly out to the sides, then lower slowly.",
        "Keep the neck relaxed and stop below a painful range.",
        "Swinging the weights or forcing the arms overhead.",
        "Perform one arm at a time with no weight.",
    ),
    "Rear Deltoids": _profile(
        "back", "Back of the shoulder, behind the shoulder joint.",
        "Posterior deltoid", "Upper back, rotator-cuff muscles",
        ("Band pull-apart", "Light resistance band"),
        ("Supported reverse fly", "Very light dumbbells"),
        ("Cable reverse fly", "Cable machine, light load"),
        ["Resistance-band pull-apart", "Supported dumbbell row"],
        "Light band, dumbbells, or cable machine",
        "Move the upper arms outward while keeping the torso steady.",
        "Use a small range and keep shoulders down.",
        "Jerking the arms or rounding and twisting the back.",
        "Use a lighter band or shorten the range.",
    ),
    "Biceps": _profile(
        "front", "Front of the upper arm between shoulder and elbow.",
        "Biceps brachii", "Brachialis, forearm flexors",
        ("Unweighted elbow curl", "None"), ("Seated dumbbell curl", "Light dumbbells"),
        ("Standing alternating curl", "Dumbbells"),
        ["Seated dumbbell curl", "Supported dumbbell row"], "None or light dumbbells",
        "Bend the elbow to bring the hand upward, then lower slowly.",
        "Keep elbows near the sides and wrists neutral.",
        "Rocking the torso or letting the elbows drift forward.",
        "Use no weight and practise one arm at a time.",
    ),
    "Triceps": _profile(
        "back", "Back of the upper arm between shoulder and elbow.",
        "Triceps brachii", "Shoulders, chest",
        ("Wall close-grip press", "Wall"), ("Band press-down", "Resistance band"),
        ("Seated overhead extension", "Light dumbbell"),
        ["Band triceps press-down", "Incline push-up"], "Wall, band, or light dumbbell",
        "Straighten the elbow smoothly, then return without snapping it straight.",
        "Keep upper arms steady and shoulders relaxed.",
        "Flaring elbows or forcing the elbow joint to lock.",
        "Use a wall press or lighter resistance.",
    ),
    "Forearms": _profile(
        "both", "Lower arm between the elbow and wrist, front and back.",
        "Wrist flexors and extensors", "Grip muscles, biceps",
        ("Towel grip squeeze", "Towel"), ("Seated wrist curl", "Very light dumbbell"),
        ("Farmer carry", "Light dumbbells"),
        ["Seated dumbbell curl", "Supported dumbbell row"], "Towel or light dumbbells",
        "Grip gently and move the wrist through a small, controlled range.",
        "Keep the forearm supported and wrist aligned.",
        "Gripping maximally or bending the wrist sharply.",
        "Reduce grip pressure and use no external load.",
    ),
    "Trapezius": _profile(
        "back", "Upper back from the neck across the shoulder blades.",
        "Trapezius", "Rear deltoids, rhomboids",
        ("Shoulder blade squeeze", "None"), ("Band shrug", "Light resistance band"),
        ("Dumbbell shrug", "Light dumbbells"),
        ["Resistance-band pull-apart", "Supported dumbbell row"], "None, band, or dumbbells",
        "Draw the shoulder blades gently back and down, then relax.",
        "Keep the neck long and avoid rolling the shoulders.",
        "Shrugging toward the ears or using momentum.",
        "Use a smaller range and no resistance.",
    ),
    "Upper Back": _profile(
        "back", "Upper posterior torso around and between the shoulder blades.",
        "Rhomboids and mid/lower trapezius", "Rear deltoids, lats",
        ("Wall band pull-apart", "Light resistance band"),
        ("Supported dumbbell row", "Light dumbbell and bench"),
        ("Chest-supported row", "Light dumbbells or machine"),
        ["Resistance-band pull-apart", "Supported dumbbell row"], "Band, dumbbell, or supported row machine",
        "Pull the arms back while gently bringing the shoulder blades together.",
        "Keep the spine comfortable and let the shoulders move naturally.",
        "Yanking the arms or arching the lower back.",
        "Use a lighter band and shorten the reach.",
    ),
    "Middle Back": _profile(
        "back", "Central back between the shoulder blades and lower ribs.",
        "Rhomboids and middle trapezius", "Lats, rear deltoids",
        ("Seated band row", "Light resistance band"),
        ("Supported dumbbell row", "Light dumbbell and bench"),
        ("Seated cable row", "Cable machine, light load"),
        ["Supported dumbbell row", "Resistance-band pull-apart"], "Band, dumbbell, or cable machine",
        "Draw the elbow toward the hip, pause briefly, and return slowly.",
        "Keep the torso supported and shoulders relaxed.",
        "Twisting the torso or pulling with momentum.",
        "Use a lighter band or perform the movement seated.",
    ),
    "Lower Back": _profile(
        "back", "Lower posterior trunk on either side of the spine.",
        "Erector spinae", "Glutes, hamstrings, abdominal stabilizers",
        ("Bird dog reach", "Mat optional"), ("Bodyweight hip hinge", "None"),
        ("Light Romanian deadlift", "Light dumbbells"),
        ["Easy hip hinge", "Glute bridge"], "None or light dumbbells",
        "Practise a comfortable hip hinge while keeping the spine steady.",
        "Brace gently, move slowly, and stop well before pain.",
        "Rounding under load or forcing range through the back.",
        "Use a wall behind the hips as a depth cue; no load.",
    ),
    "Lats": _profile(
        "back", "Broad muscles along the sides of the back beneath the shoulders.",
        "Latissimus dorsi", "Biceps, teres major, mid-back",
        ("Light band pulldown", "Light resistance band"),
        ("Lat pulldown", "Lat-pulldown machine, light load"),
        ("Assisted pull-up", "Assisted machine or secure band"),
        ["Lat pulldown machine", "Supported dumbbell row"], "Band or gym pulldown machine",
        "Pull elbows down toward the sides, then return the arms overhead smoothly.",
        "Keep the ribs relaxed and avoid leaning far backward.",
        "Pulling behind the neck or using body swing.",
        "Use a lighter band and a shorter overhead reach.",
    ),
    "Upper Abs": _profile(
        "front", "Upper portion of the abdominal wall below the breastbone.",
        "Upper rectus abdominis", "Obliques, deep abdominal wall",
        ("Dead bug heel tap", "Mat optional"), ("Short curl-up", "Mat optional"),
        ("Cable crunch", "Cable machine, light load"),
        ["Dead bug", "Wall plank"], "Mat optional; cable for loaded variation",
        "Gently brace and curl or reach only as far as you can breathe comfortably.",
        "Keep the neck relaxed and avoid pulling the head.",
        "Holding the breath or pulling the neck forward.",
        "Use a smaller heel-tap range and keep both feet supported.",
    ),
    "Lower Abs": _profile(
        "front", "Lower abdominal wall between the navel and pelvis.",
        "Lower rectus abdominis", "Deep abdominal wall, hip flexors",
        ("Bent-knee heel slide", "Mat optional"),
        ("Small-range reverse crunch", "Mat optional"),
        ("Supported knee raise", "Captain's chair or bench"),
        ["Dead bug", "Wall plank"], "Mat optional; supported station for advanced option",
        "Keep the pelvis controlled while moving one bent leg at a time.",
        "Breathe normally and keep the lower back comfortable.",
        "Swinging the legs or arching the back.",
        "Slide one heel a short distance with both feet supported.",
    ),
    "Obliques": _profile(
        "front", "Muscles along the sides of the abdomen and waist.",
        "Internal and external obliques", "Deep abdominal wall, glutes",
        ("Side plank from knees", "Mat optional"),
        ("Standing band press-out", "Light resistance band"),
        ("Pallof press", "Cable or resistance band"),
        ["Wall plank", "Dead bug"], "Mat, band, or cable machine",
        "Resist trunk rotation while keeping the hips and ribs stacked.",
        "Move smoothly and keep breathing through the effort.",
        "Twisting quickly or holding the breath.",
        "Perform standing with no resistance and a short hold.",
    ),
    "Serratus Anterior": _profile(
        "front", "Upper side ribs beneath the armpit and along the shoulder blade.",
        "Serratus anterior", "Pectorals, trapezius",
        ("Wall push-up plus", "Wall"), ("Incline push-up plus", "Sturdy bench"),
        ("Push-up plus", "Floor or sturdy bench"),
        ["Incline push-up", "Wall plank"], "Wall, stable bench, or floor",
        "At the top of a wall or incline press, gently spread the shoulder blades.",
        "Keep elbows soft and avoid shrugging.",
        "Letting the lower back sag or forcing the shoulder blades.",
        "Stay upright at the wall and use a small reach.",
    ),
    "Glutes": _profile(
        "back", "Posterior hip and buttock region.",
        "Gluteus maximus", "Gluteus medius, hamstrings",
        ("Glute bridge", "Mat optional"),
        ("Bodyweight squat", "None"),
        ("Hip thrust", "Bench; optional light load"),
        ["Glute bridge", "Bodyweight squat", "Supported reverse lunge"],
        "Mat optional, stable bench, or bodyweight",
        "Drive through the feet and extend the hips without arching the back.",
        "Keep knees tracking comfortably over the feet.",
        "Overarching the lower back or rushing the lowering phase.",
        "Use a smaller bridge range or a stable chair for support.",
    ),
    "Quadriceps": _profile(
        "front", "Front of the thigh between hip and knee.",
        "Quadriceps group", "Glutes, adductors",
        ("Chair sit-to-stand", "Stable chair"),
        ("Bodyweight squat", "None"),
        ("Leg press", "Gym machine, light load"),
        ["Bodyweight squat", "Supported reverse lunge", "Leg press machine"],
        "Stable chair, bodyweight, or leg-press machine",
        "Bend the knees through a comfortable range, then stand with control.",
        "Keep the feet grounded and knees tracking with the toes.",
        "Dropping quickly or forcing depth.",
        "Use a higher chair and hold stable support.",
    ),
    "Hamstrings": _profile(
        "back", "Back of the thigh between gluteal fold and knee.",
        "Hamstring group", "Glutes, calf muscles",
        ("Supported hip hinge", "Wall or chair"),
        ("Glute bridge walkout", "Mat optional"),
        ("Light Romanian deadlift", "Light dumbbells"),
        ["Easy hip hinge", "Glute bridge", "Seated hamstring stretch"],
        "Wall, mat, or light dumbbells",
        "Move from the hips with a soft knee and return to standing steadily.",
        "Keep the spine comfortable and weight evenly across the feet.",
        "Rounding the back or forcing a stretch.",
        "Use a shallow hinge and a wall as a guide.",
    ),
    "Adductors": _profile(
        "front", "Inner thigh from the pelvis toward the knee.",
        "Adductor group", "Gracilis, pectineus, pelvic stabilizers",
        ("Pillow squeeze", "Pillow or soft ball"),
        ("Side-lying inner-thigh raise", "Mat optional"),
        ("Adductor machine", "Gym machine, light load"),
        ["Supported reverse lunge", "Bodyweight squat"], "Pillow, mat, or adductor machine",
        "Bring the thigh gently toward the body's midline and release slowly.",
        "Keep the pelvis still and use a pain-free range.",
        "Bouncing or squeezing maximally.",
        "Use a light pillow squeeze while seated.",
    ),
    "Abductors": _profile(
        "both", "Outer hip and upper side of the thigh.",
        "Gluteus medius and minimus", "Tensor fasciae latae, gluteus maximus",
        ("Side-lying hip abduction", "Mat optional"),
        ("Lateral band walk", "Light resistance band"),
        ("Standing cable hip abduction", "Cable machine, light load"),
        ["Supported reverse lunge", "Low-impact step jack"],
        "Mat, light band, or cable machine",
        "Move the leg outward a short distance while keeping the trunk steady.",
        "Keep toes mostly forward and hips stacked.",
        "Rolling the pelvis or swinging the leg.",
        "Perform standing while holding stable support, no band.",
    ),
    "Calves": _profile(
        "both", "Back of the lower leg between knee and ankle.",
        "Gastrocnemius and soleus", "Foot and ankle stabilizers",
        ("Supported calf raise", "Stable support"),
        ("Standing calf raise", "Bodyweight or stable step"),
        ("Seated calf raise", "Chair; optional light load"),
        ["Standing calf raise", "Low-impact step jack"], "Stable support or chair",
        "Rise onto the balls of the feet, pause, and lower slowly.",
        "Keep ankles aligned and use a support for balance.",
        "Bouncing, rolling the ankles, or rushing repetitions.",
        "Use a smaller range while holding a stable surface.",
    ),
    "Tibialis Anterior": _profile(
        "front", "Front of the shin alongside the tibia.",
        "Tibialis anterior", "Toe extensors, ankle stabilizers",
        ("Seated toe raise", "Chair"),
        ("Wall-supported toe raise", "Wall"),
        ("Band ankle dorsiflexion", "Light resistance band"),
        ["Low-impact step jack", "Standing calf raise"], "Chair, wall, or light band",
        "Lift the front of the foot toward the shin, then lower with control.",
        "Keep the heel grounded and move only the ankle.",
        "Rocking the whole leg or forcing the ankle range.",
        "Perform seated with no resistance.",
    ),
}


_BASE_BODY = """
<path class="body-shape" d="M-14 59 C-18 48 -20 40 -18 27 C-16 10 -8 2 0 2
 C9 2 17 11 19 27 C21 40 18 51 14 59 L13 72
 C22 75 29 78 38 81 C51 85 60 91 64 101 L58 120
 C53 133 50 146 48 159 L42 200 C39 217 30 230 19 238
 L20 258 C22 278 28 297 28 316 L26 398 C25 421 31 447 34 473
 L37 500 C29 507 17 508 7 505 L3 478 L0 429 L-2 388
 C-4 369 -6 351 -8 337 C-10 352 -12 369 -14 388 L-17 429
 L-20 478 L-24 505 C-34 508 -46 507 -54 500 L-51 473
 C-48 447 -42 421 -43 398 L-45 316 C-45 297 -39 278 -37 258
 L-36 238 C-47 230 -56 217 -59 200 L-65 159
 C-67 146 -70 133 -75 120 L-80 101 C-76 91 -67 85 -54 81
 C-45 78 -36 75 -27 72 L-27 59 Z"/>
"""

_REGION_PATHS = {
    "Chest / Pectorals": (
        "front",
        ["M-31 99 C-22 91 -10 91 -2 99 L-4 128 C-11 138 -23 137 -32 128 Z",
         "M31 99 C22 91 10 91 2 99 L4 128 C11 138 23 137 32 128 Z"],
    ),
    "Front Deltoids": (
        "front",
        ["M-48 83 C-37 78 -29 84 -27 96 L-35 117 C-44 115 -50 106 -52 96 Z",
         "M48 83 C37 78 29 84 27 96 L35 117 C44 115 50 106 52 96 Z"],
    ),
    "Side Deltoids": (
        "both",
        ["M-58 88 C-50 80 -42 82 -37 91 L-42 112 C-51 113 -58 105 -60 97 Z",
         "M58 88 C50 80 42 82 37 91 L42 112 C51 113 58 105 60 97 Z"],
    ),
    "Rear Deltoids": (
        "back",
        ["M-48 83 C-37 78 -29 84 -27 96 L-35 117 C-44 115 -50 106 -52 96 Z",
         "M48 83 C37 78 29 84 27 96 L35 117 C44 115 50 106 52 96 Z"],
    ),
    "Biceps": (
        "front",
        ["M-56 114 C-49 111 -43 116 -41 126 L-43 151 C-48 158 -55 154 -58 145 Z",
         "M56 114 C49 111 43 116 41 126 L43 151 C48 158 55 154 58 145 Z"],
    ),
    "Triceps": (
        "back",
        ["M-56 114 C-49 111 -43 116 -41 126 L-43 151 C-48 158 -55 154 -58 145 Z",
         "M56 114 C49 111 43 116 41 126 L43 151 C48 158 55 154 58 145 Z"],
    ),
    "Forearms": (
        "both",
        ["M-58 158 C-51 155 -45 158 -43 166 L-40 196 C-43 204 -51 205 -56 198 L-64 171 Z",
         "M58 158 C51 155 45 158 43 166 L40 196 C43 204 51 205 56 198 L64 171 Z"],
    ),
    "Trapezius": (
        "back",
        ["M-18 76 C-11 72 -5 76 0 83 C5 76 11 72 18 76 L30 96 L18 121 L0 134 L-18 121 L-30 96 Z"],
    ),
    "Upper Back": (
        "back",
        ["M-31 98 C-20 90 -10 91 0 98 C10 91 20 90 31 98 L27 139 L0 151 L-27 139 Z"],
    ),
    "Middle Back": (
        "back",
        ["M-26 143 L0 153 L26 143 L21 178 L0 188 L-21 178 Z"],
    ),
    "Lower Back": (
        "back",
        ["M-20 184 C-12 180 -6 184 0 188 C6 184 12 180 20 184 L17 220 L0 231 L-17 220 Z"],
    ),
    "Lats": (
        "back",
        ["M-34 119 C-26 115 -21 121 -20 134 L-18 177 L-31 196 L-39 164 Z",
         "M34 119 C26 115 21 121 20 134 L18 177 L31 196 L39 164 Z"],
    ),
    "Upper Abs": (
        "front",
        ["M-20 139 C-12 136 -5 140 0 143 C5 140 12 136 20 139 L17 162 L0 166 L-17 162 Z"],
    ),
    "Lower Abs": (
        "front",
        ["M-17 166 L0 169 L17 166 L18 196 L0 204 L-18 196 Z"],
    ),
    "Obliques": (
        "front",
        ["M-33 137 L-22 141 L-20 187 L-32 196 L-39 165 Z",
         "M33 137 L22 141 L20 187 L32 196 L39 165 Z"],
    ),
    "Serratus Anterior": (
        "front",
        ["M-34 121 L-24 127 L-21 141 L-31 139 Z",
         "M34 121 L24 127 L21 141 L31 139 Z"],
    ),
    "Glutes": (
        "back",
        [
            "M-28 235 C-19 227 -8 230 0 236 C8 230 19 227 28 235 L25 264 C17 276 "
            "7 278 0 271 C-7 278 -17 276 -25 264 Z"
        ],
    ),
    "Quadriceps": (
        "front",
        ["M-29 278 C-20 272 -11 276 -8 287 L-11 337 L-29 350 L-35 315 Z",
         "M29 278 C20 272 11 276 8 287 L11 337 L29 350 L35 315 Z"],
    ),
    "Hamstrings": (
        "back",
        ["M-29 278 C-20 272 -11 276 -8 287 L-11 337 L-29 350 L-35 315 Z",
         "M29 278 C20 272 11 276 8 287 L11 337 L29 350 L35 315 Z"],
    ),
    "Adductors": (
        "front",
        ["M-9 281 C-2 283 0 289 0 299 C0 315 -5 331 -12 342 L-18 325 L-16 294 Z",
         "M9 281 C2 283 0 289 0 299 C0 315 5 331 12 342 L18 325 L16 294 Z"],
    ),
    "Abductors": (
        "both",
        ["M-38 276 C-29 269 -23 274 -21 284 L-26 315 L-39 307 Z",
         "M38 276 C29 269 23 274 21 284 L26 315 L39 307 Z"],
    ),
    "Calves": (
        "both",
        ["M-34 366 C-27 360 -18 363 -16 374 L-18 420 L-31 438 L-38 401 Z",
         "M34 366 C27 360 18 363 16 374 L18 420 L31 438 L38 401 Z"],
    ),
    "Tibialis Anterior": (
        "front",
        ["M-14 366 C-7 365 -3 369 -3 381 L-6 426 L-17 438 L-20 400 Z",
         "M14 366 C7 365 3 369 3 381 L6 426 L17 438 L20 400 Z"],
    ),
}


def render_anatomy_svg(selected: str) -> str:
    if selected not in MUSCLE_ANATOMY:
        raise ValueError(f"Unknown muscle group: {selected}")

    regions = []
    for name, (view, paths) in _REGION_PATHS.items():
        active = " is-active" if name == selected else ""
        views = ("front", "back") if view == "both" else (view,)
        for side in views:
            x = 186 if side == "front" else 566
            shapes = "".join(f'<path d="{path}"/>' for path in paths)
            regions.append(
                f'<g class="muscle-region{active}" data-muscle="{escape(name, quote=True)}" '
                f'transform="translate({x} 76)"><title>{escape(name)} · {side}</title>'
                f"{shapes}</g>"
            )

    figures = []
    for side, x in (("FRONT · ANTERIOR", 186), ("BACK · POSTERIOR", 566)):
        figures.append(
            f'<g transform="translate({x} 76)">{_BASE_BODY}'
            f'<text class="figure-label" x="0" y="536" text-anchor="middle">{side}</text></g>'
        )

    return (
        '<svg class="anatomy-svg" viewBox="0 0 760 640" role="img" '
        f'aria-label="Front and back muscular anatomy, highlighting {escape(selected)}">'
        '<defs><linearGradient id="body-tone" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#293454"/><stop offset=".55" stop-color="#202842"/>'
        '<stop offset="1" stop-color="#161f37"/></linearGradient>'
        '<linearGradient id="muscle-tone" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#7257c8"/><stop offset="1" stop-color="#365e9b"/></linearGradient>'
        '<linearGradient id="muscle-active" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#c1a0ff"/><stop offset=".55" stop-color="#8364ff"/>'
        '<stop offset="1" stop-color="#4de1d2"/></linearGradient>'
        '<filter id="muscle-glow" x="-60%" y="-60%" width="220%" height="220%">'
        '<feGaussianBlur stdDeviation="3" result="blur"/>'
        '<feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
        '</defs><style>'
        '.body-shape{fill:url(#body-tone);stroke:#7e88a8;stroke-width:1.6;stroke-linejoin:round}'
        '.muscle-region path{fill:url(#muscle-tone);stroke:#b1bbd1;stroke-opacity:.55;stroke-width:1.2;'
        'stroke-linejoin:round;transition:fill .2s ease,filter .2s ease,opacity .2s ease}'
        '.muscle-region.is-active path{fill:url(#muscle-active);stroke:#d9ccff;stroke-width:2;'
        'filter:url(#muscle-glow)}'
        '.muscle-region:not(.is-active){opacity:.82}'
        '.figure-label{fill:#b8bad0;font:700 12px Inter,Arial,sans-serif;letter-spacing:2px}'
        '@media(prefers-reduced-motion:reduce){.muscle-region path{transition:none}}'
        '</style>'
        '<path d="M380 24v570" stroke="#424b69" stroke-width="1" stroke-dasharray="4 8"/>'
        + "".join(figures)
        + "".join(regions)
        + "</svg>"
    )
