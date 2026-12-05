"""Deterministic requirement checks. The model extracts values; this module decides.

A requirement is {"kind", "op", "value"/"min"/"max"/"options", "unit", "keywords"}; an offer is
{"values": [...], "unit", "selected": bool | None}. Units are converted with pint, so
"145 gph" vs "528 L/hr" or "122 °F" vs "50 °C" are compared correctly.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import pint

from .schema import Verdict

U = pint.UnitRegistry(autoconvert_offset_to_baseunit=True)
U.define("volt_ampere_reactive = volt * ampere = var = VAR")
U.define("gph = gallon / hour")
U.define("lph = liter / hour")
U.define("acfm = foot ** 3 / minute")
U.define("kg_per_cm2 = kilogram / centimeter ** 2")
U.define("lakh = 100000 * dimensionless")
U.define("crore = 10000000 * dimensionless")
U.define("sone = [loudness]")

UNIT_ALIASES = {
    "kw": "kilowatt", "kwe": "kilowatt", "ekw": "kilowatt", "kwm": "kilowatt", "mw": "megawatt", "w": "watt",
    "kva": "kilovolt_ampere", "mva": "megavolt_ampere", "va": "volt_ampere", "skva": "kilovolt_ampere",
    "v": "volt", "vac": "volt", "vdc": "volt", "kv": "kilovolt", "a": "ampere", "amps": "ampere", "amp": "ampere",
    "ka": "kiloampere", "hz": "hertz", "rpm": "revolution / minute", "gph": "gph", "gal/hr": "gph",
    "gal/h": "gph", "l/hr": "lph", "l/h": "lph", "lph": "lph", "gal": "gallon", "gallons": "gallon",
    "l": "liter", "liters": "liter", "litres": "liter", "°f": "degF", "f": "degF", "degf": "degF",
    "°c": "degC", "c": "degC", "degc": "degC", "ft": "foot", "feet": "foot", "'": "foot", "m": "meter",
    "hp": "horsepower", "psi": "psi", "h": "hour", "hr": "hour", "hrs": "hour", "hours": "hour",
    "min": "minute", "s": "second", "sec": "second", "db": "dimensionless", "dba": "dimensionless",
    "gpm": "gallon / minute", "gal/min": "gallon / minute", "usgpm": "gallon / minute", "l/s": "liter / second",
    "l/min": "liter / minute", "lpm": "liter / minute", "m3/h": "meter ** 3 / hour", "m³/h": "meter ** 3 / hour",
    "m3/hr": "meter ** 3 / hour", "m³/hr": "meter ** 3 / hour", "acfm": "acfm", "kg/cm2": "kg_per_cm2", "kg/cm²": "kg_per_cm2", "lakh": "lakh", "crore": "crore",
    "cfm": "foot ** 3 / minute", "bar": "bar", "kpa": "kilopascal", "mpa": "megapascal",
    "fpm": "foot / minute", "ft/min": "foot / minute", "ft./min": "foot / minute", "ft./min.": "foot / minute",
    "m/min": "meter / minute", "m/s": "meter / second",
    "%": "percent", "percent": "percent", "lb": "pound", "lbs": "pound", "kg": "kilogram",
    "in": "inch", "mm": "millimeter", "weeks": "week", "week": "week", "wk": "week", "days": "day", "year": "year", "years": "year", "yr": "year", "yrs": "year",
}


def unit(u: str | None):
    if not u:
        return U.dimensionless
    key = re.sub(r"^(?:°|deg(?:rees?)?\.?)(?=[cf])", "°", u.strip().lower().replace(" ", ""))
    key = re.sub(r"^°(c|f)(?:elsius|ahrenheit)$", r"°\1", key)
    return U(UNIT_ALIASES.get(key, u.strip()))


_VULGAR_FRACS = {
    "½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3,
    "⅕": 0.2, "⅖": 0.4, "⅗": 0.6, "⅘": 0.8, "⅙": 1 / 6, "⅚": 5 / 6,
    "⅛": 0.125, "⅜": 0.375, "⅝": 0.625, "⅞": 0.875,
}
_FRAC_CHARS = "".join(_VULGAR_FRACS)


def _expand_fractions(text: str) -> str:
    """Convert Unicode vulgar fractions ('3½' -> '3.5', '½' -> '0.5') and mixed/simple fractional
    percentages ('1/4%' -> '0.25%', '3 1/2%' -> '3.5%') without touching slash ratings like 277/480."""
    def _sub(m: re.Match) -> str:
        whole = int(m.group(1)) if m.group(1) else 0
        val = whole + _VULGAR_FRACS[m.group(2)]
        return f"{val:g}"

    out = re.sub(rf"(?:(\d+)\s*)?([{_FRAC_CHARS}])", _sub, text)
    def _pct_frac(m: re.Match) -> str:
        whole = int(m.group(1)) if m.group(1) else 0
        num, den = int(m.group(2)), int(m.group(3))
        if den == 0:
            return m.group(0)
        return f"{whole + num / den:g}%"

    return re.sub(r"(?:(\d+)\s+)?\b([1-9])\s*/\s*([248])\s*%", _pct_frac, out)


def qty(value, u: str | None):
    if isinstance(value, str):
        value = _expand_fractions(value)
        m = re.search(r"-?\d[\d,]*\.?\d*", value)
        if not m:
            raise ValueError(f"no number in {value!r}")
        value = float(m.group(0).replace(",", ""))
    return U.Quantity(float(value), unit(u))


@dataclass
class Decision:
    verdict: Verdict
    why: str
    exact: bool  # decided by a numeric/keyword rule (True) or left to judgement (False)


def _same_unknown_unit(a: str | None, b: str | None) -> bool:
    """'NC 35' against 'NC 40': a unit this program has no definition for can still be compared with itself."""
    name = lambda s: re.sub(r"[^a-z0-9%/]", "", str(s or "").lower()).rstrip("s")
    if not name(a) or name(a) != name(b):
        return False
    try:
        unit(a)
        return False
    except Exception:  # pint raises several kinds for text it cannot read
        return True


def _only_rounding(req: dict, value, u: str | None) -> str | None:
    """'82 C' against a minimum of 180 F is 179.6 F: short by less than the rounding of the offered number itself.
    Only where a different unit was converted; a person decides, it is neither passed nor rejected."""
    if req.get("op") not in (">=", "<=", "==") or not u or not req.get("unit"):
        return None
    target, q = qty(req["value"], req["unit"]), qty(value, u)
    if q.units == target.units:
        return None
    m = re.search(r"\d[\d,]*(?:\.(\d+))?", str(value))
    half = 0.5 * 10 ** -len((m.group(1) or "") if m else "")
    lo, hi = (U.Quantity(q.magnitude + s * half, q.units).to(target.units).magnitude for s in (-1, 1))
    if not lo <= target.magnitude <= hi:
        return None
    return f"{value} {u} is {q.to(target.units).magnitude:.4g} {req['unit']}, within rounding of {req['value']} {req['unit']}; a person decides"


def _num_ok(req: dict, q) -> bool:
    op = req.get("op", ">=")
    ru = req.get("unit")
    if op == "between":
        return qty(req["min"], ru) <= q <= qty(req["max"], ru)
    target = qty(req["value"], ru)
    # compare in the requirement's units with a small tolerance, so 50 °C meets ">= 122 °F"
    a, t = q.to(target.units).magnitude, target.magnitude
    tol = max(1e-9, abs(t) * 0.001)
    if op == ">=":
        return a >= t - tol
    if op == "<=":
        return a <= t + tol
    if op == ">":
        return a > t + tol
    if op == "<":
        return a < t - tol
    if op == "==":
        return abs(a - t) <= max(tol, abs(t) * 0.005)
    raise ValueError(f"unknown op {op}")


def _squash(s: str) -> str:
    """Lowercase and drop spaces, hyphens and dots, so '12-V' ~ '12 v' and 'solid-state' ~ 'solid state'."""
    s = s.lower().translate(str.maketrans({"‑": "-", "–": "-", "—": "-"}))
    # voltage notation: 480Y/277, 480/277 and 277/480 V all name the same system
    s = re.sub(r"\b(\d{3,5})\s*y?\s*/\s*(\d{3,5})\b",
               lambda m: "/".join(sorted((m.group(1), m.group(2)), key=int)), s)
    s = re.sub(r"(\d)\s*(?:volts?|vac|vdc|v)\b", r"\1v", s)  # '480 volts' == '480 VAC' == '480 V'
    return re.sub(r"[\s\-_.]+", "", s)


def _squash_keep_words(s: str) -> str:
    """Lowercase with hyphens as word breaks and voltage notation unified, but words kept apart."""
    s = s.lower().translate(str.maketrans({"‑": " ", "–": " ", "—": " ", "-": " "}))
    return re.sub(r"\b(\d{3,5})\s*y?\s*/\s*(\d{3,5})\b",
                  lambda m: "".join(sorted((m.group(1), m.group(2)), key=int)), s)


def terms_of(req: dict) -> tuple[list[str], str]:
    if req.get("terms"):
        return list(req["terms"]), req.get("match", "all")
    if req.get("options"):
        return list(req["options"]), "any"
    return list(req.get("keywords") or []), "all"


_CLASS_CODE = re.compile(r"\b(?:type|class|nema|grade)\s*\d+$", re.I)


def _same_code(term: str, text: str) -> bool:
    """A term that begins or ends in a digit must end there in the text too: 'Type 1' is not 'Type 12', 'UL 89' is not
    'UL 891', and a class code is not its lettered variant ('Type 3' is not 'Type 3R'). Only called after the squashed
    text was found, so it can reject a match but never create one."""
    t = term.strip().lower()
    if "/" in t or not (t[:1].isdigit() or t[-1:].isdigit()):
        return True  # voltage pairs have their own normal form; words need no boundary
    sep = r"[\s\-_.‐-―]*"
    body = sep.join(re.escape(ch) for ch in re.sub(r"[\s\-_.‐-―]+", "", t))
    before = r"(?<!\d)(?<!\d[.,])" if t[:1].isdigit() else ""
    after = ""
    if t[-1:].isdigit():
        after = r"(?!\d)(?![.,]\d)" + (r"(?![a-z])" if _CLASS_CODE.search(t) else "")
    low = text.lower()
    # not literally there (matched through a normal form such as '480 volts' = '480 VAC'): nothing to reject
    return re.search(body, low) is None or re.search(before + body + after, low) is not None


def join_split_codes(terms: list[str], clause: str) -> list[str]:
    """'NEMA', '250', 'Type', '1' taken one by one match 'NEMA 250 Type 12'. A bare number is joined to the word it follows
    in the clause, so a class code is compared as one piece."""
    out: list[str] = []
    low = re.sub(r"\s+", " ", clause.lower())
    for t in (str(x) for x in terms):
        if out and re.fullmatch(r"\d{1,4}[a-zA-Z]?", t.strip()) and f"{out[-1]} {t}".lower() in low:
            out[-1] = f"{out[-1]} {t}"
        else:
            out.append(t)
    return out


_STD_LIST = re.compile(
    r"\b(nema|ul|nfpa|ieee|ansi|iso|csa|iec|astm|asce)\s+([a-z0-9.-]+(?:\s*,\s*[a-z0-9.-]+)+)",
    re.I,
)


def _expand_standard_lists(s: str) -> str:
    """Repeat factored standard prefixes across comma lists: 'NEMA ICS10, MG1' -> '... NEMA MG1'."""
    def _rep(m: re.Match) -> str:
        prefix, body = m.group(1), m.group(2)
        items = [x.strip() for x in body.split(",") if x.strip()]
        return " ".join(f"{prefix} {it}" for it in items)

    return _STD_LIST.sub(_rep, s)


def _equiv_term(term: str, offered: str, offered_sq: str) -> bool:
    t = re.sub(r"\s+", " ", term.lower().replace("-", " ")).strip()
    low = re.sub(r"\s+", " ", offered.lower().replace("-", " "))
    if t in ("no. 2 diesel", "no 2 diesel", "no. 2 fuel oil", "no 2 fuel oil", "commercial grade no. 2"):
        has_grade = bool(re.search(r"\bno\.?\s*2(?:\s*d)?\b|\bd975\b", low))
        has_fuel = "diesel" in low or "fuel oil" in low or "d975" in low
        return has_grade and has_fuel
    if t == "full load run":
        return bool(re.search(r"\bfull\s+load\s+test(?:ing|ed|s)?\b|\b100%\s+load\s+test(?:ed|ing)?\b", low))
    if t == "factory tested":
        return "factory" in low and bool(re.search(r"\b(?:100%\s+)?load\s+test(?:ed|ing)\b|\b(?:factory|production)[- ]test(?:ed|ing)?\b", low))
    if t == "factory assembled":
        return bool(re.search(r"\bfactory[- ](?:built|assembled)\b", low))
    if t == "dc electric":
        return bool(re.search(r"\b(?:dc|\d+\s*v(?:dc)?)\b", low)) and not re.search(r"\b(?:air|pneumatic|hydraulic)\b", low)
    if t in ("low battery voltage", "low battery"):
        return bool(re.search(r"\bbattery\s+fail(?:ure)?\b|\blow\s+battery\b", low))
    if t in ("high ac voltage", "high voltage"):
        return bool(re.search(r"\bover\s*(?:&|and)?\s*(?:under\s*)?voltage\b|\bovervoltage\b", low))
    if t in ("24 v electric", "24v electric", "electric starter"):
        has_24 = "24v" in offered_sq or "24vdc" in offered_sq or "24" in re.findall(r"\b24\b", low)
        has_starter = bool(re.search(r"\bstarter\b", low)) and not re.search(r"\b(?:air|pneumatic|hydraulic)\b", low)
        if t == "electric starter":
            return has_starter
        return has_24 and has_starter
    if t in ("high engine temperature", "high coolant temperature"):
        return bool(re.search(r"\bhigh\s+(?:engine|coolant|water)\s+temp(?:erature)?\b", low))
    if t == "overspeed":
        return "overspeed" in offered_sq
    if t == "prototype test":
        return bool(re.search(r"\bprototype\b", low) and re.search(r"\btest(?:ed|ing|s)?\b", low))
    if t in ("fan cooled", "fan cooling"):
        return bool(re.search(r"\b(?:pusher|suction|cooling|radiator|engine[- ]driven)\s+fan\b|\bfan[- ]cool(?:ed|ing)\b", low))
    if t in ("ac output metering", "ac metering", "output metering"):
        return "voltmeter" in low and ("ammeter" in low or "current meter" in low)
    if t in ("engine control", "engine control functions", "engine controls"):
        return "engine" in low and bool(re.search(r"\belectronic\s+governor\b|\bengine\s+controls?\b|\b(?:manual\s+and\s+)?auto(?:matic)?\s+start\b", low))
    if t in ("alternator control", "alternator control functions", "generator control"):
        return bool(re.search(r"\balternator\s+avr\b|\bautomatic\s+voltage\s+regulator\b|\balternator\s+controls?\b", low))
    if t in ("status indication lamps", "indication lamps", "indicator lights", "status lamps"):
        return bool(re.search(r"\b(?:led\s+(?:lights?|indicators?)|status\s+(?:lights?|lamps?|indicators?)|indication\s+lamps?)\b", low))
    if t == "negative ground":
        return bool(re.search(r"\bnegative\s+ground(?:ed)?\b|\bground\s*\([^)]*negative[^)]*\)\s*negative\b", low))
    if t in ("4 cycle", "four cycle"):
        return bool(re.search(r"\b(?:4|four)[- ]?(?:cycle|stroke)\b", low))
    if t in ("nema 3r", "nema type 3r", "type 3r"):
        return bool(re.search(r"\bnema\s*(?:250\s*)?(?:type\s*)?3r\b", low))
    return False


def _text_ok(req: dict, offered: str) -> bool:
    terms, how = terms_of(req)
    if not terms:
        return False
    expanded = _expand_standard_lists(offered)
    o = _squash(expanded)
    def code_match(term: str) -> bool:
        # Drawing codes often insert or omit spaces and "No.". Only compact
        # terms containing a digit; ordinary prose still needs word matching.
        if not re.search(r"\d", term):
            return False
        compact = lambda s: re.sub(r"\bno\.?\b|[^a-z0-9]", "", s.lower())
        needle = compact(term)
        hay = compact(expanded)
        at = hay.find(needle) if len(needle) >= 5 else -1
        while at >= 0:
            tail = hay[at + len(needle):at + len(needle) + 1]
            head = hay[at - 1:at] if at else ""
            if not (needle[-1].isdigit() and tail.isdigit()) and not (needle[0].isdigit() and head.isdigit()):
                return _same_code(term, expanded) if _CLASS_CODE.search(term.strip()) else True
            at = hay.find(needle, at + 1)
        return False

    hits = [((_squash(t) in o and _same_code(t, expanded)) or code_match(t) or _equiv_term(t, expanded, o))
            for t in terms]
    return any(hits) if how == "any" else all(hits)


def decide(req: dict, offer: dict | None, evidence: str = "") -> Decision:
    """Decide one requirement against what the submittal offers.

    `evidence` is the verified submittal quote; text requirements are matched against the offered
    values plus that quote (a single offered value), since datasheets often state a feature in the
    sentence around the value.
    """
    kind = req.get("kind", "numeric")
    if kind == "numeric":
        fields = ("min", "max") if req.get("op") == "between" else ("value",)
        if any(req.get(field) in (None, "") for field in fields):
            return Decision(Verdict.unclear, "numeric requirement has no comparison target; engineer must read the specification", False)
    if not offer or not offer.get("values"):
        return Decision(Verdict.missing, "not stated in the submittal", True)
    values = [v for v in offer["values"] if v not in (None, "")]
    if not values:
        return Decision(Verdict.missing, "not stated in the submittal", True)
    if kind == "numeric" and req.get("unit") and not offer.get("unit"):
        stated = " ".join([evidence, *(str(v) for v in values)])
        aliases = [req["unit"], *(UNIT_WORDS.get(str(req["unit"]).lower(), []))]
        if not any(re.search(rf"\d[\d.,]*\s*{re.escape(a.strip())}\b", stated, re.I)
                   for a in aliases if a.strip()):
            return Decision(Verdict.unclear, "offered value has no verified unit; confirm the unit before comparing", False)
    if kind == "numeric" and req.get("op") == "between" and len(values) == 1:
        # A signal span such as 4-20 mA is two positive endpoints, not -20 mA.
        # Decide only an exact, unit-matched span; other span semantics go to a person.
        span = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[-–—]\s*(\d+(?:\.\d+)?)\s*([A-Za-z%°/]+)?\s*", str(values[0]))
        if span:
            offered_unit = span.group(3) or offer.get("unit") or req.get("unit")
            try:
                low = qty(span.group(1), offered_unit).to(unit(req.get("unit"))).magnitude
                high = qty(span.group(2), offered_unit).to(unit(req.get("unit"))).magnitude
                need_low, need_high = float(req["min"]), float(req["max"])
                if (low <= high and abs(low - need_low) <= max(1e-9, abs(need_low) * .001)
                        and abs(high - need_high) <= max(1e-9, abs(need_high) * .001)):
                    return Decision(Verdict.complies, f"offered span {values[0]} matches {_describe(req)}", True)
                return Decision(Verdict.unclear, f"offered span {values[0]} differs from {_describe(req)}; confirm the required range", False)
            except (pint.errors.DimensionalityError, pint.errors.UndefinedUnitError, ValueError):
                return Decision(Verdict.unclear, f"could not compare offered span {values[0]} with {_describe(req)}", False)
    if kind != "numeric":
        terms, how = terms_of(req)
        if how == "all" or len(values) == 1:
            # several features of one product, not alternatives: judge them together with the quote
            joined = "; ".join(str(v) for v in values)
            if evidence and _squash(evidence) not in _squash(joined):
                joined = f"{joined} {evidence}"
            values = [joined]
    else:
        values, err = _single_numbers(values, offer.get("unit") or req.get("unit"))
        if err:
            return Decision(Verdict.unclear, err, False)
    if kind == "numeric":
        if not req.get("unit") and offer.get("unit") and str(offer["unit"]).strip() not in ("", "dimensionless"):
            return Decision(Verdict.unclear, f"requirement has no verified unit; offered {', '.join(map(str, values))} {offer['unit']} cannot be compared safely", False)
        fr, fo = _family(req.get("unit")), _family(offer.get("unit") or req.get("unit"))
        if fr and fo and fr != fo:
            return Decision(Verdict.unclear, f"submittal states {offer.get('unit')}, requirement is in "
                                             f"{req.get('unit')}; real (kW) and apparent (kVA) power differ", False)
    try:
        if kind == "numeric":
            unit_arg = offer.get("unit") or req.get("unit")
            compare_req = req
            if _same_unknown_unit(req.get("unit"), unit_arg):
                need_said = _describe(req)
                d = decide({**req, "unit": None}, {**offer, "unit": None})
                return Decision(d.verdict, d.why.replace(_describe({**req, "unit": None}), need_said), d.exact)
            if (req.get("op") == "between" and float(req["min"]) < 0
                    and abs(float(req["min"]) + float(req["max"])) <= 1e-6):
                bound = abs(qty(req["max"], req.get("unit")).to(unit_arg or req.get("unit")).magnitude) if (unit_arg and req.get("unit")) else abs(float(req["max"]))
                for v in values:
                    if isinstance(v, str) and re.match(r"^\s*(?:±|\+/-|\+\s*/\s*-)", v):
                        q = qty(v, unit_arg)
                        ru = req.get("unit")
                        max_q = qty(abs(float(req["max"])), ru).to(q.units).magnitude
                        if q.magnitude > max_q + max(1e-9, abs(max_q) * 0.001):
                            shown_v = ", ".join(f"{x} {offer.get('unit') or ''}".strip() for x in values)
                            return Decision(Verdict.unclear,
                                            f"symmetrical range {shown_v} exceeds {_describe(req)}; confirm whether requirement is a minimum adjustment span or maximum tolerance",
                                            False)
            results = [_num_ok(compare_req, qty(v, unit_arg)) for v in values]
            offered_unit = str(offer.get("unit") or "")
            shown = ", ".join(str(v) if offered_unit and re.search(rf"\b{re.escape(offered_unit.rstrip('s'))}s?\s*$", str(v), re.I)
                              else f"{v} {offered_unit}".strip() for v in values)
            if len(values) == 1 and not results[0]:
                near = _only_rounding(compare_req, values[0], unit_arg)
                if near:
                    return Decision(Verdict.unclear, near, False)
        else:
            results = [_text_ok(req, str(v)) for v in values]
            shown = "; ".join(str(v) for v in values)
    except (pint.errors.DimensionalityError, pint.errors.UndefinedUnitError, ValueError) as e:
        return Decision(Verdict.unclear, f"could not compare units: {e}", False)

    need = _describe(compare_req if kind == "numeric" and 'compare_req' in locals() else req)
    if kind != "numeric" and req.get("prohibited"):
        said = set(re.findall(r"[a-z0-9]+", _squash_keep_words(" ".join(str(v) for v in values))))
        if any(results) or any(set(re.findall(r"[a-z0-9]+", _squash_keep_words(str(t)))) <= said for t in terms_of(req)[0]):
            return Decision(Verdict.deviates, f"offered {shown}, which the specification does not permit "
                                              f"({', '.join(terms_of(req)[0])})", True)
        return Decision(Verdict.unclear, f"the specification does not permit {', '.join(terms_of(req)[0])}; the quote does "
                                         "not say whether it is used", False)
    if len(values) > 1 and offer.get("selected") is not True:
        if all(results):
            return Decision(Verdict.complies, f"all offered options ({shown}) meet {need}", True)
        if not any(results):
            return Decision(Verdict.deviates, f"no offered option ({shown}) meets {need}", True)
        return Decision(Verdict.unclear, f"options {shown} offered, only some meet {need}; "
                                         "the selected option is not marked", True)
    ok = results[0] if len(values) == 1 else all(results)
    if ok:
        return Decision(Verdict.complies, f"offered {shown} meets {need}", True)
    return Decision(Verdict.deviates, f"offered {shown} does not meet {need}", True)


_NUM = re.compile(r"-?\d[\d,]*\.?\d*")
_WORD_NUMBERS = {w: n for n, w in enumerate(
    "one two three four five six seven eight nine ten eleven twelve".split(), 1)}
_WORD_NUMBER = re.compile(r"\b(" + "|".join(_WORD_NUMBERS) + r")\b", re.I)
_RATED = re.compile(r"\b\d[\d,]*\.?\d*\s*(?:k?va|k?w|k?v(?:ac|dc)?|k?a|amps?|amperes?|volts?|hz|hp|rpm|mm|in(?:ch(?:es)?)?|ft|"
                    r"gal|%)(?![a-z])", re.I)


def _count_text(v: str) -> str:
    """For a requirement that counts things ('minimum of 4 devices'): 'Two 400 A provisions' is 2, not 400."""
    return _WORD_NUMBER.sub(lambda m: str(_WORD_NUMBERS[m.group(1).lower()]), _RATED.sub(" ", v))


# words that qualify a number ("up to 8 units", "at least 10 min") without turning it into a label
_QUALIFIERS = {"up", "to", "at", "least", "most", "over", "under", "than", "less", "more", "min", "max", "minimum", "maximum",
               "approx", "approximately", "about", "around", "nominal", "units", "unit"}


def _single_numbers(values: list, u: str | None) -> tuple[list, str | None]:
    """Each value must be one number. '528.3 (139.6)' is ambiguous unless the unit marks one of them."""
    out = []
    for v in values:
        if not isinstance(v, str):
            out.append(v)
            continue
        v = _expand_fractions(v)
        if not u and (_RATED.search(v) or _WORD_NUMBER.search(v)):
            counts = _NUM.findall(_count_text(v))
            if len(counts) != 1:
                return [], f"reported value {v!r} does not state one count; not guessing"
            out.append(counts[0])
            continue
        # A table label returned as a value ('Peak motor starting kVA: (35% dip for voltages') is not a number:
        # its '35' would be read as 35 kVA. Allow a unit and at most two other words around the number.
        words = [w for w in re.findall(r"[a-z]+", v.lower()) if w not in UNIT_ALIASES and w not in UNIT_WORDS and w not in _QUALIFIERS]
        if len(words) > 2:
            return [], f"reported value {v!r} reads like a label, not a number; not guessing"
        nums = _NUM.findall(v)
        if len(nums) <= 1:
            out.append(v)
            continue
        if u:  # a number written right before the unit wins: "139.6 gph"
            m = re.search(r"(-?\d[\d,]*\.?\d*)\s*\(?\s*" + re.escape(u.strip()), v, re.I)
            if m:
                out.append(m.group(1))
                continue
        return [], f"value {v!r} holds several numbers and none is marked as {u}; not guessing"
    return out, None


UNIT_WORDS = {"kva": ["kva"], "kw": ["kw", "kwe", "ekw"], "w": ["watt", " w", "w "], "v": ["v", "volt"], "a": ["amp", " a "],
              "hz": ["hz"], "rpm": ["rpm"], "fpm": ["fpm", "ft/min", "ft./min", "feet per minute"],
              "gph": ["gph", "gal/hr", "gal./hr", "gal/h"], "l/hr": ["l/hr", "lph", "l/h"],
              "°f": ["°f", "deg f", "degf", "(f)", "f)"], "°c": ["°c", "deg c", "degc", "(c)"], "%": ["%", "percent"],
              "h": ["hour", "hr", " h"], "hp": ["hp", "horsepower"], "ft": ["ft", "feet", "'"], "psi": ["psi"],
              "ka": ["ka"], "db": ["db"], "gal": ["gal"], "l": ["liter", "litre", " l"]}


def unit_in_text(unit: str | None, text: str) -> bool:
    """Is the unit (or a common spelling of it) written in `text`? Dimensionless / unknown units pass."""
    if not unit:
        return True
    key = unit.strip().lower()
    if key in ("°c", "c", "degc", "deg c") and re.search(r"\d\s*(?:°|deg(?:rees?)?\.?)?\s*c(?:elsius)?\b", text, re.I):
        return True
    if key in ("°f", "f", "degf", "deg f") and re.search(r"\d\s*(?:°|deg(?:rees?)?\.?)?\s*f(?:ahrenheit)?\b", text, re.I):
        return True
    words = UNIT_WORDS.get(key)
    if words is None:
        return True
    t = " " + re.sub(r"\s+", " ", text.lower()) + " "
    return any(w in t for w in words)


def _token_values(tok: str) -> list[float]:
    """A digit run with commas. '1,500' is a thousand-separated number; '0,50' and '2,1' are decimal commas
    (European datasheets); anything else ('6,12,16') is a list."""
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", tok):
        return [float(tok.replace(",", ""))]
    if re.fullmatch(r"\d+,\d{1,2}", tok):
        return [float(tok.replace(",", "."))]
    return [float(p) for p in tok.split(",") if re.fullmatch(r"\d+(?:\.\d+)?", p)]


def numbers_in(text: str) -> list[float]:
    """Every number in the text. A '-' is a minus sign only when it stands alone before the digits ('-40 C'); in a
    range ('1590--2000', '10-40') or a tolerance ('+/-0.25') it is punctuation, so the number stays positive."""
    text = _expand_fractions(text)
    out = []
    for m in re.finditer(r"\d[\d,]*\.?\d*", text):
        tok = m.group(0).rstrip(".,")
        prev = text[m.start() - 1] if m.start() >= 1 else ""
        before = text[m.start() - 2] if m.start() >= 2 else ""
        neg = prev in "-\u2212" and prev != "" and (before == "" or before.isspace() or before in "(=<>:,;[")
        for v in _token_values(tok):
            out.append(-v if neg else v)
    return out


def values_in_quote(values: list, quote: str) -> list:
    """Reported numeric values that do NOT occur as numbers in the quote (a real quote can still not
    support the claim: 'Ambient design, F 104' does not support a reported 122)."""
    have = numbers_in(quote) + [float(_WORD_NUMBERS[w.lower()]) for w in _WORD_NUMBER.findall(quote)]
    bad = []
    for v in values:
        nums = numbers_in(str(v))
        if nums and not any(abs(nums[0] - h) <= 1e-9 + abs(h) * 1e-6 for h in have):
            bad.append(v)
    return bad


def _family(u: str | None) -> str | None:
    """pint gives kW and kVA the same dimension; procurement must not. Returns 'W', 'VA' or None."""
    if not u:
        return None
    k = u.strip().lower().replace(" ", "")
    if k in {"kva", "mva", "va", "skva"}:
        return "VA"
    if k in {"kw", "kwe", "ekw", "kwm", "mw", "w"}:
        return "W"
    return None


def _describe(req: dict) -> str:
    if req.get("kind", "numeric") == "numeric":
        if req.get("op") == "between":
            return f"{req['min']}–{req['max']} {req.get('unit') or ''}".strip()
        return f"{req.get('op', '>=')} {req.get('value')} {req.get('unit') or ''}".strip()
    terms, how = terms_of(req)
    if req.get("prohibited"):
        return "not permitted: " + ", ".join(terms)
    return ("one of: " if how == "any" else "all of: ") + ", ".join(terms)
