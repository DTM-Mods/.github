#!/usr/bin/env python3
"""ci/fs25_mod.py: which files go into a mod's zip, and the zip itself (docs/specs/zip.md).

    python ci/tests/test_fs25_zip.py

Builds small mods in temporary folders (some of them git repositories) and runs fs25_mod.py on them as CI does.
"""
import hashlib
import os
import sys
import time
import zipfile
import zlib

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testlib import TempDir, base_mod, check, dds, done, fs25, git, has, write  # noqa: E402

DEV_DIRS = [".github", ".vscode", ".idea", "source", "sources", "reference", "references", "tools", "tests", "test",
            "docs", "doc", "previews", "preview", "screenshots", "chat_history", "releases", "release", "build",
            "dist", "dev", "node_modules", "bracket_information", ".dtm-ci", "modhub"]
GAME = [".xml", ".lua", ".i3d", ".shapes", ".anim", ".dds", ".png", ".ogg", ".wav", ".gls", ".gdm", ".grle", ".txt"]


def files(root, *args):
    code, out, _, _ = fs25(root, "files", *args)
    return code, out.splitlines()


def test_git_selection():
    with TempDir() as root:
        base_mod(root)
        write(root, "xml/kept.xml", "<a/>")
        write(root, "xml/gone.xml", "<a/>")
        write(root, ".gitignore", "ignored.xml\n")
        git(root, "init", "-q")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "x")
        write(root, "untracked.xml", "<a/>")
        write(root, "ignored.xml", "<a/>")
        os.remove(os.path.join(root, "xml", "gone.xml"))
        code, listed = files(root)
        check(code == 0 and "xml/kept.xml" in listed and "modDesc.xml" in listed,
              f"ZIP-001 tracked files ship (got {listed})")
        check("untracked.xml" not in listed and "ignored.xml" not in listed,
              "ZIP-001 untracked and ignored files never ship")
        check("xml/gone.xml" not in listed, "ZIP-002 a tracked file deleted in the working tree doesn't ship")
        code, out, _, _ = fs25(root, "check", "--name", "FS25_Test")
        check("gone.xml" not in out and "1 left out" in out,
              "ZIP-002 the deleted file isn't reported either (only .gitignore is left out)")

    with TempDir() as root:   # not a git repository: every file counts as tracked, except .git/
        base_mod(root)
        write(root, "xml/a.xml", "<a/>")
        write(root, ".git/broken.xml", "<a/>")   # a .git folder that isn't a repository
        code, listed = files(root)
        check(code == 0 and listed == ["icon_test.dds", "modDesc.xml", "scripts/Main.lua", "xml/a.xml"],
              f"ZIP-001 ZIP-010 outside git every file counts, except .git/; sorted, with forward slashes (got {listed})")


def test_dev_dirs_and_types():
    with TempDir() as root:
        base_mod(root)
        for d in DEV_DIRS:
            write(root, f"{d}/x.xml", "<a/>")
        write(root, "Tests/upper.xml", "<a/>")
        write(root, "xml/docs/deep.xml", "<a/>")
        for e in GAME:
            write(root, f"game/{e[1:]}{e}", "x")
        write(root, "game/UPPER.XML", "<a/>")
        write(root, "game/model.i3d.shapes", "x")
        write(root, "game/model.i3d.anim", "x")
        for name in ("README.md", "LICENSE", "game/model.blend", "game/a.psd", "notes.md"):
            write(root, name, "x")
        code, listed = files(root)
        leaked = [f for f in listed if f.split("/")[0] in DEV_DIRS or f.startswith("Tests/")]
        check(not leaked, f"ZIP-003 nothing in a top-level development folder ships, in any case (leaked: {leaked})")
        check("xml/docs/deep.xml" in listed, "ZIP-003 only the top level counts: xml/docs/deep.xml ships")
        missing = [e for e in GAME if f"game/{e[1:]}{e}" not in listed]
        check(not missing, f"ZIP-004 every game file type ships (missing: {missing})")
        check("game/UPPER.XML" in listed, "ZIP-004 the extension counts in any case")
        check("game/model.i3d.shapes" in listed and "game/model.i3d.anim" in listed,
              "ZIP-004 .i3d.shapes and .i3d.anim ship")
        bad = [f for f in ("README.md", "LICENSE", "game/model.blend", "game/a.psd", "notes.md")
               if f in listed]
        check(not bad, f"ZIP-004 other file types never ship (shipped: {bad})")
        code, out, _, _ = fs25(root, "check", "--name", "FS25_Test", "--max-files", "0")
        check("  docs/x.xml  (development folder)" in out and "  README.md  (not a game file type)" in out,
              "ZIP-011 every left-out file is listed with its reason")
        check(f"{len(listed)} files go into the zip, " in out, "ZIP-011 the log counts the files that go in")


def test_png_and_modignore():
    with TempDir() as root:
        base_mod(root)
        write(root, "tex/a.png", "png")
        write(root, "tex/a.dds", dds(b"DXT5"))
        write(root, "tex/b.png", "png")
        write(root, "tex/c.png", "png")
        write(root, "other/c.dds", dds(b"DXT5"))   # another folder: not the same name
        write(root, "tex/d.png", "png")
        write(root, "tex/d.dds", dds(b"DXT5"))
        write(root, ".modignore", "\n".join([
            "# a comment line", "", "notes", "/scripts/Debug.lua/", "*.txt", "scripts/lower.lua",
            "keep", "!keep/wanted.xml", "!docs/needed.xml", "!LICENSE", "!tex/d.png", "tex/d.dds", "!tex/d.dds",
        ]) + "\n")
        write(root, "notes/a.xml", "<a/>")
        write(root, "notes/sub/b.xml", "<a/>")
        write(root, "scripts/Debug.lua", "x = 1")
        write(root, "scripts/Lower.lua", "x = 1")   # the pattern is lower case: no match
        write(root, "readme.txt", "x")
        write(root, "keep/wanted.xml", "<a/>")
        write(root, "keep/unwanted.xml", "<a/>")
        write(root, "docs/needed.xml", "<a/>")
        write(root, "LICENSE", "x")
        code, listed = files(root)
        check("tex/a.png" not in listed and "tex/a.dds" in listed, "ZIP-005 a .png next to its .dds doesn't ship")
        check("tex/b.png" in listed and "tex/c.png" in listed,
              "ZIP-005 a .png without a .dds of the same path and name ships")
        check("notes/a.xml" not in listed and "notes/sub/b.xml" not in listed,
              "ZIP-006 a .modignore folder name leaves out everything under it")
        check("scripts/Debug.lua" not in listed, "ZIP-006 a leading and trailing / in .modignore is ignored")
        check("readme.txt" not in listed, "ZIP-006 .modignore globs (*.txt)")
        check("scripts/Lower.lua" in listed, "ZIP-006 .modignore patterns are case sensitive")
        check("modDesc.xml" in listed and "# a comment line" not in " ".join(listed),
              "ZIP-006 comments and blank lines in .modignore leave nothing out")
        check("keep/wanted.xml" in listed and "keep/unwanted.xml" not in listed,
              "ZIP-007 !pattern puts a file back in that a .modignore pattern left out")
        check("docs/needed.xml" in listed, "ZIP-007 !pattern puts a file back in from a development folder")
        check("LICENSE" in listed, "ZIP-007 !pattern puts a file of a non-game type back in")
        check("tex/d.png" in listed and "tex/d.dds" in listed, "ZIP-007 !pattern keeps a .png next to its .dds")
        code, out, _, _ = fs25(root, "check", "--name", "FS25_Test", "--no-modhub")
        check("  tex/a.png  (a .dds of the same name ships instead)" in out and "  notes/a.xml  (.modignore)" in out,
              "ZIP-011 the reasons '.modignore' and 'a .dds of the same name ships instead'")
        code, listed = files(root, "--ext", ".LUA")
        check(code == 0 and listed == ["scripts/Lower.lua", "scripts/Main.lua"],
              f"ZIP-010 --ext lists only that extension, given in any case (got {listed})")


def test_build():
    with TempDir() as root:
        mod = os.path.join(root, "FS25_FolderName")
        os.makedirs(mod)
        base_mod(mod)
        write(mod, "xml/b.xml", "<b/>")
        write(mod, "xml/a.xml", "<a/>")
        write(mod, "docs/x.md", "not shipped")
        write(mod, "xml/big.xml", "<big>" + "".join(f"<v n=\"{(i * 7919) % 1000}\">{i % 97}</v>" for i in range(3000))
              + "</big>")
        out_dir = os.path.join(root, "out", "deeper")
        env = {"SOURCE_DATE_EPOCH": "1700000000"}
        code, out, errors, _ = fs25(mod, "build", "--out", out_dir, "--name", "FS25_Named", extra_env=env)
        zip_path = os.path.join(out_dir, "FS25_Named.zip")
        check(code == 0 and os.path.isfile(zip_path), f"ZIP-020 build writes <out>/<name>.zip, creating --out ({errors})")
        _, listed = files(mod)
        with zipfile.ZipFile(zip_path) as z:
            infos = z.infolist()
            names = [i.filename for i in infos]
            check(names == listed, f"ZIP-020 the zip holds exactly the shipped files, under their paths ({names})")
            check(names == sorted(names), "ZIP-021 the entries are in sorted order")
            check(all(i.compress_type == zipfile.ZIP_DEFLATED for i in infos), "ZIP-021 the entries are deflated")
            check(all(i.external_attr == 0o644 << 16 for i in infos), "ZIP-021 the entries have permissions 0644")
            want = time.gmtime(1700000000)[:6]
            check(all(i.date_time == want for i in infos), f"ZIP-021 every entry has SOURCE_DATE_EPOCH's time {want}")
            check(z.read("xml/a.xml") == b"<a/>", "ZIP-020 the files keep their content")
            big = z.getinfo("xml/big.xml")
            raw = z.read("xml/big.xml")
            c = zlib.compressobj(9, zlib.DEFLATED, -15)
            check(big.compress_size == len(c.compress(raw) + c.flush()),
                  "ZIP-021 the entries are deflated at level 9 (the size zlib's level 9 gives)")
        data = open(zip_path, "rb").read()
        digest = hashlib.sha256(data).hexdigest()
        sha = open(zip_path + ".sha256", "rb").read()
        check(sha == f"{digest}  FS25_Named.zip\n".encode(), f"ZIP-022 the .sha256 file: digest, two spaces, name, LF ({sha!r})")
        check(f"SHA-256 {digest}" in out and "Built " in out and "FS25_Named.zip (" in out,
              "ZIP-022 the log prints the zip, its size and its SHA-256")
        time.sleep(1.1)
        code, out, _, _ = fs25(mod, "build", "--out", out_dir, "--name", "FS25_Named", extra_env=env)
        check(open(zip_path, "rb").read() == data, "ZIP-021 a second build of the same files is byte for byte the same")

        code, out, _, _ = fs25(mod, "build", "--out", out_dir, extra_env={"SOURCE_DATE_EPOCH": "1"})
        with zipfile.ZipFile(os.path.join(out_dir, "FS25_FolderName.zip")) as z:
            check(code == 0 and z.infolist() and all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in z.infolist()),
                  "ZIP-021 a timestamp before 1980 becomes 1980-01-01; ZIP-020 the folder name is the default name")
        code, out, _, _ = fs25(mod, "build", "--out", out_dir, extra_env={"MOD_NAME": "FS25_FromEnv"})
        check(os.path.isfile(os.path.join(out_dir, "FS25_FromEnv.zip")), "ZIP-020 MOD_NAME names the zip without --name")
        cwd = os.getcwd()
        os.chdir(mod)
        try:
            code, out, _, _ = fs25(".", "build")
        finally:
            os.chdir(cwd)
        check(os.path.isfile(os.path.join(mod, "dist", "FS25_FolderName.zip")), "ZIP-020 --out defaults to dist")

    with TempDir() as root:   # the last commit's time, without SOURCE_DATE_EPOCH
        base_mod(root)
        git(root, "init", "-q")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "x", extra_env={"GIT_COMMITTER_DATE": "2024-05-06T07:08:10Z"})
        fs25(root, "build", "--out", os.path.join(root, "dist"), "--name", "FS25_Test")
        with zipfile.ZipFile(os.path.join(root, "dist", "FS25_Test.zip")) as z:
            dates = {i.date_time for i in z.infolist()}
        check(dates == {(2024, 5, 6, 7, 8, 10)}, f"ZIP-021 without SOURCE_DATE_EPOCH the last commit's time ({dates})")

    with TempDir() as root:   # neither: the current time
        base_mod(root)
        before = time.gmtime(time.time() - 2)[:6]
        fs25(root, "build", "--out", os.path.join(root, "dist"), "--name", "FS25_Test")
        after = time.gmtime(time.time() + 2)[:6]
        with zipfile.ZipFile(os.path.join(root, "dist", "FS25_Test.zip")) as z:
            dates = {i.date_time for i in z.infolist()}
        check(len(dates) == 1 and before <= min(dates) <= after,
              f"ZIP-021 without a commit, the current time ({dates}, {before}..{after})")

    with TempDir() as root:   # an error: no zip
        base_mod(root)
        write(root, "xml/broken.xml", "<a>")
        code, out, errors, _ = fs25(root, "build", "--out", os.path.join(root, "dist"), "--name", "FS25_Test")
        check(code == 1 and errors and not os.path.exists(os.path.join(root, "dist", "FS25_Test.zip"))
              and not os.path.exists(os.path.join(root, "dist", "FS25_Test.zip.sha256")),
              "ZIP-023 with an error, build writes no zip and no .sha256 and exits 1")
        check("Built " not in out, "ZIP-023 nothing says 'Built'")


def main():
    test_git_selection()
    test_dev_dirs_and_types()
    test_png_and_modignore()
    test_build()
    return done("fs25_mod.py zip")


if __name__ == "__main__":
    sys.exit(main())
