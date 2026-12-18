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
    ("Tourist Trap title + Skip", "tourist"),
    ("Home Sweet Home title", "mission_title"),
    ("Discharge Time title", "mission_title"),
    ("Mention Brian's Retirement", "retirement"),
]
SEGMENTS = [
    "Prologue", "Gone Fishing", "Gear Up", "Unwanted Attention",
    "Lab Fees", "Pipeworks", "Hey Arnold", "Feng Shui", "Island Dreams", "Coming Home",
    "Clean Up After Donnie", "Buck Me", "Down To Earth", "Clear Skies", "Day Release", "Done Gone",
    "Recalibration", "Tourist Trap", "Home Sweet Home", "Swamped",
]

PRIMING_CUES = {
    "island": ("escort", "Escort the bachelor party to the boat"),
    "bucked": ("pack", "Pack Donnie's belongings"),
}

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
}
