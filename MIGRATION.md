# Migrating from older internal builds

BeatSushi v4.6.1 (public pre-release v0.9.0) is a clean break from
White Key BreakSlicer and from BeatSushi v4.6 and older. There is no
automatic project conversion.

1. **New names.** Everything is called BeatSushi now:
   `BeatSushi.jsfx`, `BeatSushi_lib/`, `BeatSushi_assets/`,
   `BeatSushi_Drop_Zone.lua`, the shared-memory bridge name
   `BeatSushiBridge`, and project-extension keys `BS_*` on route tracks.

   REAPER identifies an effect by its file name, so existing projects that
   use `JS: White Key BreakSlicer` will not pick up the new plug-in by
   themselves. For each old instance, add `JS: BeatSushi` and set it up
   again.

2. **New saved-state format.** This release writes a versioned header
   (format 1) and does not read project state saved by v4.6 or older.
   Old projects keep working with the old plug-in as long as you leave it
   installed under its old name; they cannot be converted.

3. **Route tracks.** Old route tracks named `BreakSlicer NN - ...` are
   not recognized by the new companion. Delete them and run
   **Create Output Tracks** / **Make Routes** again.

4. **Companion script.** Remove the old Lua companion action and load
   `BeatSushi_Drop_Zone.lua`. The old and new scripts use different
   bridge names and do not talk to each other's plug-in.

5. **Parameters.** The parameter list is unchanged (245 parameters, same
   order), so DAW automation and MIDI learn written for this plug-in stay
   valid across future 4.6.x / v0.9.x updates. Parameters 2, 3 and 8 are
   reserved placeholders.
