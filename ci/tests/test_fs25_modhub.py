#!/usr/bin/env python3
"""ci/fs25_mod.py: the GIANTS ModHub rules (TestRunner) and GIANTS' FS25 ModHub guidelines (docs/specs/modhub.md).

    python ci/tests/test_fs25_modhub.py

Builds small mods in temporary folders and runs `fs25_mod.py check` on them as CI does. Needs Pillow for the
screenshot sizes (CI installs it).
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testlib import TempDir, base_mod, check, dds, done, fs25, has, moddesc, write  # noqa: E402


def checked(root, *args, name="FS25_Test", extra_env=None):
    return fs25(root, "check", "--name", name, *args, extra_env=extra_env)


def test_testrunner_rules():
    with TempDir() as root:
        base_mod(root)
        code, out, errors, warnings = checked(root)
        check(code == 0 and not errors and warnings == [w for w in warnings if "screenshots" in w],
              f"the base mod breaks no ModHub rule ({errors}, {warnings})")

        write(root, "modDesc.xml", moddesc(desc_version="115"))
        code, out, errors, _ = checked(root)
        check(code == 1 and has(errors, "modDesc.xml descVersion is 115; GIANTS ModHub (TestRunner) only accepts 116"),
              "HUB-001 descVersion 115 is an error")
        code, out, errors, _ = checked(root, "--no-modhub")
        check(code == 0 and not errors, "HUB-001 --no-modhub skips the ModHub rules")

        for version, bad in (("0.9.0.0", True), ("01.0.0.0", True), ("10.0.0.0", False), ("1.0.0", True),
                             ("1.0.0.0.5", True), ("1.0.0.0abc", True), ("1.0.0.0-beta", True), ("1.2.30.4", False)):
            write(root, "modDesc.xml", moddesc(version=version, en="Description: x\nchangelog", de="Beschreibung: changelog"))
            code, out, errors, _ = checked(root)
            check(bool(has(errors, f"version {version}: ModHub wants a.b.c.d with a at least 1")) == bad,
                  f"HUB-002 version {version}: {'an error' if bad else 'fine'}")

        write(root, "modDesc.xml", moddesc(de="Beschreibung: x\nChangelog 1.0.0.0:\n- erste"))
        code, out, errors, _ = checked(root)
        check(has(errors, "modDesc.xml description/de has a changelog, but the version is 1.0.0.0")
              and not has(errors, "description/en, "),
              "HUB-003 a changelog at 1.0.0.0 is an error naming the languages")

        write(root, "modDesc.xml", moddesc(de=None))
        code, out, errors, _ = checked(root)
        check(has(errors, "modDesc.xml has no <description><de>; ModHub requires an English and a German description")
              and not has(errors, "<description><en>"), "HUB-004 a missing German description is an error")
        write(root, "modDesc.xml", moddesc(en="  "))
        code, out, errors, _ = checked(root)
        check(has(errors, "modDesc.xml has no <description><en>"), "HUB-004 an empty English description is an error")

        write(root, "modDesc.xml", moddesc(version="1.0.0.1", en="Description: x\nChangelog 1.0.0.1:\n- y"))
        code, out, errors, warnings = checked(root)
        check(has(warnings, "modDesc.xml description/de has no changelog")
              and not has(warnings, "description/en has no changelog")
              and has(warnings, "add 'Changelog 1.0.0.1:' with the changes"),
              "HUB-005 an update warns for each description language without a changelog")
        for version in ("1", "1.0", "1.0.0", "1.0.0.0"):
            write(root, "modDesc.xml", moddesc(version=version))
            code, out, errors, warnings = checked(root)
            check(not has(warnings, "has no changelog"), f"HUB-005 version {version} isn't an update")

        write(root, "modDesc.xml", moddesc(title_de="Test Mod"))
        code, out, errors, warnings = checked(root)
        check(has(warnings, "modDesc.xml <title> repeats the English title for de"),
              "HUB-006 a title translated to the English title is a warning")

        write(root, "modDesc.xml", moddesc(icon="icon_test.png"))
        code, out, errors, _ = checked(root)
        check(has(errors, "modDesc.xml <iconFilename> is icon_test.png; ModHub wants the icon as a .dds")
              and not has(errors, "the mod icon icon_test.dds"),
              "HUB-007 an icon given as .png is an error; its .dds is checked")
        write(root, "modDesc.xml", moddesc())
        for data, msg in ((dds(b"DXT5"), "the mod icon icon_test.dds is DXT5; ModHub wants DXT1 (BC1)"),
                          (dds(compressed=False), "the mod icon icon_test.dds is uncompressed"),
                          (dds(mips=10), "the mod icon icon_test.dds has 10 mipmaps; ModHub wants none"),
                          (dds(mips=2), "the mod icon icon_test.dds has 2 mipmaps; ModHub wants none"),
                          (dds(width=256, height=512), "the mod icon icon_test.dds is 256x512; ModHub wants 512x512")):
            write(root, "icon_test.dds", data)
            code, out, errors, _ = checked(root)
            check(code == 1 and has(errors, msg), f"HUB-007 {msg}")
        write(root, "icon_test.dds", dds())

        write(root, "readme.txt", "x")
        write(root, "tex/a.png", "x")
        write(root, "video.ogv", "x")
        write(root, "tex/t.tga", "x")
        write(root, "cache/a.cache", "x")
        write(root, ".modignore", "!video.ogv\n!tex/t.tga\n!cache/a.cache\n")
        code, out, errors, _ = checked(root)
        check(has(errors, "readme.txt: ModHub doesn't accept .txt files in a mod (leave it out of the zip)"),
              "HUB-008 a .txt in the zip is an error")
        check(has(errors, "tex/a.png: ModHub doesn't accept .png files in a mod (export it as .dds)")
              and has(errors, "tex/t.tga: ModHub doesn't accept .tga files in a mod (export it as .dds)"),
              "HUB-008 .png and .tga: export it as .dds")
        check(not has(errors, "video.ogv") and not has(errors, "a.cache"), "HUB-008 .ogv and .cache are accepted")
        for name in ("readme.txt", "tex/a.png", "video.ogv", "tex/t.tga", "cache/a.cache", ".modignore"):
            os.remove(os.path.join(root, *name.split("/")))

        write(root, "tex/short.dds", b"DDS 1234")
        write(root, "tex/raw.dds", dds(compressed=False))
        write(root, "tex/dxt3.dds", dds(b"DXT3"))
        for i, ok in enumerate((b"DXT1", b"DXT5", b"ATI1", b"ATI2", b"BC4U", b"BC5U", b"BC5S", b"DX10")):
            write(root, f"tex/ok{i}.dds", dds(ok))
        code, out, errors, _ = checked(root)
        check(has(errors, "tex/short.dds isn't a valid .dds file"), "HUB-009 an invalid .dds is an error")
        check(has(errors, "tex/raw.dds is uncompressed; ModHub only takes compressed textures"),
              "HUB-009 an uncompressed .dds is an error")
        check(has(errors, "tex/dxt3.dds is DXT3"), "HUB-009 a DXT3 .dds is an error")
        check(not has(errors, "tex/ok"), "HUB-009 DXT1, DXT5, ATI1, ATI2, BC4U, BC5U, BC5S and DX10 are accepted")


def test_lua_rules():
    with TempDir() as root:
        base_mod(root)
        write(root, "scripts/Main.lua", "\n".join([
            "Main = {}",
            "-- pcall in a comment",
            "local ok = pcall(f)",
            "local s = 'pcall(x)' .. \"xpcall(y)\"",
            "--[[ pcall(z)",
            "   xpcall(z) ]]",
            "local t = [[pcall(w)]]",
            "x.pcall(1) x:xpcall(2) mypcall(3) pcall_count = 1",
            "local ok2 = xpcall(f, g)",
            "y" * 201,
            "z" * 250,
        ]) + "\n")
        code, out, errors, warnings = checked(root)
        pc = has(errors, "isn't allowed on ModHub (it hides errors from the log)")
        check([e.split(" ")[0] for e in pc] == ["scripts/Main.lua:3:", "scripts/Main.lua:9:"],
              f"HUB-010 pcall and xpcall calls are errors with file and line; comments, strings, fields and longer "
              f"names don't count ({pc})")
        check(has(errors, "scripts/Main.lua:9: xpcall isn't allowed"), "HUB-010 xpcall is named as such")
        check(has(warnings, "scripts/Main.lua: 2 line(s) longer than 200 characters (TestRunner warns), first at line 10"),
              "HUB-011 one warning per file counts the long lines and names the first")
        code, out, _, _ = checked(root, extra_env={"GITHUB_ACTIONS": "true"})
        check("::error file=scripts/Main.lua,line=3::scripts/Main.lua:3: pcall isn't allowed" in out,
              "HUB-010 under GitHub Actions: an annotation on the file and line")
        code, out, errors, warnings = checked(root, "--no-modhub")
        check(not has(errors, "pcall") and not has(warnings, "longer than 200"), "HUB-010 HUB-011 skipped with --no-modhub")


def test_zip_name():
    with TempDir() as root:
        base_mod(root)
        for name, msg in (("FS25_Good_Name2", None), ("FS25_Bad-Name", "ModHub wants FS25_ at the start"),
                          ("Mod_Test", "ModHub wants FS25_ at the start"), ("FS25_Mod_1_2", "has a version number"),
                          ("FS25_Mod_v2", "has a version number"), ("FS25_Mod_V1", "has a version number")):
            code, out, errors, _ = checked(root, name=name)
            got = has(errors, f"zip name {name}.zip")
            check((not got) if msg is None else bool(has(got, msg)), f"HUB-020 zip name {name}: {msg or 'fine'}")
        code, out, errors, _ = fs25(root, "check", extra_env={"MOD_NAME": "FS25_Env-Name"})
        check(has(errors, "zip name FS25_Env-Name.zip"), "HUB-020 MOD_NAME is the zip name without --name")
        code, out, errors, _ = fs25(root, "check")
        folder = os.path.basename(root)
        check(has(errors, f"zip name {folder}.zip"), "HUB-020 else the folder name is the zip name")


def store_mod(root, kind="vehicle", brand="LIZARD", image="store_item.png", en=None, de=None, extra=""):
    item = (f'<{kind}><storeData><name>Item</name><brand>{brand}</brand><image>{image}</image>'
            f'</storeData></{kind}>')
    write(root, "item.xml", item)
    write(root, "store_item.dds", dds(b"DXT5"))
    if en is None:
        en = {"vehicle": "Category: Tools\nPrice: 1", "placeable": "Category: x\nPrice: 1\nMonthly upkeep: 1"}[kind]
    if de is None:
        de = {"vehicle": "Shopkategorie: x\nPreis: 1",
              "placeable": "Kategorie: x\nPreis: 1\nMonatliche Unterhaltskosten: 1"}[kind]
    write(root, "modDesc.xml", moddesc(en=en, de=de, extra='    <storeItems><storeItem xmlFilename="item.xml"/>'
                                                            '</storeItems>\n' + extra))


def test_brands_and_images():
    with TempDir() as root:
        base_mod(root)
        store_mod(root)
        code, out, errors, _ = checked(root)
        check(code == 0 and not errors, f"HUB-021 HUB-023 HUB-025 a vehicle with a LIZARD brand and a good shop image "
                                        f"passes ({errors})")
        brands = '    <brands><brand name="MyBrand" title="My" image="brand_my.png"/></brands>'
        store_mod(root, brand="mybrand", extra=brands)
        write(root, "brand_my.dds", dds(b"DXT5", 512, 256))
        code, out, errors, _ = checked(root)
        check(has(errors, "item.xml: brand MYBRAND is a brand of the mod's own"),
              "HUB-021 a store item with the mod's own brand is an error (any case)")
        check(not has(errors, "brand icon"), "HUB-022 a 512x256 DXT5 brand icon without mipmaps passes")
        for data, msg in ((dds(b"DXT5", 512, 512), "the brand icon brand_my.dds is 512x512; ModHub wants 512x256"),
                          (dds(b"DXT1", 512, 256), "the brand icon brand_my.dds is DXT1; ModHub wants BC3 (DXT5) or BC7"),
                          (dds(b"DXT5", 512, 256, mips=9), "the brand icon brand_my.dds has 9 mipmaps"),
                          (dds(b"DXT5", 512, 256, mips=2), "the brand icon brand_my.dds has 2 mipmaps"),
                          (dds(b"DX10", 512, 256), None)):
            write(root, "brand_my.dds", data)
            code, out, errors, _ = checked(root)
            check(bool(has(errors, msg)) if msg else not has(errors, "brand icon"), f"HUB-022 {msg or 'DX10 passes'}")

        store_mod(root)
        for data, msg in ((dds(b"DXT5", 256, 256), "the shop image store_item.dds is 256x256; ModHub wants 512x512"),
                          (dds(b"DXT1"), "the shop image store_item.dds is DXT1; ModHub wants BC3 (DXT5) or BC7"),
                          (dds(b"DXT5", mips=10), "the shop image store_item.dds has 10 mipmaps"),
                          (dds(b"DXT5", mips=2), "the shop image store_item.dds has 2 mipmaps")):
            write(root, "store_item.dds", data)
            code, out, errors, _ = checked(root)
            check(has(errors, msg), f"HUB-023 {msg}")
        write(root, "item.xml", '<vehicle><storeData><brand>LIZARD</brand><image>$moddir$store_item.png</image>'
                                '</storeData></vehicle>')
        code, out, errors, _ = checked(root)
        check(has(errors, "the shop image store_item.dds has 2 mipmaps"), "HUB-023 $moddir$ is stripped")
        write(root, "item.xml", '<vehicle><storeData><brand>LIZARD</brand><image>icon_test.png</image>'
                                '</storeData></vehicle>')
        code, out, errors, _ = checked(root)
        check(has(errors, "item.xml: the shop image icon_test.png is the mod icon too"),
              "HUB-023 a shop image that is the mod icon is an error")


def test_languages_and_templates():
    with TempDir() as root:
        base_mod(root)
        write(root, "modDesc.xml", moddesc(extra='    <l10n filenamePrefix="l10n/l10n">\n'
                                                 '        <text name="a"><en>A</en><pl>A</pl></text>\n    </l10n>'))
        for lang in ("en", "de", "fr"):
            write(root, f"l10n/l10n_{lang}.xml", "<l10n/>")
        code, out, errors, _ = checked(root)
        check(has(errors, "the mod has texts in fr, pl but no description in them"),
              "HUB-024 every language of the l10n files and modDesc texts needs a description, listed in one error")

        store_mod(root, en="Price: 1\n- Category: Tools", de="Preis: 1\nKategorie: x")
        code, out, errors, _ = checked(root)
        check(not errors, f"HUB-025 a vehicle: Category: and Price:, German Kategorie: (or Shopkategorie:) and Preis:, "
                          f"after non-word characters ({errors})")
        store_mod(root, en="Price: 1, Category: Tools", de="Preis: 1")
        code, out, errors, _ = checked(root)
        check(has(errors, "modDesc.xml description/en has no 'Category:' line; GIANTS' description template for "
                          "vehicle mods asks for it") and has(errors, "description/de has no 'Shopkategorie:' line"),
              "HUB-025 a vehicle's label missing from the start of a line is an error")
        store_mod(root, kind="placeable", en="Category: x\nPrice: 1", de="Category: x\nPreis: 1")
        code, out, errors, _ = checked(root)
        check(has(errors, "description/en has no 'Monthly upkeep:' line")
              and has(errors, "description/de has no 'Monatliche Unterhaltskosten:' line")
              and not has(errors, "'Kategorie:'"),
              "HUB-025 a placeable needs Monthly upkeep: and accepts Category: in German")
        base_mod(root, extra="    <actions><action name=\"GO\"/></actions>")
        os.remove(os.path.join(root, "item.xml"))
        code, out, errors, _ = checked(root)
        check(has(errors, "description/en has no 'Hotkeys:' line") and has(errors, "description/de has no "
                                                                                    "'Tastenkombinationen:' line"),
              "HUB-025 a script mod with actions needs Hotkeys: and Tastenkombinationen:")
        base_mod(root)
        code, out, errors, _ = checked(root)
        check(not errors, "HUB-025 a script mod without actions needs no labels")


def screenshot(root, name, size):
    from PIL import Image
    path = os.path.join(root, "modhub", "screenshots", name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.new("RGB", size).save(path)


def test_screenshots():
    with TempDir() as root:
        base_mod(root)
        code, out, errors, warnings = checked(root)
        check(has(warnings, "no ModHub screenshots in modhub/screenshots/"), "HUB-026 no screenshots is a warning")
        screenshot(root, "a.jpg", (1600, 900))
        screenshot(root, "b.PNG", (1600, 900))
        write(root, "modhub/screenshots/notes.txt", "not a screenshot")
        code, out, errors, warnings = checked(root)
        check(has(errors, "modhub/screenshots/ has 2 screenshot(s); ModHub wants at least 3"),
              "HUB-026 fewer than 3 is an error (only .jpg, .jpeg and .png count)")
        screenshot(root, "c.jpeg", (800, 600))
        code, out, errors, warnings = checked(root)
        check(errors == ["modhub/screenshots/c.jpeg is 800x600; ModHub screenshots are 1600x900"],
              f"HUB-026 each screenshot must be 1600x900 ({errors})")
        write(root, "modDesc.xml", moddesc().replace("<description>", "<x>").replace("</description>", "</x>"))
        code, out, errors, warnings = checked(root, "--max-files", "128")
        check(has(errors, "modhub/screenshots/c.jpeg is 800x600") and has(errors, "modDesc.xml has no <description><en>"),
              f"HUB-027 without a <description> the screenshots are still checked, next to HUB-004's errors ({errors})")
        os.remove(os.path.join(root, "modhub", "screenshots", "c.jpeg"))
        os.remove(os.path.join(root, "modhub", "screenshots", "b.PNG"))
        os.remove(os.path.join(root, "modhub", "screenshots", "notes.txt"))
        os.remove(os.path.join(root, "modDesc.xml"))
        code, out, errors, warnings = checked(root, "--max-files", "128")
        check(has(errors, "modhub/screenshots/ has 1 screenshot(s)"),
              f"HUB-027 without a modDesc the screenshots are still checked ({errors})")

        base_mod(root)
        write(root, "modhub/screenshots/b.png", "a text file with a .png name")
        write(root, "modhub/screenshots/c.jpg", bytes([0xFF, 0xD8, 0xFF, 0xE0]) + b" broken jpeg")
        screenshot(root, "d.jpg", (1024, 768))
        code, out, errors, warnings = checked(root)
        check(code == 1 and "Traceback" not in out
              and has(errors, "modhub/screenshots/b.png isn't an image Pillow can read")
              and has(errors, "modhub/screenshots/c.jpg isn't an image Pillow can read"),
              f"HUB-028 a file Pillow can't read is an error naming it, not a crash ({errors})")
        check(has(errors, "modhub/screenshots/d.jpg is 1024x768"),
              f"HUB-028 the screenshots after a broken one are still checked ({errors})")


def test_no_modhub():
    """One mod that breaks every kind of ModHub rule, and one basic check."""
    with TempDir() as root:
        base_mod(root)
        brands = '    <brands><brand name="MyBrand" title="My" image="brand_my.png"/></brands>'
        store_mod(root, brand="MyBrand")
        write(root, "modDesc.xml", moddesc(version="0.9.0.0", desc_version="115", title_de="Test Mod", de=None,
                                           icon="icon_test.png", en="Price: 1\nChangelog 0.9.0.0: x",
                                           extra='    <storeItems><storeItem xmlFilename="item.xml"/></storeItems>\n'
                                                 + brands + '\n    <l10n filenamePrefix="l10n/l10n"/>')
              .replace("    </description>", "        <it>Descrizione</it>\n    </description>"))
        for lang in ("en", "fr"):
            write(root, f"l10n/l10n_{lang}.xml", "<l10n/>")
        write(root, "icon_test.dds", dds(b"DXT5", 256, 256, mips=9))
        write(root, "store_item.dds", dds(b"DXT1", 128, 128, mips=3))
        write(root, "brand_my.dds", dds(b"DXT1", 64, 64, mips=3))
        write(root, "tex/raw.dds", dds(compressed=False))
        write(root, "tex/bad.dds", b"not a dds")
        write(root, "readme.txt", "x")
        write(root, "scripts/Main.lua", "Main = {}\nlocal ok = pcall(f)\n" + "x" * 250 + "\n")
        screenshot(root, "a.jpg", (800, 600))
        screenshot(root, "b.jpg", (1600, 900))
        write(root, "xml/broken.xml", "<a>")
        code, out, errors, warnings = checked(root, name="FS25_Bad-Name_v2")
        kinds = ["descVersion is 115", "version 0.9.0.0: ModHub wants", "has no <description><de>",
                 "description/it has no changelog", "repeats the English title",
                 "<iconFilename> is icon_test.png", "the mod icon icon_test.dds is DXT5", "readme.txt: ModHub doesn't",
                 "tex/raw.dds is uncompressed", "tex/bad.dds isn't a valid", "pcall isn't allowed",
                 "longer than 200 characters", "zip name FS25_Bad-Name_v2.zip", "brand MYBRAND is a brand of the mod's",
                 "the brand icon brand_my.dds", "the shop image store_item.dds", "texts in fr but no description",
                 "has no 'Category:' line", "has 2 screenshot(s)", "a.jpg is 800x600"]
        missing = [k for k in kinds if not has(errors + warnings, k)]
        check(not missing, f"HUB-030 the mod breaks every kind of ModHub rule without --no-modhub (missing: {missing})")
        code, out, errors, warnings = checked(root, "--no-modhub", name="FS25_Bad-Name_v2")
        check(code == 1 and len(errors) == 1 and errors[0].startswith("xml/broken.xml doesn't parse") and not warnings,
              f"HUB-030 --no-modhub: none of the ModHub rules runs, the basic checks do ({errors}, {warnings})")


def main():
    test_no_modhub()
    test_testrunner_rules()
    test_lua_rules()
    test_zip_name()
    test_brands_and_images()
    test_languages_and_templates()
    test_screenshots()
    return done("fs25_mod.py ModHub")


if __name__ == "__main__":
    sys.exit(main())
