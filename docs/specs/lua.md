# Lua 5.1 syntax check (LUA)
`ci/fs25_mod.py lua` checks that every shipped script parses as GIANTS' Lua 5.1: the game stops loading a mod
whose script uses newer syntax (`goto`, `//`, bit operators). Nothing in the scripts runs.

## The check
- **LUA-001** Every shipped `.lua` file (see [zip.md](zip.md)) is parsed, and only those: a script in `tests/` or
  left out by `.modignore` isn't.
- **LUA-002** The parser is `luac5.1 -p` when it is on the PATH (`--luac` names another), otherwise the lupa Python
  package's Lua 5.1, which says so in one line. With neither, the check is one error
  (`... isn't installed and the lupa Python package isn't either`).
- **LUA-003** GIANTS' `continue` statement is accepted: before parsing, every `continue` that isn't part of a
  longer name, a field or method (`x.continue`, `x:continue`) or right after a quote becomes `do end`, on the same line, so line numbers
  stay right.
- **LUA-004** A script that doesn't parse is an error naming the file, the line and the parser's message; under
  GitHub Actions it is an annotation on that file and line. The command then exits 1.
- **LUA-005** When every script parses, it prints `All N Lua files parse as GIANTS Lua 5.1.` and exits 0.
