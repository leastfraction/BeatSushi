# BeatSushi

A free [REAPER](https://www.reaper.fm/) JSFX performance sampler and loop
slicer. Load a WAV (or record from the track input), cut it into up to 32
slices, play the slices from the white MIDI keys, skip the ones you don't
want, edit each slice, route each slice to its own stereo output, and
export WAV/SFZ.

![BeatSushi in the Vice theme](docs/images/vice.png)

*Vice, the default theme.*

This is the first public source release. It is a **pre-release**, tagged
**v0.9.0**. The plug-in's own version string is still **v4.6.1**. A few
small changes are planned before public **v1.0**. The author has
regression-tested this build in REAPER.

## Features

- Load a break by dropping a WAV onto the waveform, or browse from the
  companion script. Record from the track input (manual, threshold, or
  transport). WAVs longer than 30 seconds, or larger than the 3,600,000-value
  sample bank, are rejected rather than truncated.
- 1–32 slices with draggable dividers, split, merge, even reset, and
  optional zero-crossing snap. Divider lock protects the geometry.
- Play slices from consecutive white keys starting at C4 (MIDI 60). Velocity
  sensitive, 64-voice polyphony. One-Shot or Gate playback per slice.
- Skip slices without deleting them. A compact (collapsed) view hides
  skipped slices and remaps the white keys to the remaining ones. Output
  buses and slice numbers stay put.
- Per-slice gain, pan, pitch (playback-speed, ±12 semitones), reverse,
  fades, and stutter rate. Black-key stutter, with a modifier for E/B, and
  live rate from the mod wheel (CC1).
- Five Slice State slots store slice layouts and per-slice settings (not
  the sample itself).
- Output bit-depth and sample-rate reduction, saturation, optional short
  IR convolution, and a look-ahead peak limiter.
- Stereo mix or 32 independent stereo outputs, with a companion action to
  create one receive track per slice.
- Export embedded audio as 24-bit WAV plus an SFZ map (skipped slices
  omitted). Or render a single slice to the REAPER timeline.
- Seven colour themes. The theme is saved per instance.

![BeatSushi in the Dusk theme](docs/images/dusk.png)

*Dusk.*

## Requirements

- **REAPER 6.44 or newer.** The JSFX uses `options:gfx_hz` and
  `options:gfx_idle` (6.44+). The companion script uses Lua 5.3
  (`string.pack`), which REAPER 6 and 7 provide. **REAPER 7.x is
  recommended.**
- The companion's SFZ save dialog uses `reaper.GetUserFileName` (recent
  REAPER 7.x) or, if that is missing, [js_ReaScriptAPI](https://forum.cockos.com/showthread.php?t=212174)
  from ReaPack. No other extensions are required (no SWS, no ReaImGui).
- REAPER only. The JSFX UI, the Lua companion, and the shared-memory
  bridge are host-specific.

## Install

A [ReaPack](https://reapack.com/) index is planned, but is not set up yet.
Until then, install the files by hand:

1. In REAPER, choose **Options → Show REAPER resource path in
   explorer/finder**.
2. Copy `BeatSushi.jsfx`, the `BeatSushi_lib/` folder, and the
   `BeatSushi_assets/` folder into the `Effects` directory, for example
   `Effects/BeatSushi/`. Those three items must stay side by side.
3. Add **JS: BeatSushi** to a track (an instrument slot, or before the
   track FX).
4. In REAPER: **Actions → Show action list → New action → Load
   ReaScript**, pick `BeatSushi_Drop_Zone.lua`, and run it. Keep its
   small window open while you browse, export, or create output tracks.

The file `extras/BeatSushi_singlefile.jsfx` is a generated alternative
that does not need the `BeatSushi_lib/` folder. It still needs
`BeatSushi_assets/` next to it. Do not load both builds in the same
project: they share the same shared-memory bridge name.

If you have an older internal build under the name White Key BreakSlicer,
see [MIGRATION.md](MIGRATION.md). Existing projects will not pick up this
plug-in automatically.

## Quick start

1. Add BeatSushi to a track and open its editor so the graphics window
   is running.
2. Drop a WAV onto the waveform, or record from the track input, or use
   **Browse WAV** in the Drop Zone window (select the BeatSushi track
   first).
3. Play from C4 upwards on the white keys. Click a slice to select and
   audition it (vertical position in the waveform sets preview pitch).
4. Drag dividers to recut the break. Right-click a slice to skip or
   restore it, or to render it to the timeline. The eye button above the
   waveform toggles the compact view.
5. Cycle themes with the shirt icon at the bottom right (Shift-click
   goes backwards).

## Themes

Click the shirt icon to cycle, Shift-click to go back:

| # | Name | Notes |
|---|------|--------|
| 0 | LCD Classic | Procedural |
| 1 | Midnight | Procedural |
| 2 | Cream | Procedural |
| 3 | Blueprint | Procedural |
| 4 | Graphite | Procedural |
| 5 | **Vice** | Default. Neon on dark, with a chassis plate and neutral-gray controls. |
| 6 | Dusk | Muted synthwave, same gray controls as Vice. |

## Skipping slices and compact view

Right-click a slice and choose **Skip Slice** or **Restore Slice**. A
skipped slice is muted on MIDI (and its black-key stutter) but stays
visible, ghosted, editable, and auditionable with the mouse in the full
view. At least one slice must stay active.

The eye button above the waveform (left of the divider lock) toggles the
**compact view**: skipped slices are removed from the display and the
rest join proportionally. Nothing is deleted or moved. In compact view:

- Still works: audition, selection, per-slice editing, MIDI, stutter,
  right-click skip/render, and recalling a Slice State.
- Blocked (dimmed, with a status hint): zoom/pan, divider
  drag/split/merge, Reset Even, Undo/Redo, saving into an *empty* Slice
  State slot, and changing the slice count (including host automation or
  MIDI-learn of that parameter).
- If the selected slice is skipped or hidden, the selection moves to the
  nearest playable slice (left first, then right).

Compact view is a session preference. It is not saved; every project
opens in the full view.

Playable slices map to consecutive white keys from C4. Slice numbers and
multi-out buses never compact: a skipped slice keeps its output pair.

![Vice compact view](docs/images/vice-compact.png)

*The same loop in Vice, compact view, with skipped slices hidden.*

## Drop Zone

`BeatSushi_Drop_Zone.lua` is a small companion window, not a replacement
for the JSFX editor. Keep the JSFX graphics window open while exporting.

- **Browse WAV** — load a file into the BeatSushi instance on the
  selected track. You can also drop a WAV onto this window, or onto the
  JSFX waveform (the waveform drop targets that exact instance).
- **Export WAV + SFZ** — writes 24-bit WAVs and an SFZ map from the
  audio embedded in the plug-in, so the original file is not required.
  Skipped slices are omitted and keys are packed consecutively.
  You choose source-style export (reverse applied in the WAV; gain, pan,
  pitch, and Gate/One-Shot in the SFZ) or processed (reverse, gain, pan,
  and pitch baked into the WAV). Playback fades and global output
  effects are never baked.
- **Create Output Tracks** — one stereo receive track per slice, named
  `BeatSushi NN - <key>`. A skipped slice is labelled `skipped`. Running
  it again refreshes names it generated earlier and leaves tracks you
  renamed alone.

JSFX buttons target their own instance. For the companion window, select
the BeatSushi track first.

## Known limitations

- The plug-in has its own undo history for slice edits, and REAPER has
  its own undo. The two are independent.
- Reserved parameters 2, 3 and 8 are unused placeholders. Parameter
  numbers stay fixed because the companion script and host automation
  address them by index.
- The sample bank is a fixed 3,600,000 values, so high project sample
  rates shorten the maximum recording/import length (for example 18.75 s
  of stereo at 96 kHz, still subject to the 30-second cap). Oversized
  files are rejected.
- Convolution uses partitioned FFT and has a cost, especially with many
  active slice buses.
- A stopped or offline FX chain cannot record, even if an upstream input
  meter is moving.
- This release does not load projects saved by White Key BreakSlicer or
  by BeatSushi v4.6 and older. See [MIGRATION.md](MIGRATION.md).

## Developer tools

The plug-in does not need anything in `developer_tools/` to run. Those
scripts build an offline EEL2 harness, compile every JSFX section, check
the memory map, and run skip, limiter, save/load, UI, and Lua tests.
See [developer_tools/README_DEV.txt](developer_tools/README_DEV.txt).

## License

BeatSushi is released under the [MIT License](LICENSE).
See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) as well.

## Credits

Built by Jason with AI assistance (Grok Bot).
