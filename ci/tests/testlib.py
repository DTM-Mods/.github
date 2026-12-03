"""Helpers shared by the tests in ci/tests (not a test itself: run_all.py only runs test_*.py)."""
import os
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
CI = os.path.dirname(HERE)
REPO = os.path.dirname(CI)

failures = []


def check(ok, message):
    """One assertion: the message starts with the requirement IDs it checks."""
    print(("ok    " if ok else "FAIL  ") + message, flush=True)
    if not ok:
        failures.append(message)
    return ok


def done(name):
    print(f"\n{len(failures)} failure(s)" if failures else f"\nAll {name} checks passed")
    return 1 if failures else 0


CLEAN = ("GITHUB_ACTIONS", "GITHUB_STEP_SUMMARY", "MOD_NAME", "SOURCE_DATE_EPOCH")


def run(args, cwd=None, extra_env=None, input=None):
    """Runs a command without the CI variables of the calling run; returns (exit code, stdout, stderr)."""
    env = {k: v for k, v in os.environ.items() if k not in CLEAN}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env.update(extra_env or {})
    p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       input=input)
    return p.returncode, p.stdout, p.stderr


def py(script, *args, cwd=None, extra_env=None):
    return run([sys.executable, script] + list(args), cwd=cwd, extra_env=extra_env)


def write(root, rel, data):
    path = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = "wb" if isinstance(data, bytes) else "w"
    with open(path, mode, **({} if mode == "wb" else {"encoding": "utf-8", "newline": "\n"})) as fh:
        fh.write(data)
    return path


def dds(fourcc=b"DXT1", width=512, height=512, mips=1, compressed=True):
    """A DDS file's 128-byte header plus a little data: enough for fs25_mod.py's checks."""
    head = bytearray(128)
    head[0:4] = b"DDS "
    head[4:8] = (124).to_bytes(4, "little")
    head[12:16] = height.to_bytes(4, "little")
    head[16:20] = width.to_bytes(4, "little")
    head[28:32] = mips.to_bytes(4, "little")
    head[76:80] = (32).to_bytes(4, "little")
    if compressed:
        head[80:84] = (0x4).to_bytes(4, "little")
        head[84:88] = fourcc
    else:
        head[80:84] = (0x41).to_bytes(4, "little")   # RGB | alpha
    return bytes(head) + b"\0" * 64


class TempDir:
    """A temporary folder that is removed afterwards (also on Windows with read-only git files)."""

    def __enter__(self):
        self.path = tempfile.mkdtemp(prefix="dtm-ci-test-")
        return self.path

    def __exit__(self, *exc):
        def retry(func, path, *_):
            os.chmod(path, 0o700)
            func(path)
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.path, onexc=retry)
        else:
            shutil.rmtree(self.path, onerror=retry)


# ---------------------------------------------------------------- a small mod for ci/fs25_mod.py
FS25 = os.path.join(CI, "fs25_mod.py")


def moddesc(version="1.0.0.0", desc_version="116", title_en="Test Mod", title_de="Testmod",
            en="Description: does things.", de="Beschreibung: macht Dinge.", icon="icon_test.dds", extra=""):
    """A modDesc.xml that passes every check; each argument changes one part (None leaves it out)."""
    dv = f' descVersion="{desc_version}"' if desc_version is not None else ""
    parts = ['<?xml version="1.0" encoding="utf-8" standalone="no"?>', f"<modDesc{dv}>", "    <author>Test</author>"]
    if version is not None:
        parts.append(f"    <version>{version}</version>")
    titles = "".join(f"<{lang}>{t}</{lang}>" for lang, t in (("en", title_en), ("de", title_de)) if t is not None)
    parts.append(f"    <title>{titles}</title>")
    descs = "".join(f"\n        <{lang}><![CDATA[{t}]]></{lang}>" for lang, t in (("en", en), ("de", de))
                    if t is not None)
    parts.append(f"    <description>{descs}\n    </description>")
    if icon:
        parts.append(f"    <iconFilename>{icon}</iconFilename>")
    parts.append('    <extraSourceFiles><sourceFile filename="scripts/Main.lua"/></extraSourceFiles>')
    if extra:
        parts.append(extra)
    parts.append("</modDesc>")
    return "\n".join(parts) + "\n"


def base_mod(root, **kw):
    """A script mod without errors or warnings except 'no ModHub screenshots'."""
    write(root, "modDesc.xml", moddesc(**kw))
    write(root, "icon_test.dds", dds())
    write(root, "scripts/Main.lua", "Main = {}\nfunction Main.hello()\n    return 1\nend\n")
    return root


def fs25(root, *args, extra_env=None):
    """Runs ci/fs25_mod.py on the mod in root; returns (exit code, output, errors, warnings)."""
    cmd = list(args)
    code, out, err = run([sys.executable, FS25] + cmd + ["--root", root], extra_env=extra_env)
    text = out + err
    errors = [l[len("ERROR: "):] for l in text.splitlines() if l.startswith("ERROR: ")]
    warnings = [l[len("warning: "):] for l in text.splitlines() if l.startswith("warning: ")]
    return code, text, errors, warnings


def git(root, *args, extra_env=None):
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_NOSYSTEM": "1"}
    env.update(extra_env or {})
    code, out, err = run(["git", "-C", root, "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false"] + list(args),
                         extra_env=env)
    if code != 0:
        raise RuntimeError(f"git {' '.join(args)}: {err}")
    return out


def has(lines, *parts):
    """The lines that contain every part."""
    return [l for l in lines if all(p in l for p in parts)]
