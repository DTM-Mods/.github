#!/usr/bin/env python3
"""ci/discord_emojis.py, the Discord emoji table (docs/specs/emojis.md).

    python ci/tests/test_discord_emojis.py
"""
import importlib.util
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testlib import CI, TempDir, check, done, py  # noqa: E402

SCRIPT = os.path.join(CI, "discord_emojis.py")


def load():
    spec = importlib.util.spec_from_file_location("discord_emojis", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    emo = load()
    bad = [k for k, v in emo.EMOJIS.items() if not re.fullmatch(r"<a?:" + re.escape(k) + r":[0-9]{15,20}>", v)]
    check(emo.EMOJIS and not bad, f"EMO-001 every entry is <a:name:id> or <:name:id> of its own name ({bad})")
    check(emo.EMOJIS["dtm_logo"].startswith("<:dtm_logo:") and emo.EMOJIS["mod_update"].startswith("<a:mod_update:"),
          "EMO-001 animated emojis have <a:, still ones <:")
    roles = ["online", "restarting", "waiting", "down", "warn", "xml", "lua", "bug", "clean", "new_mod", "update", "test",
             "fixed", "github", "dtm", "party"]
    check(list(emo.ROLES) == roles, f"EMO-002 the kinds of post ({list(emo.ROLES)})")
    shapes = [r for r, v in emo.ROLES.items()
              if not (isinstance(v[0], tuple) and v[0] and all(isinstance(n, str) for n in v[0])
                      and isinstance(v[1], str) and v[1] and not v[1].isascii())]
    check(not shapes, f"EMO-002 each kind has names to try and a Unicode emoji ({shapes})")

    # the lookup, with a table that lacks some names
    saved = dict(emo.EMOJIS)
    try:
        check(emo.get("update") == saved["mod_update"], "EMO-010 the first name that is in the table")
        del emo.EMOJIS["mod_update"]
        check(emo.get("update") == saved["dtm_release_drop"], "EMO-010 else the next name in order")
        del emo.EMOJIS["dtm_release_drop"]
        check(emo.get("update") == "\U0001F504", "EMO-010 none of them: the Unicode emoji")
        check(emo.line("update", "**Mod 1.0** is out") == "\U0001F504 **Mod 1.0** is out",
              "EMO-011 line(): the emoji, a space, the text")
    finally:
        emo.EMOJIS.clear()
        emo.EMOJIS.update(saved)
    check(emo.line("test", "x") == saved["dtm_test_bubble"] + " x", "EMO-011 line() with a custom emoji")

    full = saved["party_horn"]
    check(emo.shortcodes("Big news :party_horn: and :dtm_logo:!") == f"Big news {full} and {saved['dtm_logo']}!",
          "EMO-012 :name: becomes the full form")
    check(emo.shortcodes("keep :not_an_emoji: and 10:30:45") == "keep :not_an_emoji: and 10:30:45",
          "EMO-012 names not in the table stay")
    check(emo.shortcodes(f"done {full} and <:dtm_logo:1>") == f"done {full} and <:dtm_logo:1>",
          "EMO-012 emojis already in full form stay")
    check(emo.shortcodes("") == "" and emo.shortcodes(None) is None and emo.shortcodes("no codes") == "no codes",
          "EMO-012 text without :name: (empty, None) comes back unchanged")

    code, out, err = py(SCRIPT)
    lines = out.splitlines()
    check(code == 0 and lines[0] == f"{len(saved)} custom emojis in the table", "EMO-013 it prints the number of emojis")
    check(len(lines) == 1 + len(roles) and lines[1].startswith("online ")
          and saved["dtm_server_live"] in lines[1] and "(dtm_server_live, log_clean)" in lines[1],
          "EMO-013 one line per kind of post, with its emoji and names")
    src = open(SCRIPT, encoding="utf-8").read()
    with TempDir() as tmp:
        copy = os.path.join(tmp, "discord_emojis.py")
        with open(copy, "w", encoding="utf-8") as fh:
            fh.write(src.replace('"gg_glow":          "<a:gg_glow:1573064221577453768>",', ""))
        code, out, err = py(copy)
    check("gg_glow -)" in out, "EMO-013 a name missing from the table is marked with ' -'")
    return done("discord_emojis.py")


if __name__ == "__main__":
    sys.exit(main())
