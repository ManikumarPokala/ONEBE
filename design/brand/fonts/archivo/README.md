# Archivo (variable: width 62–125, weight 100–900)

- **Sources:** the npm package `@fontsource-variable/archivo` 5.3.1 for the woff2 files, and the google/fonts repository for the TTF (see Files below). All files are unmodified.
- **Upstream:** https://github.com/Omnibus-Type/Archivo
- **Copyright:** 2020 The Archivo Project Authors.
- **Licence:** SIL Open Font License 1.1, in [OFL.txt](OFL.txt). No Reserved Font Name is declared.

## Files

| File | Source | Use |
| --- | --- | --- |
| `archivo-latin-wdth-normal.woff2`, `archivo-latin-wdth-italic.woff2` | `@fontsource-variable/archivo` 5.3.1 (npm), Latin subset, unmodified | Brand previews and design tools. The web app loads the same font from the npm package. |
| `Archivo[wdth,wght].ttf` | Google Fonts repository, unmodified (see below) | Video templates (Pango via Manim) and the PDF handout (ReportLab, via static instances generated at build time). Slides name the family only. |

### `Archivo[wdth,wght].ttf`

- **Source URL:** https://raw.githubusercontent.com/google/fonts/main/ofl/archivo/Archivo%5Bwdth%2Cwght%5D.ttf
- **Upstream commit of that file in google/fonts:** `6c70c829f09ea345d3590406693220ea35c6553f` (2021-02-04, "Archivo: Version 2.001 added"). The google/fonts `METADATA.pb` names the source repository https://github.com/googlefonts/Archivo at commit `b5d63988ce19d044d3e10362de730af00526b672`.
- **Font version:** 2.001 (`name` ID 5). Default instance: SemiBold (wght 600, wdth 100).
- **sha256:** `0e094a7d3c7c4c25cf1310c4b30014f1dae9332220b1c2c88f4fa996f0b05053`
- **Downloaded:** 2026-12-11 with curl into an empty directory, then checked before copying here: the font's `name` table (ID 0 copyright "Copyright 2020 The Archivo Project Authors (https://github.com/Omnibus-Type/Archivo)", ID 13 "This Font Software is licensed under the SIL Open Font License, Version 1.1", ID 16 family "Archivo") and the `OFL.txt` published next to it in google/fonts, whose licence text matches the [OFL.txt](OFL.txt) in this folder (same copyright line and terms; only whitespace differs).
- `services/media/tests/test_fonts_and_logo.py` checks this sha256, so a changed file fails CI until this record is updated.

Static instances that ReportLab needs are generated from this file with fontTools into
`services/media/build/cache/` (git-ignored) and are never committed.
