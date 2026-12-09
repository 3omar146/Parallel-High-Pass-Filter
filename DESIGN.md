---
name: High-Pass Filter
description: A precision bench for one image filter; neutral graphite around the image, one amber action, timing as the result.
colors:
  canvas: "#1B1B1B"
  panel: "#232323"
  field: "#2C2C2C"
  field-hover: "#353535"
  selected: "#474747"
  border: "#3A3A3A"
  text: "#ECECEC"
  text-secondary: "#A8A8A8"
  text-tertiary: "#8C8C8C"
  disabled: "#5E5E5E"
  accent: "#D9A441"
  accent-hover: "#E6B65C"
  on-accent: "#1B1B1B"
  ok: "#5FB37A"
  error: "#E5685B"
typography:
  display:
    fontFamily: "Cascadia Mono, Consolas, monospace"
    fontSize: "30px"
    fontWeight: 700
  headline:
    fontFamily: "Segoe UI Variable Text, Segoe UI, sans-serif"
    fontSize: "16px"
    fontWeight: 700
  title:
    fontFamily: "Segoe UI Variable Text, Segoe UI, sans-serif"
    fontSize: "15px"
    fontWeight: 700
  body:
    fontFamily: "Segoe UI Variable Text, Segoe UI, sans-serif"
    fontSize: "14px"
    fontWeight: 400
  label:
    fontFamily: "Segoe UI Variable Text, Segoe UI, sans-serif"
    fontSize: "13px"
    fontWeight: 400
  mono:
    fontFamily: "Cascadia Mono, Consolas, monospace"
    fontSize: "13px"
    fontWeight: 400
  mono-strong:
    fontFamily: "Cascadia Mono, Consolas, monospace"
    fontSize: "14px"
    fontWeight: 700
rounded:
  segment: "4px"
  md: "6px"
spacing:
  xs: "6px"
  sm: "8px"
  md: "14px"
  lg: "20px"
  xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-accent}"
    typography: "{typography.title}"
    rounded: "{rounded.md}"
    height: "44px"
  button-primary-hover:
    backgroundColor: "{colors.accent-hover}"
  button-secondary:
    backgroundColor: "{colors.field}"
    textColor: "{colors.text}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    height: "34px"
  button-secondary-hover:
    backgroundColor: "{colors.field-hover}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.text-secondary}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    height: "28px"
  button-ghost-hover:
    backgroundColor: "{colors.field-hover}"
  segmented:
    backgroundColor: "{colors.field}"
    rounded: "{rounded.md}"
    padding: "3px"
  segmented-option:
    backgroundColor: "transparent"
    textColor: "{colors.text-secondary}"
    rounded: "{rounded.segment}"
    height: "30px"
  segmented-option-selected:
    backgroundColor: "{colors.selected}"
    textColor: "{colors.text}"
  input-number:
    backgroundColor: "{colors.field}"
    textColor: "{colors.text}"
    typography: "{typography.mono}"
    rounded: "{rounded.md}"
    width: "56px"
    height: "34px"
  table-heading:
    backgroundColor: "{colors.field}"
    textColor: "{colors.text-secondary}"
    padding: "6px 8px"
  table-row-selected:
    backgroundColor: "{colors.selected}"
    textColor: "{colors.text}"
  log:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.text-secondary}"
    typography: "{typography.mono}"
    rounded: "{rounded.md}"
  toolbar:
    backgroundColor: "{colors.panel}"
    height: "56px"
  rail:
    backgroundColor: "{colors.panel}"
    width: "332px"
  status-bar:
    backgroundColor: "{colors.panel}"
    height: "40px"
---

# Design System: High-Pass Filter

## Overview

**Creative North Star: "The Precision Bench"**

A single-purpose instrument for one filter. The image owns the window on a neutral graphite canvas; every control sits in one aligned left rail; the measured time is the headline result. Nothing in the chrome may bias how gray levels and edges are judged, so every surface is pure neutral (equal R, G and B, no tint) and color is reserved for meaning.

The window is dense and calm: a 56 px toolbar, a 332 px rail, the viewer filling the rest, a 220 px Runs/Log panel under the viewer and a 40 px status bar. Depth comes from three flat tonal layers and 1 px borders, never from shadows. One muted amber accent marks the single thing to do next (Run) and the one thing to drag (the wipe handle). It is a native Windows desktop app (Python + CustomTkinter); sizes below are at 100% scaling and CustomTkinter multiplies them by the Windows DPI scale.

It deliberately refuses the stock CustomTkinter blue demo look and the neon-on-black "hacker" look.

**Key Characteristics:**
- Pure neutral graphite in three layers: canvas, panel, field.
- One amber accent, only for Run, the wipe handle and transient build progress.
- Segoe UI Variable for words; Cascadia Mono for numbers, weights and logs.
- 6 px radii, 1 px borders, no shadows, no glow.
- The image is never upscaled and is drawn on the canvas tone so its own gray levels read true.

## Colors

A strictly neutral graphite scale with one muted amber and two status hues.

### Primary
- **Bench Amber** (accent): the Run button fill, the wipe divider and its round handle, and the build-status dot and text while a build is in progress. Nothing else.
- **Lit Amber** (accent-hover): Run on hover only.
- **Graphite Ink** (on-accent): text and grip marks drawn on amber; the same value as the canvas.

### Neutral
- **Canvas Graphite** (canvas): window background, viewer, image matte, log well.
- **Panel Graphite** (panel): toolbar, rail, bottom panel, status bar, table body.
- **Field Graphite** (field): raised controls: secondary buttons, segmented tracks, entries, option menus, table headings.
- **Field Hover** (field-hover): hover on fields, ghost buttons and table headings.
- **Selection Gray** (selected): the selected segment, the selected table row, the option-menu hover. Selection is a neutral lift, not amber.
- **Hairline** (border): every 1 px border and separator, image frames, the viewer's left edge.
- **Paper White** (text): primary text, headings, the headline time.
- **Muted Gray** (text-secondary): labels, unselected segments, log body, image captions.
- **Quiet Gray** (text-tertiary): hints, empty states, captions under controls, file path. Holds at least 4.5:1 on panel.
- **Spent Gray** (disabled): disabled segment and button text, the workers entry when Sequential is selected.

### Status
- **Pass Green** (ok): build-ready dot, `ok` lines in the log.
- **Fault Red** (error): build failure, run errors in the status bar, `error` lines in the log.

### Named Rules
**The Neutral Bench Rule.** Every surface and text tone is pure gray with R = G = B. A tinted neutral biases the eye when judging the filter's mid-gray output, so none is allowed.

**The One Amber Rule.** Amber appears only on the primary action, the wipe handle and transient build progress. Selection, focus and data use neutrals.

## Typography

**Body Font:** Segoe UI Variable Text (fallback Segoe UI)
**Mono Font:** Cascadia Mono (fallback Consolas)

**Character:** The Windows system sans for every word, so the tool feels native; a monospace with tabular figures for every number that is compared or read at projector distance.

### Hierarchy
- **Display** (Cascadia Mono, 700, 30px): the latest run time in the viewer header ("11.40 ms"). One per window.
- **Headline** (Segoe UI Variable Text, 700, 16px): the app title in the toolbar.
- **Title** (Segoe UI Variable Text, 700, 15px): rail section headings (Image, Backend, Kernel) and the Run label. The run detail line beside the time uses the same 15px at regular weight.
- **Body** (Segoe UI Variable Text, 400, 14px): buttons, menus, labels, status text, viewer captions. The floor for anything read during a demo.
- **Label** (Segoe UI Variable Text, 400, 13px): hints under controls, segmented options in the kernel, view and panel controls, the ghost Clear button, file path.
- **Mono** (Cascadia Mono, 400, 13px): log output and the workers entry.
- **Mono Strong** (Cascadia Mono, 700, 14px): the run time in the status bar, or "Error".
- **Table** (Segoe UI Variable Text, 12pt rows, 11pt bold headings as Tk point sizes): the Runs history. Numeric columns are right-aligned.

### Named Rules
**The Numbers Are Mono Rule.** A time, a weight or a worker count is set in Cascadia Mono; prose and labels never are.

## Layout

A fixed application frame. Row 0 is the toolbar across the full width. Below it the left rail (332 px, fixed) spans down to the status bar; the right column holds the viewer (expands) above the bottom panel (220 px, fixed). The status bar (40 px) runs the full width at the bottom. The window opens maximized with a 1100 × 680 minimum.

- Rail: content inset 20 px left and right. Sections are Heading, control, 22 px caption line, then a 1 px separator; 18 px above the first heading, 16 px above later ones, 8 px under each heading, 14 px above each separator, 6 px above captions, 10 px between stacked controls. Run is packed to the bottom of the rail (12 px above, 20 px below) so it never moves.
- Viewer: 24 px side padding; header row (time, detail, view toggle at right) 14 px from the top; image area keeps 24 px padding and a 30 px caption band above the image; side-by-side images sit 16 px apart.
- Bottom panel: tabs header 12 px top and 8 px bottom, 24 px left and 20 px right; content 14 px from the bottom.
- Control heights: 44 px primary, 34 px fields and secondary buttons, 30 px segments, 28 px ghost buttons.

### Named Rules
**The Image Owns The Window Rule.** Panels that grow (the run history, the log) share the fixed bottom slot; opening one never shrinks the viewer.

## Elevation & Depth

Flat. There are no shadows and no glow anywhere. Depth is three tonal steps (canvas, panel, field) separated by 1 px Hairline borders; the selected state lifts one more step to Selection Gray.

### Named Rules
**The Flat Bench Rule.** Depth is tone plus a 1 px hairline. A shadow or glow is never added, including on hover or focus.

## Shapes

Square-ish and quiet. Controls use 6 px radii; the option inside a segmented track uses 4 px so it nests inside the 6 px track with a 3 px inset. Structural bars (toolbar, rail, panel, status bar, separators) are square (0 px). Images get a square 1 px Hairline frame and are never rounded or clipped. The only round shapes are the 10 px build-status dot and the wipe handle.

## Components

### Buttons
- **Shape:** gently squared corners (6px).
- **Primary (Run):** full rail width, 44 px tall, Bench Amber fill, Graphite Ink 15px bold label; Lit Amber on hover. Disabled text is a dimmed amber-brown. One per window.
- **Secondary:** Field Graphite with a 1 px Hairline, Paper White 14px label, 34 px tall; Field Hover on hover; Spent Gray text when disabled. Used for Build Release, Save Output…, Upload Image… and the − / + stepper keys.
- **Ghost:** transparent, Muted Gray label, Field Hover on hover. 34 px with 14px text in the toolbar (Show log), 28 px with 13px text in panel headers (Clear).

### Segmented control (signature)
- **Style:** a Field Graphite track with a 1 px Hairline and 6px radius; equal-width options, 30 px tall, inset 3 px.
- **State:** selected option is Selection Gray with Paper White text; others are transparent with Muted Gray text and Field Hover on hover.
- **Per-option disable:** any single option can be disabled (Spent Gray text, no click). Unbuilt backends stay visible but cannot be chosen; Wipe is disabled until an output exists.
- **Used for:** backend, kernel size, view mode (Side by side / Wipe) and the bottom panel tabs (Runs / Build and run log).

### Inputs / Fields
- **Workers stepper:** − button, a 56 × 34 px centered mono entry, + button, 6 px apart. Label "Threads" or "Processes" by backend; label goes Quiet Gray and the entry Spent Gray when Sequential is selected.
- **Option menu (samples):** Field Graphite, 34 px, 6px radius; dropdown rows hover in Selection Gray.

### Kernel preview (signature)
A square grid of the K × K weights drawn in the filter's own output tones: each cell is gray level `128 + weight × 40` (clamped 0 to 255), so 0 reads as mid-gray, the −1 arms darker and the center brighter, exactly the scale the result uses. Cells are at most 40 px (the grid at most 176 px), separated by 1 px panel-colored gaps, weights in Cascadia Mono. A Quiet Gray caption underneath states center, arms and sum.

### Image viewer (signature)
- Images sit on the canvas tone with a 1 px Hairline frame and a Muted Gray caption above (file name and scale, or the output description).
- **Fit:** scale down to fit, never up, so pixels stay 1:1 when they fit.
- **Side by side:** input and output, 16 px gap, centered.
- **Wipe:** output with the input revealed to the left of an amber divider (2 px) carrying an 18 px amber disc with two Graphite Ink grip lines. Drag or use the arrow keys.
- **Empty state:** "Choose an image to start" in 18px bold Paper White with a Quiet Gray instruction line.

### Result header
The latest time in Display mono, Paper White, then a 15px Muted Gray line: backend, kernel, workers, and "speedup N.NN×" or "baseline". Before the first run it shows "No run yet" in 15px Quiet Gray.

### Runs table
Panel-colored rows (30 px), Field Graphite headings in Muted Gray, framed by a 1 px Hairline; selected row is Selection Gray. Columns: Image, Backend, Kernel, Workers, Time (ms), Speedup. Speedup reads "baseline" for Sequential, a ratio against the latest matching Sequential run, or "—" when there is none. Newest run first.

### Log
Canvas-colored well with a 1 px Hairline and 6px radius, 13px Cascadia Mono in Muted Gray; step lines Paper White, ok lines Pass Green, error lines Fault Red. No wrapping.

### Toolbar and status bar
Panel Graphite bars. Toolbar: title, Build Release, a 10 px status dot (Quiet Gray idle, Pass Green ready, Bench Amber building, Fault Red failed) with status text, Show log, and Save Output… at the right. Status bar: a 1 px top hairline, the time in Mono Strong, run info in Muted Gray, the output path right-aligned in Quiet Gray.

## Do's and Don'ts

### Do:
- **Do** keep every surface and text tone pure gray (R = G = B), from the canvas (#1B1B1B) to Paper White (#ECECEC).
- **Do** reserve amber (#D9A441) for Run, the wipe handle and in-progress build status.
- **Do** set every compared number (times, weights, worker counts) in Cascadia Mono.
- **Do** show unavailable options disabled in place rather than hiding them.
- **Do** separate layers with 1 px Hairline (#3A3A3A) borders and tonal steps only.
- **Do** keep body text at 14px or larger; 13px is for secondary hints only.

### Don't:
- **Don't** tint neutrals or put any color behind the images; it biases how gray levels are judged.
- **Don't** use amber for selection, focus or data; selection is Selection Gray (#474747).
- **Don't** add shadows, glows or gradients.
- **Don't** upscale an image in the viewer.
- **Don't** use the stock CustomTkinter blue theme or a neon-on-black "hacker" palette.
- **Don't** let the log or history push into the viewer; they share the fixed bottom panel.
