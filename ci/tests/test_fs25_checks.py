#!/usr/bin/env python3
"""ci/fs25_mod.py: the basic mod checks, the Lua check, the version and the release notes
(docs/specs/checks.md, lua.md, notes.md).

    python ci/tests/test_fs25_checks.py

Builds small mods in temporary folders and runs fs25_mod.py on them as CI does. The Lua check runs with lupa (as
in CI) and with a stand-in for luac5.1 that records what it was given.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testlib import TempDir, base_mod, check, done, fs25, has, moddesc, write  # noqa: E402

NAME = ("--name", "FS25_Test")


def checked(root, *args, extra_env=None):
    return fs25(root, "check", *NAME, *args, extra_env=extra_env)


def test_moddesc():
    with TempDir() as root:
        base_mod(root)
        code, out, errors, warnings = checked(root)
        check(code == 0 and not errors, f"CHK-021 the base mod has no errors: exit 0 ({errors})")
        check("0 error(s), 1 warning(s)" in out, "CHK-021 the run ends with the error and warning counts")
        os.remove(os.path.join(root, "modDesc.xml"))
        code, out, errors, _ = checked(root)
        check(code == 1 and has(errors, "modDesc.xml is missing in the repository root"),
              "CHK-001 a missing modDesc.xml is an error, exit 1")
        write(root, "modDesc.xml", "<modDesc><version>1.0.0.0</version>")
        code, out, errors, _ = checked(root)
        check(code == 1 and has(errors, "modDesc.xml doesn't parse"), "CHK-001 a modDesc that doesn't parse is an error")

        write(root, "modDesc.xml", moddesc(version=None))
        code, out, errors, _ = checked(root)
        check(code == 1 and has(errors, "modDesc.xml has no <version>"), "CHK-002 no <version> is an error")
        write(root, "modDesc.xml", moddesc(version="  "))
        code, out, errors, _ = checked(root)
        check(has(errors, "modDesc.xml has no <version>"), "CHK-002 an empty <version> is an error")
        write(root, "modDesc.xml", moddesc(version="1.2.3"))
        code, out, errors, warnings = checked(root, "--no-modhub")
        check(code == 0 and has(warnings, "version '1.2.3' isn't the usual X.Y.Z.W form"),
              "CHK-002 a version that isn't X.Y.Z.W is a warning only")
        write(root, "modDesc.xml", moddesc(version="1.2.3.4"))
        code, out, errors, warnings = checked(root, "--no-modhub")
        check(not has(warnings, "usual X.Y.Z.W"), "CHK-002 X.Y.Z.W gets no warning")

        write(root, "modDesc.xml", moddesc(desc_version=None))
        code, out, errors, _ = checked(root)
        check(code == 1 and has(errors, "modDesc.xml has no descVersion attribute"), "CHK-003 no descVersion: error")
        write(root, "modDesc.xml", moddesc(title_en=None))
        code, out, errors, warnings = checked(root, "--no-modhub")
        check(code == 0 and has(warnings, "modDesc.xml has no English <title>"), "CHK-004 no English title: warning")

        write(root, "modDesc.xml", moddesc(extra='    <l10n filenamePrefix="l10n/l10n"/>'))
        write(root, "l10n/l10n_de.xml", "<l10n/>")
        code, out, errors, _ = checked(root, "--no-modhub")
        check(code == 1 and has(errors, 'modDesc.xml <l10n filenamePrefix="l10n/l10n"> but l10n/l10n_en.xml isn\'t in'),
              "CHK-005 an l10n prefix without its _en.xml is an error")
        write(root, "l10n/l10n_en.xml", "<l10n/>")
        code, out, errors, _ = checked(root, "--no-modhub")
        check(code == 0 and not has(errors, "l10n"), "CHK-005 with its _en.xml: no error")
        write(root, "modDesc.xml", moddesc(extra='    <l10n filenamePrefix="l10n\\l10n"/>'))
        code, out, errors, _ = checked(root, "--no-modhub")
        check(code == 0 and not has(errors, "l10n"), f"CHK-006 a prefix with backslashes finds l10n/l10n_en.xml ({errors})")
        os.remove(os.path.join(root, "l10n", "l10n_en.xml"))
        code, out, errors, _ = checked(root, "--no-modhub")
        check(code == 1 and has(errors, "but l10n/l10n_en.xml isn't in the zip"),
              f"CHK-006 ... and still misses it when it isn't there ({errors})")


def test_xml_and_refs():
    with TempDir() as root:
        base_mod(root, extra="\n".join([
            '    <specializations><specialization name="s" className="S" filename="scripts/Missing.lua"/></specializations>',
            '    <maps><map><filename>maps/missingMap.xml</filename></map></maps>',
            '    <other>maps/elsewhere.xml</other>',
            '    <case><specialization name="c" filename="Scripts/main.lua"/></case>',
        ]))
        write(root, "model.i3d", '<i3D name="model.i3d"><Files>'
                                 '<File fileId="1" filename="textures/missing.dds"/>'
                                 '<File fileId="2" filename="bare.dds"/>'
                                 '<File fileId="3" filename="textures/present.png"/>'
                                 '</Files><Scene><Shape name="named.dds"/></Scene></i3D>')
        write(root, "textures/present.dds", b"DDS " + b"\0" * 124)
        write(root, "xml/a.xml", "\n".join([
            "<a>",
            '  <ref file="maps/missingFolder.xml"/>',
            '  <ref file="bareVehicle.xml"/>',
            '  <ref file="../scripts/Main.lua"/>',
            '  <ref file="scripts/Main.lua"/>',
            '  <ref file="$moddir$scripts/Main.lua"/>',
            '  <ref file="$MODDIR$/scripts/Main.lua"/>',
            '  <ref file="sub/thing.xml"/>',
            '  <ref file="../../outside/x.xml"/>',
            '  <ref file="$data/vehicles/x.i3d"/>',
            '  <ref file="data/vehicles/x.xml"/>',
            '  <ref file="datas/x.xml"/>',
            '  <ref file="https://example.com/x.xml"/>',
            '  <text>maps/textRef.xml</text>',
            '  <long>' + "x" * 260 + '/a.xml</long>',
            '  <parent>maps/parent.xml<child/></parent>',
            '  <ref file="Textures/Present.png"/>',
            "</a>"]))
        write(root, "xml/sub/thing.xml", "<t/>")
        write(root, "xml/broken.xml", "<a>")
        write(root, "broken.i3d", "<i3D>")
        code, out, errors, warnings = checked(root, "--no-modhub")
        check(has(errors, "xml/broken.xml doesn't parse") and has(errors, "broken.i3d doesn't parse"),
              "CHK-010 a shipped .xml or .i3d that doesn't parse is an error naming it")
        check(has(errors, "model.i3d refers to 'textures/missing.dds', which isn't in the zip"),
              "CHK-011 a missing file in an .i3d is an error")
        check(has(errors, "model.i3d refers to 'bare.dds'"), "CHK-011 also a bare file name in an .i3d")
        check(not has(errors + warnings, "named.dds"), "CHK-011 the name attribute is never a reference")
        check(not has(errors + warnings, "present.png"), "CHK-015 a .png reference is satisfied by its .dds")
        check(has(errors, "modDesc.xml refers to 'scripts/Missing.lua', which isn't in the zip"),
              "CHK-012 a missing file named by a modDesc <specialization> is an error")
        check(has(errors, "modDesc.xml refers to 'maps/missingMap.xml'"),
              "CHK-012 a missing file in a modDesc <filename> is an error")
        check(has(warnings, "modDesc.xml refers to 'maps/elsewhere.xml'") and not has(errors, "maps/elsewhere.xml"),
              "CHK-012 a missing file in another modDesc element is a warning")
        check(has(warnings, "xml/a.xml refers to 'maps/missingFolder.xml'") and not has(errors, "missingFolder"),
              "CHK-013 a missing path with a folder in another XML is a warning")
        check(has(warnings, "xml/a.xml refers to 'maps/textRef.xml'"), "CHK-013 element text is checked too")
        check(not has(errors + warnings, "bareVehicle.xml"), "CHK-013 a bare file name in another XML isn't checked")
        check(not has(errors + warnings, "/a.xml'") and not has(errors + warnings, "parent.xml"),
              "CHK-011 element text of 260+ characters or with child elements isn't a reference")
        check(has(errors, "modDesc.xml refers to 'Scripts/main.lua' but the file is 'scripts/Main.lua'"),
              "CHK-014 a reference that differs only in case is an error naming the real file")
        check(has(errors, "xml/a.xml refers to 'Textures/Present.png' but the file is 'textures/present.dds'"),
              "CHK-014 also in other XML files, and via the .dds of a .png")
        quiet = ["refers to '../scripts/Main.lua'", "refers to 'scripts/Main.lua'", "$moddir$", "$MODDIR$",
                 "sub/thing.xml", "outside", "$data", "data/vehicles", "datas/", "example.com"]
        loud = [q for q in quiet if has(errors + warnings, q)]
        check(not loud, f"CHK-015 references from the file's folder, the root, $moddir$, outside the mod, into the "
                        f"game or the web aren't reported (reported: {loud})")


def test_limits():
    with TempDir() as root:
        base_mod(root)
        write(root, "scripts/Big.lua", "-- " + "x" * (512 * 1024) + "\n")
        write(root, "scripts/Edge.lua", "-" * (512 * 1024))
        write(root, "modDesc.xml", moddesc(extra='    <x>scripts/Big.lua scripts/Edge.lua</x>'))
        code, out, errors, warnings = checked(root, "--no-modhub")
        check(has(errors, "scripts/Big.lua is 512 KB; GIANTS allows at most 512 KB per Lua file"),
              "CHK-016 a .lua over 512 KB is an error")
        check(not has(errors, "Edge.lua"), "CHK-016 exactly 512 KB is allowed")

    with TempDir() as root:
        base_mod(root)
        write(root, "scripts/Helper.lua", "Helper = {}")
        write(root, "scripts/Loader.lua", 'source(dir .. "Helper" .. ".lua")\nsource("/Other.lua")')
        write(root, "scripts/Other.lua", "x = 1")
        write(root, "modDesc.xml", moddesc(extra='    <extra><sourceFile filename="scripts/Loader.lua"/></extra>'))
        for i in range(7):
            write(root, f"scripts/unused/U{i}.lua", "x = 1")
        code, out, errors, warnings = checked(root, "--no-modhub")
        single = has(warnings, "isn't mentioned by modDesc.xml or any other file")
        check([w.split(" ")[0] for w in single] == [f"scripts/unused/U{i}.lua" for i in range(5)],
              f"CHK-017 the first five unused Lua files get a warning each ({single})")
        check(has(warnings, "2 more Lua files look unused: scripts/unused/U5.lua, scripts/unused/U6.lua"),
              "CHK-017 the rest share one warning that counts and lists them")
        check(not has(warnings, "Helper.lua") and not has(warnings, "Other.lua") and not has(warnings, "Main.lua"),
              "CHK-017 a Lua file named in modDesc, or by its quoted stem in another Lua file, is used")
        check(code == 0, "CHK-017 unused Lua files are only warnings")

    with TempDir() as root:
        base_mod(root)
        for i in range(125):
            write(root, f"xml/f{i:03}.xml", "<a/>")
        code, out, errors, _ = checked(root, "--no-modhub")
        check(code == 0 and not has(errors, "files would go into the zip"), "CHK-018 128 files are allowed")
        write(root, "xml/one_more.xml", "<a/>")
        code, out, errors, _ = checked(root, "--no-modhub")
        check(code == 1 and has(errors, "129 files would go into the zip; GIANTS ModHub allows at most 128"),
              "CHK-018 129 files is an error by default")
        code, out, errors, _ = checked(root, "--no-modhub", "--max-files", "0")
        check(code == 0, "CHK-018 --max-files 0 turns the limit off")
        code, out, errors, _ = checked(root, "--no-modhub", "--max-files", "50")
        check(has(errors, "allows at most 50"), "CHK-018 --max-files sets the limit")


def test_tag_output_summary():
    with TempDir() as root:
        base_mod(root, version="1.2.0.0")
        write(root, "modDesc.xml", moddesc(version="1.2.0.0", en="Description: x\nChangelog 1.2.0.0:\n- y",
                                           de="Beschreibung: x\nChangelog 1.2.0.0:\n- y"))
        code, out, errors, _ = checked(root, "--tag", "v1.2.0.0")
        check(code == 0 and not errors, f"CHK-020 the tag v<version> passes ({errors})")
        code, out, errors, _ = checked(root, "--tag", "v1.2.0.1")
        check(code == 1 and has(errors, "tag v1.2.0.1 doesn't match modDesc.xml <version> 1.2.0.0"),
              "CHK-020 another tag is an error")
        code, out, errors, _ = fs25(root, "build", *NAME, "--out", os.path.join(root, "dist"), "--tag", "1.2.0.0")
        check(code == 1 and not os.path.exists(os.path.join(root, "dist")), "CHK-020 a tag without v fails the build")
        code, out, errors, _ = checked(root)
        check(code == 0 and not os.path.exists(os.path.join(root, "dist")), "CHK-021 check never writes a zip")

        write(root, "xml/broken.xml", "<a>")
        code, out, errors, warnings = checked(root, extra_env={"GITHUB_ACTIONS": "true"})
        check("::error::xml/broken.xml doesn't parse" in out and not errors,
              "CHK-022 under GitHub Actions errors are ::error:: annotations")
        check("::warning::no ModHub screenshots" in out and not warnings,
              "CHK-022 and warnings ::warning:: annotations")
        check("ERROR: xml/broken.xml" in checked(root)[1] and "warning: no ModHub" in checked(root)[1],
              "CHK-022 otherwise ERROR: and warning: lines")

        summary = os.path.join(root, "out", "summary.md")
        write(root, "out/summary.md", "before\n")
        checked(root, extra_env={"GITHUB_STEP_SUMMARY": summary})
        text = open(summary, encoding="utf-8").read()
        check(text.startswith("before\n## FS25_Test 1.2.0.0\n"), "CHK-023 the summary is appended, headed name and version")
        check("- Files in the zip: **4** of 128 allowed" in text and "- Left out: 1 (development files" in text,
              f"CHK-023 the summary counts the files in the zip and left out ({text!r})")
        check("### Warnings\n\n- no ModHub screenshots" in text and "### Errors\n\n- xml/broken.xml doesn't parse" in text,
              "CHK-023 the summary lists the warnings and errors")
        os.remove(os.path.join(root, "xml", "broken.xml"))
        os.remove(summary)
        fs25(root, "build", *NAME, "--out", os.path.join(root, "out", "dist"), "--max-files", "0",
             extra_env={"GITHUB_STEP_SUMMARY": summary})
        text = open(summary, encoding="utf-8").read()
        check("- Files in the zip: **3**\n" in text and "- Zip: `FS25_Test.zip`, 0.0 MB" in text
              and "- SHA-256: `" in text and "### Errors" not in text,
              f"CHK-023 a build's summary: no limit shown with --max-files 0, the zip and its SHA-256 ({text!r})")


def fake_luac(folder):
    """A stand-in for luac5.1 that records each file it gets and fails on SYNTAXERR (on line 3)."""
    log = os.path.join(folder, "luac.log")
    stub = write(folder, "fake_luac.py", "\n".join([
        "import sys",
        "src = open(sys.argv[2], encoding='utf-8').read()",
        f"open({log!r}, 'a', encoding='utf-8').write(sys.argv[1] + '|' + src + '\\n=====\\n')",
        "if 'SYNTAXERR' in src:",
        "    sys.stderr.write('luac5.1: ' + sys.argv[2] + ':3: = expected near SYNTAXERR' + chr(10))",
        "    sys.exit(1)",
    ]) + "\n")
    if os.name == "nt":
        exe = write(folder, "fake_luac.bat", f'@"{sys.executable}" "{stub}" %*\n')
    else:
        exe = write(folder, "fake_luac", f'#!/bin/sh\nexec "{sys.executable}" "{stub}" "$@"\n')
        os.chmod(exe, 0o755)
    return exe, log


def test_lua():
    with TempDir() as root, TempDir() as scratch:
        base_mod(root)
        write(root, "scripts/Loop.lua", "\n".join([
            "for i = 1, 3 do",
            "    if i == 2 then continue end",
            "    local t = {}",
            "    t.continue = 1",
            "    local continued = 2",
            "end"]) + "\n")
        write(root, "tests/broken.lua", "local x = 5 // 2\n")
        write(root, "scripts/Ignored.lua", "local x = 5 // 2\n")
        write(root, ".modignore", "scripts/Ignored.lua\n")
        code, out, errors, _ = fs25(root, "lua", "--luac", "no-such-luac5.1")
        check(code == 0 and "All 2 Lua files parse as GIANTS Lua 5.1." in out,
              f"LUA-005 LUA-003 every shipped script parses (continue accepted): exit 0 ({errors})")
        check("no-such-luac5.1 isn't installed, checking with the lupa package's Lua 5.1 instead." in out,
              "LUA-002 without luac5.1 the lupa package checks, and says so")
        check(not has(errors, "broken.lua") and not has(errors, "Ignored.lua"),
              "LUA-001 scripts that don't ship (tests/, .modignore) aren't parsed")

        write(root, "scripts/Bad.lua", "local a = 1\nif a then continue end\nlocal b = 1\nlocal c = 5 // 2\n")
        code, out, errors, _ = fs25(root, "lua", "--luac", "no-such-luac5.1")
        check(code == 1 and has(errors, "scripts/Bad.lua: 4:"),
              f"LUA-004 LUA-003 newer syntax is an error with the file and its line, kept after continue ({errors})")
        check("All " not in out, "LUA-004 no 'All ... parse' line when one fails")
        code, out, _, _ = fs25(root, "lua", "--luac", "no-such-luac5.1", extra_env={"GITHUB_ACTIONS": "true"})
        check("::error file=scripts/Bad.lua,line=4::scripts/Bad.lua:4: " in out,
              "LUA-004 under GitHub Actions: an annotation on the file and line")
        os.remove(os.path.join(root, "scripts", "Bad.lua"))

        exe, log = fake_luac(os.path.join(scratch, "bin"))
        write(root, "scripts/Quote.lua", "local s = 'continue'\nlocal q = \"continue\"\n")
        code, out, errors, _ = fs25(root, "lua", "--luac", exe)
        got = open(log, encoding="utf-8").read()
        check(code == 0 and got.count("=====") == 3 and "-p|" in got,
              f"LUA-002 luac5.1 -p checks every shipped script when it is there ({code}, {errors})")
        check("isn't installed" not in out, "LUA-002 with luac5.1 there, lupa isn't used")
        check("if i == 2 then do end end" in got and "t.continue = 1" in got and "local continued = 2" in got,
              "LUA-003 continue becomes do end, but not in a field or a longer name")
        check("'continue'" in got and '"continue"' in got, "LUA-003 continue right after a quote stays")
        write(root, "scripts/Bad.lua", "x = 1\ny = 2\nSYNTAXERR\n")
        code, out, errors, _ = fs25(root, "lua", "--luac", exe)
        check(code == 1 and has(errors, "scripts/Bad.lua: 3: = expected near SYNTAXERR"),
              f"LUA-004 luac5.1's error names the shipped file and line ({errors})")

        fake = os.path.join(scratch, "nolupa")
        write(fake, "lupa/__init__.py", "raise ImportError('no lupa here')\n")
        code, out, errors, _ = fs25(root, "lua", "--luac", "no-such-luac5.1",
                                    extra_env={"PYTHONPATH": fake})
        check(code == 1 and errors == ["no-such-luac5.1 isn't installed and the lupa Python package isn't either "
                                       "(pip install lupa)"],
              f"LUA-002 neither luac5.1 nor lupa: one error ({errors})")


def notes(root, *args):
    code, out, err = fs25(root, "notes", *args)[:3]
    return code, out


def test_version_and_notes():
    with TempDir() as root:
        base_mod(root, version="  1.2.0.0  ")
        code, out, _, _ = fs25(root, "version")
        check(code == 0 and out == "1.2.0.0\n", f"NOTES-001 version prints the trimmed <version> ({out!r})")
        os.remove(os.path.join(root, "modDesc.xml"))
        code, out, errors, _ = fs25(root, "version")
        check(code == 1 and out.splitlines()[-1] == "" and has(errors, "modDesc.xml is missing"),
              f"NOTES-001 without modDesc: the error, an empty line, exit 1 ({out!r})")

    with TempDir() as root:
        base_mod(root, version="1.2.0.0")
        code, out = notes(root, "1.2.0.0")
        check(code == 0 and out == "\n", f"NOTES-015 no notes anywhere: empty output, exit 0 ({out!r})")
        code, out, errors, _ = fs25(root, "notes")
        check(code == 2 and "notes needs a version" in out, "NOTES-015 notes without a version: usage error, exit 2")

        write(root, "modDesc.xml", moddesc(en="Description: x\n1.2.0.0 - first fix\n1.2.0.0 – second fix\n"
                                              "1.2.0.0 : third fix\n1.1.0.0 - older\n1.2.0.0: no space"))
        code, out = notes(root, "1.2.0.0")
        check(out == "- first fix\n- second fix\n- third fix\n",
              f"NOTES-014 'VERSION - text' lines (dash, en dash, colon with spaces) become a list ({out!r})")
        write(root, "modDesc.xml", moddesc(en="Description: x\n\nCHANGELOG v1.2.0.0:\n- fixed a\n- fixed b\n\n"
                                              "Changelog 1.1.0.0:\n- old\n1.2.0.0 - line"))
        code, out = notes(root, "1.2.0.0")
        check(out == "- fixed a\n- fixed b\n", f"NOTES-013 the Changelog block, up to a blank line, any case ({out!r})")

        write(root, "README.md", "# Mod\n\n## 1.2.0.0\n\nfrom the README\n")
        write(root, "CHANGELOG.md", "# Changes\n\n## 1.2.0.0\n\n\n")
        code, out = notes(root, "1.2.0.0")
        check(out == "from the README\n", f"NOTES-012 an empty section doesn't count; NOTES-010 README.md last ({out!r})")
        write(root, "CHANGELOG.md", "## 1.2.0.01\n\nnot this\n\n## v1.2.0.0 (May)\n\nfrom CHANGELOG\n")
        code, out = notes(root, "1.2.0.0")
        check(out == "from CHANGELOG\n", f"NOTES-010 a heading with the version and more text; not 1.2.0.01 ({out!r})")
        write(root, "RELEASE_NOTES.md", "## 1.2.0.0\n\nfrom RELEASE_NOTES\n")
        code, out = notes(root, "1.2.0.0")
        check(out == "from RELEASE_NOTES\n", "NOTES-010 RELEASE_NOTES.md before CHANGELOG.md")
        write(root, "PATCH_NOTES.md", "\n".join([
            "# Patch notes", "", "## 1.3.0.0", "", "newer", "", "## 1.2.0.0", "", "", "- a fix",
            "### Details", "- more", "", "## 1.1.0.0", "- older"]) + "\n")
        code, out = notes(root, "1.2.0.0")
        check(out == "- a fix\n### Details\n- more\n",
              f"NOTES-010 PATCH_NOTES.md first; NOTES-011 the section ends at the next heading of its level, keeps "
              f"deeper ones, blank lines trimmed ({out!r})")
        for end in ("---", "<p align=\"center\">", "<!-- footer -->", "<details>"):
            write(root, "PATCH_NOTES.md", f"## 1.2.0.0\n- a fix\n{end}\nfooter\n")
            code, out = notes(root, "1.2.0.0")
            check(out == "- a fix\n", f"NOTES-011 the section ends at {end!r} ({out!r})")
        write(root, "PATCH_NOTES.md", "# 1.2.0.0\n- a fix\n## sub\n- more\n# 1.1.0.0\n- old\n")
        code, out = notes(root, "1.2.0.0")
        check(out == "- a fix\n## sub\n- more\n", f"NOTES-011 a level-1 section keeps its level-2 headings ({out!r})")
        write(root, "PATCH_NOTES.md", "## 11.2.0.0\n- not this\n## 21.2.0.0\n- nor this\n## 1.2.0.0.\n- this\n")
        code, out = notes(root, "1.2.0.0")
        check(out == "- this\n", f"NOTES-016 11.2.0.0 and 21.2.0.0 aren't 1.2.0.0; a period after it counts ({out!r})")
        write(root, "PATCH_NOTES.md", "## 1.2.0.1\n- not this\n## 1.2.0.10\n- nor this\n## v1.2.0 (May)\n- this\n")
        code, out = notes(root, "1.2.0")
        check(out == "- this\n", f"NOTES-016 1.2.0.1 isn't 1.2.0 ({out!r})")


def main():
    test_moddesc()
    test_xml_and_refs()
    test_limits()
    test_tag_output_summary()
    test_lua()
    test_version_and_notes()
    return done("fs25_mod.py check, lua and notes")


if __name__ == "__main__":
    sys.exit(main())
