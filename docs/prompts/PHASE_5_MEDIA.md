Read CLAUDE.md and docs/PRD.md. Phase 4 must be approved first.
Goal: animated explainer videos and learning media, code first (Rule 1).
Deliverables:
1.  Script and storyboard generation from lesson content, saved as schema-validated scene specs in contracts/.
2.  Deterministic scene renderer (licence-checked open-source library chosen in Phase 1) for diagrams, tactical map schematics, text and motion graphics, using the brand video template.
3.  Narration with the chosen open-weight text-to-speech model, using each game pack's pronunciation lexicon.
4.  Subtitles timed from the script and narration, exported as VTT.
5.  Video assembly with FFmpeg: 1920x1080, 30 fps, H.264 MP4.
6.  Scene-level regeneration without re-rendering the whole video.
7.  Video workspace and storyboard editor screens; image and illustration preview; slide decks and PDF handouts generated with code.
8.  Media QA checks: resolution, audio levels, subtitle sync, file integrity, missing scenes.
9.  Confirm no extracted game assets appear anywhere (docs/research/GAME_IP_POLICY.md).
End with docs/delivery/sprints/PHASE_5_REPORT.md including render time and GPU cost per video, then stop for PO review.