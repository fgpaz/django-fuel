"""How US places are named: states and the normalised key used to match cities."""

import re
import unicodedata

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
    "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii",
    "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island",
    "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}  # fmt: skip
_STATE_CODES = {name.lower(): code for code, name in US_STATES.items()}
_COUNTRY = {"us", "usa", "united states", "united states of america"}
_ABBREVIATIONS = {"st": "saint", "ste": "saint", "sainte": "saint", "ft": "fort", "mt": "mount"}


def place_key(name: str) -> str:
    """Normalise a city name so 'St. Louis' and 'Saint Louis' share one key."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    words = re.sub(r"[^a-z0-9 ]", "", ascii_name.lower().replace("-", " ")).split()
    return "".join(_ABBREVIATIONS.get(word, word) for word in words)


def parse_city_state(text: str) -> tuple[str, str] | None:
    """Read 'City, ST' or 'City, State', optionally ending in the country."""
    parts = [" ".join(part.split()) for part in text.split(",")]
    if len(parts) == 3 and parts[2].lower() in _COUNTRY:
        parts.pop()
    if len(parts) != 2:
        return None
    city, state = parts
    code = state.upper() if state.upper() in US_STATES else _STATE_CODES.get(state.lower())
    return (city, code) if city and code else None
