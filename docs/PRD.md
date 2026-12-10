ONEBE — Product Requirements Document. Tagline: One Network, Every Brain, Engaged. Product Owner (PO): Manikumar Pokala. Domain collaborator: GG Life Esports team. Status: v1.0 baseline (2026-12-10). Scope changes need PO approval and a CHANGELOG entry.
1. What ONEBE is
An internal tool for the GG Life team to research, generate, review and package Esports courses. A designer enters seven inputs; ONEBE produces a complete course (curriculum, lessons, exercises, assessments, animated explainer videos, slides, graphics) that humans review, edit, regenerate in parts, and export.
ONEBE is not an LMS, a student enrollment or payment system, a tournament manager, a game launcher, or a general course generator for non-gaming subjects.
2. Fixed constraints (decided by PO)
Constraint
Decision
Consequence
Spend
Zero spend on tools and assets; GCP hosting is the only cost, kept under USD 500/month, minimised
GPU scales to zero; no always-on GPU; batch jobs; one shared model server
Users
GG Life team only
No public sign-up, multi-tenancy or billing; assume under 25 users
Games
BGMI, Free Fire and Valorant from v1
Games are plug-in game packs (config + knowledge base)
AI
Code first; open-weight self-hosted models only where code cannot do the job; no paid AI APIs
Every model's commercial-use licence recorded in MODEL_EVALUATION.md before adoption
Cloud
GCP, pending confirmed project, billing and GPU quota
Nothing deployed until PO confirms access; local dev works without GCP
3. Users and roles
Role
Can
Admin
Manage users, game packs, model config; view costs and infrastructure
Course Designer
Create projects, run generation, edit everything, request regeneration
Domain Reviewer (GG Life expert)
Review, comment, approve or reject game accuracy
Viewer
Read-only preview
Authentication: Google sign-in restricted to an allow-list of GG Life accounts (method decided in an ADR).
4. The seven inputs (exactly these, all mandatory)
1.  Game (from enabled game packs)
2.  Course topic
3.  Target audience
4.  Skill level (Beginner / Intermediate / Advanced / Pro)
5.  Region
6.  Language (English only in v1)
7.  Learning objectives (1 to 8 items)
The system infers everything else (duration, module count, formats, assessment types, media plan) and shows its inferences for editing before full generation.
5. Outputs of one generation run
• Course frame: title, description, audience, prerequisites, objectives, outcomes, duration, learning pathway.
• Curriculum: modules, lessons, topics, in sequence.
• Lessons: explanation, game-specific examples, tactical breakdowns, drills, training routines, scenarios.
• Assessments: quizzes with answer explanations, assignments, rubrics; each item mapped to a learning objective.
• Media: one animated explainer video per lesson (2 to 5 minutes), tactical diagrams, infographics, thumbnail, slide deck per module, PDF handouts, narration and subtitles.
• Quality: automated QA report, domain-review status, regeneration history.
• Export: ZIP with JSON manifest, Markdown/HTML lessons, PDFs, MP4 videos, VTT subtitles, PPTX/PDF slides, images. SCORM is a later option.
6. Media rules
• Pipeline: lesson, script, storyboard, scenes, visuals, animation, narration, subtitles, assembly, QA, final MP4.
• Deterministic first: diagrams, map schematics, text and motion graphics rendered from code, so a scene regenerates alone and renders the same twice.
• Generative images only where code cannot do it, from licence-verified models.
• Subtitles produced from script and narration timings.
• Pronunciation lexicon per game pack for gaming terms.
• Output 1920x1080, 30 fps, H.264 MP4, consistent brand template.
• Excluded: AI human presenters, avatars, lip-sync, photoreal instructors.
7. Game IP and content safety
• No extracted game assets: no official logos, maps, character art, screenshots or audio from Krafton, Garena or Riot.
• Maps and tactics shown as original schematic diagrams.
• Game names used descriptively. Each publisher's fan-content policy summarised in docs/research/GAME_IP_POLICY.md before media ships.
• gglife.app research: public pages only, respecting terms and robots.txt, facts separated from assumptions.
8. Game accuracy
• Each game pack has a curated, source-tagged knowledge base maintained with GG Life experts, and a current patch version.
• The research agent marks any claim it cannot source as unverified.
• Every course records its patch version. Domain Reviewer approval is required before final export.
9. Runtime AI agents (inside the product)
Logical roles sharing one model server and one workflow engine: Orchestrator, Esports Research, Instructional Design, Curriculum Design, Content Generation, Assessment Design, Media Production, Quality Assurance, Content Refinement. Requirements: schema-validated outputs, persisted state per step, resume after failure, targeted regeneration (course, module, lesson, assessment item, video scene), per-run cost and latency logging.
10. Screens
v1: sign-in; dashboard; 7-input course wizard; generation monitor; curriculum editor; lesson editor; assessment builder; video workspace with storyboard and scene regeneration; asset library; QA and review; course preview; export; generation history; settings (users, game packs, models); error and recovery states.
Later: infrastructure monitoring UI (GCP console in v1), advanced project management.
All screens: loading, empty, error and success states; keyboard accessible; WCAG 2.2 AA; responsive to tablet width.
11. Brand and design
Logo and variations, app icon, favicon, colour, typography (free fonts), Lucide icons (React Icons only for gaps), empty-state illustrations, video and slide templates, all as tokens and assets in design/. No emoji or placeholder icons. No generic AI-made look.
12. Non-functional targets (v1)
Area
Target
Text course generation
Under 20 min per course
One lesson video
Under 15 min render including narration
Cost
Measured per course and shown in UI; GCP minimised, under USD 500/month
Reliability
Failed steps retry without losing completed steps
Security
Allow-listed sign-in, role checks on every API call, Secret Manager, audit log, scans in CI
Backup
Daily database backup, storage versioning, restore tested before go-live
13. Release acceptance (v1)
1.  A designer completes the 7-input flow for each of the 3 games and gets a full course with at least one video per module.
2.  Everything is editable; scene, lesson and item regeneration works.
3.  Domain Reviewer approval works; export ZIP opens and plays correctly.
4.  Every model in use has a recorded commercial-use licence check.
5.  CI green; scans clean of criticals.
6.  Staging on GCP; production config verified; rollback tested; cost projection within budget.
7.  Docs describe what was actually built.
8.  PO signs off a written release report with evidence links.
14. Open questions for PO
1.  Languages after English (for example Hindi)?
2.  Expected courses per month?
3.  Named GG Life Domain Reviewers?
4.  Is a GCP project with billing and GPU quota available now?