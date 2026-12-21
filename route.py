CUES = [
    ("Gone Fishing title", "gone_fishing"),
    ("Chuck's Gun Shop", "phone"),
    ("Ammu-Nations stock tutorial", "ammu"),
    ("Leave When Ready", "leave"),
    ("Stash bag → Brian's Lockup", "stash"),
    ("Mandy's Rent", "right"),
    ("Strength Workout", "strength"),
    ("Hamlet Correctional", "phone"),
    ("+ $400", "island"),
    ("Donnie", "donnie"),
    ("Stash bag → Donnie's Trailer", "stash"),
    ("Jason, need you down at the marina.", "marina"),
    ("SBW off Sunbelt Highway", "sunbelt"),
    ("Lucia's yacht party message", "yacht"),
    ("Swamped title", "swamped"),
    ("Pack Donnie's belongings → Brian Bucked You $200", "bucked"),
    ("Tourist Trap title", "tourist"),
    ("Home Sweet Home title", "mission_title"),
    ("Discharge Time title", "mission_title"),
    ("Mention Brian's Retirement", "retirement"),
    ("Girls' Trip title", "girls_trip"),
    ("Moses title", "moses"),
    ("Retrieved Boxing Glove Pendant", "pendant"),
    ("Slam Dunk title", "slam_dunk"),
    ("Breakfast Run title", "breakfast_run"),
    ("Bowling Alley / Pawn Shop / Mud Club", "coffee_choices"),
    ("Afternoon Delight title", "afternoon_delight"),
    ("Checking Out title", "checking_out"),
    ("Welcome to Vice City title", "welcome_vice_city"),
    ("Scooter Bros Installed", "scooter_bros"),
    ("'82 Crawler → Moses", "daily_driver"),
]
SEGMENTS = [
    "Prologue", "Gone Fishing", "Gear Up", "Unwanted Attention",
    "Lab Fees", "Pipeworks", "Hey Arnold", "Feng Shui", "Island Dreams", "Coming Home",
    "Clean Up After Donnie", "Buck Me", "Down To Earth", "Clear Skies", "Day Release", "Done Gone",
    "Recalibration", "Tourist Trap", "Home Sweet Home", "Swamped", "Just Moved in", "Girls' Trip", "Overnight Charges", "How Do I Look?", "New Look", "Coffee Break ($15k)", "Prepare for Vice City", "Checking Out", "Moses", "Daily Driver",
]

# Saved route numbers identify SEGMENTS. Only event values index CUES.
MISSION_EVENTS = {
    "Prologue": {"end": "cashSkip"},
    "Gone Fishing": {"start": 0, "end": 1},
    "Gear Up": {"end": 2},
    "Unwanted Attention": {"end": 3},
    "Lab Fees": {"end": 4},
    "Pipeworks": {"end": 5},
    "Hey Arnold": {"end": 6},
    "Feng Shui": {"end": 7},
    "Island Dreams": {"end": 8},
    "Coming Home": {"end": 9},
    "Clean Up After Donnie": {"end": 10},
    "Buck Me": {"end": 11},
    "Down To Earth": {"end": 12},
    "Clear Skies": {"end": 13},
    "Swamped": {"start": 14, "end": 19},
    "Done Gone": {"end": 15},
    "Tourist Trap": {"start": 16},
    "Home Sweet Home": {"start": 17},
    "Discharge Time": {"start": 18},
    "Just Moved in": {"start": "map"},
    "Girls' Trip": {"start": 20},
    "Moses": {"start": 21, "end": 29},
    "Daily Driver": {"end": 30},
    "Overnight Charges": {"end": 22},
    "Slam Dunk": {"start": 23},
    "Breakfast Run": {"start": 24},
    "Coffee Break ($15k)": {"end": 25},
    "Afternoon Delight": {"start": 26},
    "Checking Out": {"start": 27},
    "Welcome To Vice City": {"start": 28},
}

PRIMING_CUES = {
    "island": ("escort", "Escort the bachelor party to the boat"),
    "bucked": ("pack", "Pack Donnie's belongings"),
}

CHAPTER2_ORDER = [20, 21, 28, 22, 29, 23, "Slam Dunk", 24, "Breakfast Run", 25, "Afternoon Delight", 26, 27]
CHAPTER2_MANUAL = [(name, "Manual split") for name in (
    "Welcome To Vice City",
)]

PROFILES = {
    "lucia": {
        "label": "Lucia%",
        "order": [0, 1, 2, 3, 5, 4, 6, 7],
        "manual": [("Coming Home", "Manual split on the white screen")],
    },
    "chapter1": {
        "label": "Chapter 1",
        "order": [0, 1, 2, 3, 5, 4, 6, 8, 7, 9, 10, 11, 12, 13, 14, 19, 15, 16, 17, 18],
        "fixedManual": [[7, "Just a Scratch"]],
        "manual": [(name, "Manual split") for name in (
            "Discharge Time",
        )],
    },
    "chapter2": {
        "label": "Chapter 2",
        "order": [],
        "chapter2Order": CHAPTER2_ORDER,
        "manual": CHAPTER2_MANUAL,
    },
}
PROFILES["multi"] = {
    "label": "Multichapter (1 → 2)",
    "order": PROFILES["chapter1"]["order"].copy(),
    "fixedManual": PROFILES["chapter1"]["fixedManual"],
    "chapter2Order": [None, *CHAPTER2_ORDER],
    "manual": CHAPTER2_MANUAL,
}
