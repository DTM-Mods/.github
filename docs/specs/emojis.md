# Discord emoji table (EMO)
`ci/discord_emojis.py`: the DTM Discord's custom emojis for every post the workflows and scripts make (releases,
test builds, issues, server status). A webhook must write a custom emoji in full (`<a:name:id>`), so the table
holds the full form of each.

## The table
- **EMO-001** Every entry of `EMOJIS` is the full form of the emoji named by its key: `<a:name:id>` (animated) or
  `<:name:id>`, with a numeric id.
- **EMO-002** `ROLES` names the kinds of post: `online`, `restarting`, `waiting`, `down`, `warn`, `xml`, `lua`,
  `bug`, `clean`, `new_mod`, `update`, `test`, `fixed`, `github`, `dtm` and `party`; each has the emoji names to
  try, in order, and a plain Unicode emoji.

## Using it
- **EMO-010** `get(role)` gives the full form of the first of the role's names that is in `EMOJIS`, and the role's
  Unicode emoji when none is, so a post never breaks.
- **EMO-011** `line(role, text)` is that emoji, a space and the text.
- **EMO-012** `shortcodes(text)` turns every `:name:` of an emoji in `EMOJIS` into its full form. Names that aren't
  in the table stay as they are, and so do emojis already in full form (`<a:name:id>`, `<:name:id>`). Text
  without a `:name:` (also empty text or `None`) comes back unchanged.
- **EMO-013** Run on its own, it prints the number of custom emojis, then one line per kind of post with its emoji
  and its names, a name missing from the table marked with ` -`.
