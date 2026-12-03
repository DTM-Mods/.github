#!/usr/bin/env python3
"""ci/american_english.py, the American English check (docs/specs/english.md).

    python ci/tests/test_american_english.py

The fixture mod of test_spec_coverage.py covers the basics; this test covers the word list, every kind of file
`--mod` reads, and the command line.
"""
import importlib.util
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testlib import CI, TempDir, check, done, py, write  # noqa: E402

SCRIPT = os.path.join(CI, "american_english.py")


def load():
    spec = importlib.util.spec_from_file_location("american_english", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["american_english"] = module
    spec.loader.exec_module(module)
    return module


def words(en, text):
    return [(uk, us) for _, uk, us in en.find(text)]


def main():
    en = load()
    got = dict(words(en, "colour colours coloured colourful favourite behavioural neighbours honour "
                         "organise organised organising organisation fertiliser realise analysed analyse "
                         "centre metres litre fibre theatre travelled cancelled labelled modelling tyre tyres plough "
                         "ploughing grey greyed aluminium licence programme catalogue dialogue whilst amongst learnt"))
    want = {"colour": "color", "colours": "colors", "coloured": "colored", "colourful": "colorful",
            "favourite": "favorite", "behavioural": "behavioral", "neighbours": "neighbors", "honour": "honor",
            "organise": "organize", "organised": "organized", "organising": "organizing",
            "organisation": "organization", "fertiliser": "fertilizer", "realise": "realize", "analysed": "analyzed",
            "analyse": "analyze", "centre": "center", "metres": "meters", "litre": "liter", "fibre": "fiber",
            "theatre": "theater", "travelled": "traveled", "cancelled": "canceled", "labelled": "labeled",
            "modelling": "modeling", "tyre": "tire", "tyres": "tires", "plough": "plow", "ploughing": "plowing",
            "grey": "gray", "greyed": "grayed", "aluminium": "aluminum", "licence": "license", "programme": "program",
            "catalogue": "catalog", "dialogue": "dialog", "whilst": "while", "amongst": "among", "learnt": "learned"}
    diff = {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v}
    check(not diff and len(got) == len(want), f"ENG-001 British spellings with their American form ({diff})")

    got = words(en, "maize, rapeseed, oilseed rape, lorry, lorries, petrol, catch crop, catch-crops, muck spreaders, "
                    "silage clamp, car parks")
    check(got == [("maize", "corn"), ("rapeseed", "canola"), ("oilseed rape", "canola"), ("lorry", "truck"),
                  ("lorries", "trucks"), ("petrol", "gasoline"), ("catch crop", "cover crop"),
                  ("catch-crops", "cover crops"), ("muck spreaders", "manure spreaders"),
                  ("silage clamp", "bunker silo"), ("car parks", "parking lots")],
          f"ENG-002 British terms with the American one, plurals kept ({got})")
    got = words(en, "COLOUR Colour colour MAIZE Catch Crop")
    check(got == [("COLOUR", "COLOR"), ("Colour", "Color"), ("colour", "color"), ("MAIZE", "CORN"),
                  ("Catch Crop", "Cover crop")], f"ENG-003 the case is kept ({got})")
    got = words(en, "analyses exercise promise advertise acre parameter spelt ui_colour ColourPicker colour2 _grey "
                    "grey_x x.colour")
    check(got == [("colour", "color")], f"ENG-004 shared words and words inside names aren't reported ({got})")

    with TempDir() as mod:
        write(mod, "modDesc.xml", "\n".join([
            '<?xml version="1.0" encoding="utf-8"?>',
            '<modDesc descVersion="116">',
            "    <title><en>Grey Tools</en><de>grey</de></title>",
            "    <description>",
            "        <en><![CDATA[Line one.",
            "Line two.",
            "Line three has a tyre.]]></en>",
            "        <de><![CDATA[colour ist deutsch hier]]></de>",
            "    </description>",
            '    <l10n filenamePrefix="texts/lang">',
            '        <text name="ui_colour"><en>Pick a <b>colour</b></en><de>Farbe</de></text>',
            "    </l10n>",
            '    <other name="grey">not English text</other>',
            "</modDesc>"]) + "\n")
        write(mod, "texts/lang_en.xml", "\n".join([
            '<l10n><texts>',
            '<text name="ui_grey" text="Litre"/>',
            '<text name="key_centre">Centre</text>',
            '<e k="ui_tyre" v="Tyre"/>',
            '<other v="plough"/>',
            "</texts></l10n>"]) + "\n")
        write(mod, "texts/lang_de.xml", '<l10n><texts><text name="a" text="colour"/></texts></l10n>\n')
        write(mod, "README.md", "\n".join([
            "# Mod", "", "Grey [link](https://example.com/colour) and https://example.com/centre here.",
            "`colour` in code.", "~~~", "plough", "~~~", "Analyse it."]) + "\n")
        write(mod, "docs/sub/notes.md", "Organise.\n")
        write(mod, "docs/.hidden/x.md", "colour\n")
        write(mod, "docs/plain.txt", "colour\n")
        write(mod, "modhub/description.md", "Tyres.\n")
        write(mod, "other/x.md", "colour\n")
        write(mod, "scripts/x.lua", "-- colour\n")
        code, out, err = py(SCRIPT, "--mod", mod)
        lines = out.splitlines()

        def at(file, line, word):
            return any(l.startswith(f"{file}:{line}: '{word}' is British English") for l in
                       (x.replace(os.sep, "/").split(os.path.basename(mod) + "/", 1)[-1] for x in lines))
        check(at("modDesc.xml", 3, "Grey") and not at("modDesc.xml", 3, "grey"),
              "ENG-010 every <en> in modDesc (the title), not other languages")
        check(at("modDesc.xml", 7, "tyre"), "ENG-014 ENG-010 a hit in the description is on its own line")
        check(at("modDesc.xml", 11, "colour") and not any("ui_colour" in l for l in lines),
              "ENG-010 everything under an <en> (l10n texts in modDesc), never the keys")
        check(not at("modDesc.xml", 8, "colour") and not at("modDesc.xml", 13, "grey"),
              "ENG-010 other languages and other elements of modDesc aren't read")
        check(at("texts/lang_en.xml", 2, "Litre") and at("texts/lang_en.xml", 3, "Centre")
              and at("texts/lang_en.xml", 4, "Tyre"),
              "ENG-010 the English l10n file: the text attribute, <text> contents and <e v=...>")
        check(not any("ui_grey" in l or "key_centre" in l or "ui_tyre" in l or "plough" in l or "lang_de" in l
                      for l in lines), "ENG-010 l10n keys, other attributes and other languages aren't read")
        check(at("README.md", 3, "Grey") and not any("example.com" in l for l in lines)
              and sum(1 for l in lines if "README.md:3:" in l) == 1,
              "ENG-011 link targets and web addresses are skipped")
        check(not at("README.md", 4, "colour") and not at("README.md", 6, "plough") and at("README.md", 8, "Analyse"),
              "ENG-011 code spans and fenced blocks (``` or ~~~) are skipped")
        check(at("docs/sub/notes.md", 1, "Organise") and at("modhub/description.md", 1, "Tyres"),
              "ENG-010 the .md files anywhere under docs/ and modhub/")
        check(not any(".hidden" in l or "plain.txt" in l or "other/x.md" in l or "x.lua" in l for l in lines),
              "ENG-010 dot folders, other file types and other folders aren't read")
        hits = [l for l in lines if "is British English" in l]
        check(code == 1 and lines[-1] == f"{len(hits)} British spelling(s) or term(s)" and len(hits) == 10,
              f"ENG-020 the count at the end, exit 1 ({len(hits)})")
        check(any(l.endswith("modDesc.xml:7: 'tyre' is British English: write 'tire' (DTM mods use American English)")
                  for l in lines), "ENG-020 the hit's format")

        write(mod, "broken/modDesc.xml", "<modDesc><title><en>Colour</en></title>")
        write(mod, "single/modDesc.xml", "<modDesc><title><en>Colour</en><de>colour</de></title></modDesc>")
        write(mod, "single/data.xml", "<a>colour <en>x</en></a>")
        write(mod, "single/script.lua", 'print("Grey") -- `colour`\n')
        write(mod, "single/notes.md", "`colour` here\n")
        code, out, err = py(SCRIPT, os.path.join(mod, "broken", "modDesc.xml"))
        check(code == 0 and "nothing British found" in out, "ENG-013 an XML file that doesn't parse gives no hits")
        code, out, err = py(SCRIPT, *(os.path.join(mod, "single", f) for f in
                                      ("modDesc.xml", "data.xml", "script.lua", "notes.md")))
        lines = [l.replace(os.sep, "/") for l in out.splitlines()]
        check(sum("single/modDesc.xml:1: 'Colour'" in l for l in lines) == 1 and not any("'colour'" in l and "modDesc" in l
                                                                                         for l in lines),
              "ENG-012 a file named modDesc.xml: only its <en> texts")
        check(any("single/data.xml:1: 'colour'" in l for l in lines), "ENG-012 any other XML: plain text")
        check(any("single/script.lua:1: 'Grey'" in l for l in lines) and any("single/script.lua:1: 'colour'" in l
                                                                             for l in lines),
              "ENG-012 any other file: plain text (code spans only count in markdown)")
        check(not any("notes.md" in l for l in lines), "ENG-012 a .md file: markdown")

        clean = write(mod, "clean.md", "Color and center.\n")
        code, out, err = py(SCRIPT, clean)
        check(code == 0 and out.strip() == "American English: nothing British found", "ENG-020 nothing found: exit 0")
    code, out, err = py(SCRIPT)
    check(code == 2 and "American English check" in out, "ENG-021 no arguments: the help, exit 2")
    for flag in ("-h", "--help"):
        code, out, err = py(SCRIPT, flag)
        check(code == 0 and "American English check" in out, f"ENG-021 {flag}: the help, exit 0")
    code, out, err = py(SCRIPT, "--mod", os.path.join(CI, "no-such-folder"))
    check(code == 2 and "usage: american_english.py --mod DIR" in err, "ENG-021 --mod without a folder: exit 2")
    code, out, err = py(SCRIPT, "--mod")
    check(code == 2, "ENG-021 --mod alone: exit 2")
    return done("american_english.py")


if __name__ == "__main__":
    sys.exit(main())
