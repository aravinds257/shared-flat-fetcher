"""Indian tiffin service and grocery proximity scorer."""

from __future__ import annotations

from typing import Dict, Tuple

# Curated London corridors with strong Indian tiffin delivery & grocery coverage
TIFFIN_HUBS: Dict[str, Tuple[int, str]] = {
    "canary wharf": (84, "Strong Indian tiffin delivery & restaurants in E14"),
    "greenwich": (76, "Good Indian tiffin delivery reach in SE10"),
    "woolwich": (85, "Strong South Asian groceries & tiffin delivery (SE18 / Plumstead)"),
    "east ham": (97, "Premier East London Indian tiffin & grocery hub (Green St / E6)"),
    "goodmayes": (91, "Strong tiffin delivery from Ilford/Seven Kings"),
    "romford": (82, "Good Indian tiffin delivery reach from Ilford/Romford"),
    "abbey wood": (78, "Good tiffin delivery from Woolwich/Plumstead"),
    "lewisham": (72, "Moderate-good South-East Indian tiffin delivery"),
    "blackheath": (70, "Moderate South-East Indian tiffin delivery"),
    "tooting": (94, "Premier South London Indian food & tiffin hub"),
    "mitcham": (85, "Strong tiffin delivery from Tooting/Croydon"),
    "mill hill": (76, "Good North-West Indian tiffin delivery"),
    "colindale": (84, "Strong Indian grocery & tiffin delivery (Kingsbury/Colindale)"),
    "kingsbury": (92, "Major North-West Indian grocery & tiffin hub"),
    "ilford": (95, "High tiffin & Indian grocery density (Ilford / East Ham)"),
    "seven kings": (92, "Strong tiffin delivery from Ilford/Goodmayes"),
    "manor park": (92, "Very high Indian tiffin & grocery access (E12 / East Ham)"),
    "forest gate": (88, "Easy tiffin delivery from East Ham / Stratford"),
    "southall": (98, "Major Indian food & tiffin hub"),
    "wembley": (95, "Major Gujarati/North & South Indian tiffin hub"),
    "harrow": (93, "Strong Indian tiffin & grocery coverage"),
    "stratford": (82, "Good tiffin delivery coverage from East London hubs"),
    "ealing": (80, "Good tiffin delivery from Southall/Acton"),
    "acton": (78, "Accessible to West London Indian tiffin services"),
    "hendon": (78, "Good North-West Indian food & tiffin delivery"),
    "norbury": (82, "Close to Tooting/Croydon Indian tiffin services"),
    "streatham": (80, "Close to Tooting Indian food & tiffin hub"),
    "croydon": (84, "Strong South London Indian grocery & tiffin coverage"),
    "finsbury park": (70, "Moderate tiffin delivery coverage"),
    "wood green": (68, "Moderate tiffin delivery coverage"),
}


def score_tiffin_access(area: str) -> Tuple[int, str]:
    """Return (0-100 score, explanation) for Indian tiffin availability."""
    key = area.strip().lower()
    return TIFFIN_HUBS.get(key, (55, "Standard London tiffin delivery reach"))
