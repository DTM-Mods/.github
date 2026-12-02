# Settings page (SET)
The mod's page in the in-game settings: what can be set, what the defaults are, and that every player in a
multiplayer game sees the same values.

<!--
Template: rename this file after the area (plan.md, store.md, ...) and the prefix in the title (2 to 8 capitals
or digits, starting with a letter). One requirement per list item: - **PREFIX-NNN** text. Number in steps of
ten per section so related requirements can go in between later. Comments like this one are skipped.
-->

## Values
- **SET-001** The page lists every setting with its current value.
- **SET-002** A new savegame starts with the defaults: helpers on, interval 5 minutes.
- **SET-003** Values are saved with the savegame and read back when it loads.

## Multiplayer
- **SET-010** Only the server's admin can change a setting; other players see it greyed out.
- **SET-011** A change reaches every connected player, and players who join later get the current values.
- **SET-012** The page fits on screen at 1280x720 without overlapping the game's own options. [manual]
- **SET-013** Each setting has a tooltip in every language the mod speaks. [todo]
