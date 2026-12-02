#!/usr/bin/env python3
"""American English check: finds UK spellings and UK terms in a mod's English texts.

Every DTM mod is written in American English: color, center, plow, tire, gray, organize, canceled; cover crop,
not catch crop; corn, not maize; truck, not lorry. spec_coverage.py runs this check as part of the spec check
(spec-check in the shared build); it also runs on its own:

    python american_english.py --mod DIR      the mod's English texts (below)
    python american_english.py FILE...        any text files (.md, .xml, .lua, ...)

The mod's English texts: every <en> in modDesc.xml (title, description, l10n), the values (never the keys) in
the English l10n file (<l10n filenamePrefix="...">_en.xml), and the .md files in the mod's root, under docs/ and
under modhub/ (the ModHub description).
Code in markdown (`inline` and fenced blocks) is skipped: names in code can't always change (savegame keys,
l10n keys, the game's API). Exit code 1 when it finds something.
Python 3.8+, standard library only.
"""
from __future__ import annotations

import os
import re
import sys
import xml.parsers.expat
from dataclasses import dataclass

# -our words: colour -> color, with their endings (colours, coloured, colourful, favourite, behavioural, ...)
OUR = ("colour", "behaviour", "favour", "honour", "labour", "neighbour", "harbour", "rumour", "vapour", "flavour",
       "armour", "odour", "humour", "savour", "endeavour", "parlour", "rigour", "vigour", "saviour", "splendour",
       "tumour", "valour", "clamour", "candour", "ardour", "demeanour")
OUR_ENDINGS = ("", "s", "ed", "ing", "ful", "fully", "less", "able", "ably", "ite", "ites", "er", "ers", "al",
               "hood", "hoods", "y")
# -ise words: organise -> organize (organised, organising, organisation, fertiliser, ...)
ISE = ("organ", "real", "recogn", "priorit", "optim", "initial", "minim", "maxim", "custom", "summar", "synchron",
       "util", "apolog", "categor", "author", "final", "normal", "visual", "special", "standard", "sanit", "fertil",
       "pressur", "character", "emphas", "memor", "personal", "local", "central", "capital", "critic", "digit",
       "energ", "equal", "familiar", "general", "harmon", "ideal", "industrial", "mechan", "mobil", "modern",
       "monet", "neutral", "polar", "popular", "rational", "serial", "stabil", "steril", "subsid", "symbol",
       "theor", "vandal", "victim", "global", "hospital", "item", "marginal", "material", "motor", "random",
       "token", "econom")
ISE_ENDINGS = ("ise", "ised", "ises", "ising", "iser", "isers", "isation", "isations", "isable")
# -yse words: analyse -> analyze ("analyses" is also the plural of analysis, so it isn't listed)
YSE = ("anal", "paral", "catal", "dial")
YSE_ENDINGS = ("yse", "ysed", "ysing", "yser", "ysers")
# -re words: centre -> center
RE_WORDS = ("centre", "metre", "kilometre", "centimetre", "millimetre", "litre", "millilitre", "fibre", "theatre",
            "calibre", "sabre", "spectre", "sombre", "lustre", "meagre")
RE_ENDINGS = ("", "s", "d")
# everything else, with its forms
OTHER = {
    "travelled": "traveled", "travelling": "traveling", "traveller": "traveler", "travellers": "travelers",
    "cancelled": "canceled", "cancelling": "canceling", "labelled": "labeled", "labelling": "labeling",
    "modelled": "modeled", "modelling": "modeling", "levelled": "leveled", "levelling": "leveling",
    "fuelled": "fueled", "fuelling": "fueling", "signalled": "signaled", "signalling": "signaling",
    "totalled": "totaled", "totalling": "totaling", "channelled": "channeled", "tunnelled": "tunneled",
    "dialled": "dialed", "dialling": "dialing", "equalled": "equaled", "marvellous": "marvelous",
    "counsellor": "counselor", "jewellery": "jewelry",
    "tyre": "tire", "tyres": "tires", "plough": "plow", "ploughs": "plows", "ploughed": "plowed",
    "ploughing": "plowing", "aluminium": "aluminum", "grey": "gray", "greys": "grays", "greyed": "grayed",
    "greyish": "grayish", "programme": "program", "programmes": "programs", "catalogue": "catalog",
    "catalogues": "catalogs", "dialogue": "dialog", "dialogues": "dialogs", "analogue": "analog",
    "cheque": "check", "cheques": "checks", "kerb": "curb", "kerbs": "curbs", "storey": "story",
    "storeys": "stories", "licence": "license", "licences": "licenses", "defence": "defense",
    "offence": "offense", "pretence": "pretense", "practise": "practice", "practised": "practiced",
    "practises": "practices", "practising": "practicing", "mould": "mold", "moulds": "molds",
    "mouldy": "moldy", "manoeuvre": "maneuver", "manoeuvres": "maneuvers", "manoeuvred": "maneuvered",
    "manoeuvring": "maneuvering", "sceptical": "skeptical", "whilst": "while", "amongst": "among",
    "learnt": "learned", "enrol": "enroll", "enrolment": "enrollment", "fulfil": "fulfill",
    "fulfilment": "fulfillment", "skilful": "skillful", "wilful": "willful", "instalment": "installment",
    "instalments": "installments", "ageing": "aging", "judgement": "judgment", "judgements": "judgments",
    "acknowledgement": "acknowledgment", "draught": "draft", "cosy": "cozy", "yoghurt": "yogurt",
    "artefact": "artifact", "artefacts": "artifacts", "speciality": "specialty", "maths": "math",
    "fibreglass": "fiberglass", "pyjamas": "pajamas",
    # terms: the American word for the same thing
    "maize": "corn", "rapeseed": "canola", "lorry": "truck", "lorries": "trucks", "petrol": "gasoline",
    "windscreen": "windshield", "windscreens": "windshields", "spanner": "wrench", "spanners": "wrenches",
    "fortnight": "two weeks", "fortnights": "two-week periods",
}
# UK terms of two words; group 1 keeps the plural
PHRASES = (
    (r"catch[ -]crop(s?)", r"cover crop\1"),
    (r"oilseed rape", r"canola"),
    (r"muck spreader(s?)", r"manure spreader\1"),
    (r"silage clamp(s?)", r"bunker silo\1"),
    (r"car park(s?)", r"parking lot\1"),
)


def _words():
    words = dict(OTHER)
    for w in OUR:
        for e in OUR_ENDINGS:
            words[w + e] = w[:-3] + "or" + e
    for stem in ISE:
        for e in ISE_ENDINGS:
            words[stem + e] = stem + "iz" + e[2:]
    for stem in YSE:
        for e in YSE_ENDINGS:
            words[stem + e] = stem + "yz" + e[2:]
    for w in RE_WORDS:
        for e in RE_ENDINGS:
            words[w + e] = w[:-2] + "er" + ("ed" if e == "d" else e)
    return words


WORDS = _words()
WORD_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]+(?![A-Za-z0-9_])")
PHRASE_RES = [(re.compile(r"(?<![A-Za-z])" + p + r"(?![A-Za-z])", re.I), us) for p, us in PHRASES]


@dataclass
class Hit:
    file: str
    line: int
    british: str
    american: str

    def message(self):
        return f"'{self.british}' is British English: write '{self.american}' (DTM mods use American English)"


def match_case(src, dst):
    if len(src) > 1 and src.isupper():
        return dst.upper()
    if src[:1].isupper():
        return dst[:1].upper() + dst[1:]
    return dst


def find(text):
    """[(offset, british, american)] in text."""
    found = []
    for rx, us in PHRASE_RES:
        for m in rx.finditer(text):
            found.append((m.start(), m.group(0), match_case(m.group(0), m.expand(us))))
    for m in WORD_RE.finditer(text):
        us = WORDS.get(m.group(0).lower())
        if us:
            found.append((m.start(), m.group(0), match_case(m.group(0), us)))
    return sorted(found)


def shown(path):
    try:
        path = os.path.relpath(path)
    except ValueError:
        pass
    return path.replace(os.sep, "/")


def _hits(path, line, text):
    return [Hit(shown(path), line + text[:off].count("\n"), uk, us) for off, uk, us in find(text)]


def scan_text(path, markdown=None):
    """Any text file; in markdown (by default: a .md file) code spans and fenced blocks are skipped."""
    if markdown is None:
        markdown = path.lower().endswith(".md")
    try:
        with open(path, "rb") as fh:
            text = fh.read().decode("utf-8-sig", errors="replace")
    except OSError:
        return []
    hits, fence = [], False
    for no, line in enumerate(text.splitlines(), 1):
        if markdown:
            if line.strip().startswith(("```", "~~~")):
                fence = not fence
                continue
            if fence:
                continue
            line = re.sub(r"`[^`]*`", " ", line)
            line = re.sub(r"\]\([^)]*\)|https?://\S+", " ", line)   # link targets and addresses
        hits += _hits(path, no, line)
    return hits


def scan_xml(path, attrs=None, data_in=("en",)):
    """Text inside elements named in data_in (anywhere below them), and the attributes attrs {tag: (names)}."""
    hits = []
    stack = []
    p = xml.parsers.expat.ParserCreate()

    def start(tag, a):
        stack.append(tag)
        for name in (attrs or {}).get(tag, ()):
            if a.get(name):
                hits.extend(_hits(path, p.CurrentLineNumber, a[name]))

    def data(text):
        if any(t in data_in for t in stack):
            hits.extend(_hits(path, p.CurrentLineNumber, text))

    p.StartElementHandler = start
    p.EndElementHandler = lambda tag: stack.pop()
    p.CharacterDataHandler = data
    try:
        with open(path, "rb") as fh:
            p.Parse(fh.read(), True)
    except (OSError, xml.parsers.expat.ExpatError):
        return []   # fs25_mod.py reports XML that doesn't parse
    return hits


def mod_files(root, extra_dirs=()):
    """The files scan_mod reads: (path, kind) with kind 'moddesc', 'l10n' or 'md'."""
    out = []
    md = os.path.join(root, "modDesc.xml")
    if os.path.isfile(md):
        out.append((md, "moddesc"))
        with open(md, "rb") as fh:
            text = fh.read().decode("utf-8", errors="replace")
        m = re.search(r"<l10n\b[^>]*\bfilenamePrefix\s*=\s*\"([^\"]+)\"", text)
        if m:
            en = os.path.join(root, *m.group(1).replace("\\", "/").split("/")) + "_en.xml"
            if os.path.isfile(en):
                out.append((en, "l10n"))
    md_files = [os.path.join(root, n) for n in sorted(os.listdir(root)) if n.lower().endswith(".md")]
    for top in (os.path.join(root, "docs"), os.path.join(root, "modhub")) + tuple(extra_dirs):
        for dirpath, dirnames, filenames in os.walk(top):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            md_files += [os.path.join(dirpath, n) for n in sorted(filenames) if n.lower().endswith(".md")]
    seen = set()
    for f in md_files:
        key = os.path.normcase(os.path.abspath(f))
        if key not in seen and os.path.isfile(f):
            seen.add(key)
            out.append((f, "md"))
    return out


def scan_mod(root, extra_dirs=()):
    """Every hit in the mod's English texts (root None: only the .md files in extra_dirs)."""
    files = mod_files(root, extra_dirs) if root else \
        [(os.path.join(d, n), "md") for top in extra_dirs for d, _, names in os.walk(top)
         for n in sorted(names) if n.lower().endswith(".md")]
    hits = []
    for path, kind in files:
        if kind == "moddesc":
            hits += scan_xml(path)
        elif kind == "l10n":
            hits += scan_xml(path, attrs={"text": ("text",), "e": ("v",)}, data_in=("text",))
        else:
            hits += scan_text(path)
    return hits


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if args else 2
    if args[0] == "--mod":
        if len(args) != 2 or not os.path.isdir(args[1]):
            print("usage: american_english.py --mod DIR", file=sys.stderr)
            return 2
        hits = scan_mod(args[1])
    else:
        hits = [h for f in args for h in (scan_xml(f) if f.lower().endswith(".xml") and
                                          os.path.basename(f).lower() == "moddesc.xml" else scan_text(f))]
    for h in hits:
        print(f"{h.file}:{h.line}: {h.message()}")
    print(f"{len(hits)} British spelling(s) or term(s)" if hits else "American English: nothing British found")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
