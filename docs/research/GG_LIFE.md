# GG Life: public-information research

- Owner: ws:product. Accessed: **2026-12-10**. Source: gglife.app public pages only.
- Method: robots.txt and the Terms were read first and respected. The strictest group (`User-agent: *`) was followed, even though named AI crawlers are allowed everything. No login, no sign-up, no form submitted. The site renders in the browser, so page text was read from the rendered pages and from the public JavaScript files the site serves. Values that load at runtime (prices, lesson and learner counts) are marked "as displayed on 2026-12-10".
- **Facts** carry a source URL. **Inferences** are labelled. **Unknowns** are questions for the GG Life team. Many `/learn/…` pages render their catalogue client-side, so lesson lists there are **not verified**.

## 1. robots.txt and terms

- `https://gglife.app/robots.txt` allows `/` but disallows:
  - account and app paths: `/app/`, `/login`, `/my-learning`, `/educator`
  - paths it labels "Legacy / redirect-only paths (canonical lives at the destination)": `/pricing`, `/for-organizations`, `/pathway`, `/india`, `/how-it-works`, `/certifications`, `/news`, `/roadmap`, `/request-demo`, `/team-presentation`, `/esports-glossary`, `/api`, `/developers` and others
  - **None of these were fetched.** The contact form was read but not submitted.
- The canonical India catalogue, `/regions/india`, is allowed but was not fetched in this pass. The India facts below come from `/bgmi`, `/free-fire` and llms.txt.
- Conflict: `https://gglife.app/llms.txt` lists `/for-organizations` as a page, while robots.txt disallows it. We followed robots.txt.
- `https://gglife.app/terms` ("Last updated: December 2024") has no clause on scraping or automated access. It names the operator as "GG Life", "Address: Frisco, Texas", with no legal entity. It bars using GG Life content to promote "any activity that breaches a game publisher's terms of service".

## 2. Facts

### What GG Life is
| Fact | Source |
| --- | --- |
| Tagline "Build Esports Skills. Prove Them Anywhere." Footer: "Practice esports and gaming skills for play, family life, teaching and events." | https://gglife.app/ |
| "GG Life is not a tournament bracket platform, matchmaking service, or game publisher." | https://gglife.app/llms.txt |
| "GG Life is an education platform. No betting, wagering or real-money gaming. Rewards have no cash value. Content is for ages 16+. Full learner accounts require age 18+." | https://gglife.app/about (and site footer) |
| Founded 2024 "to build structured learning pathways for esports". In 2025 added a curriculum spine with framework mapping, guided journeys and verifiable credentials. | https://gglife.app/about |
| "Part of Fractal KX" (an esports venture studio). Footer: "Developed by NeoAistriq", "Powered by Fractal KX". The About page names a Founder & CTO. | https://gglife.app/about, footer, https://www.fractalkx.com |
| "GG Life reviews learning content before publication." | https://gglife.app/trust |

### Offerings and formats
| Fact | Source |
| --- | --- |
| Three formats: **Quick Learns** (about 5 min, free, ungraded, no credential), **Guides**, **Pathways** (multi-step) | https://gglife.app/llms.txt |
| Two credential classes: PLAY completion records and assessed WORK credentials. "Framework mapping is not government accreditation." | https://gglife.app/llms.txt |
| "No subscription". The pricing section says "BGMI and Free Fire: India-only INR offers", while another section of the same file says "BGMI and Free Fire are free India-only PLAY pathways". | https://gglife.app/llms.txt |
| Event & Tournament Operations: about 2 h, certificate. As displayed on 2026-12-10: 16 lessons, **$29**. "Practice planning, running and closing a fictional esports event through documented decisions." Described as "Text-first lessons with instructional diagrams and accessible text alternatives." | https://gglife.app/learn/event-tournament-operations (rendered page and its JavaScript) |
| Esports Educator: "5 courses, 19 assessed modules … and a 12-part Program Pack", separately priced | https://gglife.app/llms.txt |
| Free pathways: Play Better as a Squad ("a free six-lesson pathway") and a Parent's Guide to Gaming, Online Communities & Digital Safety (llms.txt). Lead Your First Esports Team (four practice-planning lessons, adults 18+ in India or the US) is listed in llms.txt and shown as free in site copy. | https://gglife.app/llms.txt, https://gglife.app/ |
| Organisations: tournament staff training, educator preparation, cohort planning, with "human assessment of submitted work" | https://gglife.app/for-institutions |
| GG Fox free tools ("no sign-in required") | https://gglife.app/gg-fox |

### Games named
| Game | What is public | Source |
| --- | --- | --- |
| **BGMI** | "BGMI Rank-Up Path": rotations, engagements, end-game basics. About 5 h. "Free for adults 18+ living in India". "No rank guarantee." Advanced levels in development. Shows a trademark and non-affiliation notice naming KRAFTON, and says content is "original and grounded in publicly documented game mechanics". Hero images are captioned "Illustration". | https://gglife.app/bgmi |
| **Free Fire** | "Free Fire Rank-Up Path": Battle Royale cover and routes, Clash Squad economy and loadouts. About 5 h, free, India adults 18+. Shows a trademark and non-affiliation notice naming Garena. | https://gglife.app/free-fire |
| Fortnite, Minecraft BedWars | Quick Learns for US adults; Parent Hub | https://gglife.app/, https://gglife.app/for-parents |
| Roblox | "Roblox Creator", coming soon | https://gglife.app/ |
| **Valorant** | **No public Valorant course, pathway or landing page was found.** The public JavaScript does name it: the request-access form's game picker offers "Valorant" (with BGMI, Free Fire, Minecraft Bedwars and "Other / not sure"), an internal authoring tool defines a "Valorant from game skeleton" course template, and the reader recognises "Valorant Champions Tour". So Valorant looks planned but unpublished (inference). | `/assets/RequestAccess-*.js`, `/assets/PathwayStudio-*.js`, `/assets/readerMarkdown-*.js` on gglife.app |

### Audience, regions, brand
| Fact | Source |
| --- | --- |
| Audiences: players and squads, parents, educators and coaches, event staff, creators, organisations | https://gglife.app/, https://gglife.app/about |
| Markets: United States, India, Canada (Quick Learns). BGMI and Free Fire are India-only. | https://gglife.app/llms.txt |
| Fonts declared: Inter, Literata, Orbitron. CSS tokens include a deep indigo-blue primary and a red-orange accent. Mascot: "GG Fox". | https://gglife.app/fonts/gglife-fonts.css, site CSS |
| Tone: direct, instructional, carefully hedged ("No rank guarantee.", "Mapping is not accreditation.") | site copy |

## 3. Inferences (not stated by GG Life)
1. The India BGMI and Free Fire pathways are the closest existing match to what ONEBE generates.
2. GG Life already follows a "descriptive name plus original illustration plus non-affiliation notice" approach. This matches ONEBE's no-extracted-assets rule.
3. Formats vary by product. Some US-edition courses state "Every module has narration and captions. Some carry video." The public pathway list describes BGMI Rank-Up as "Text-first with native instructional treatments and accessible diagrams where required", Free Fire Rank-Up as "Text-first with instructional visuals where they add learning value", and Event & Tournament Operations as "Text-first" too (`/assets/publicPathwayManifest-*.js`). Assessment ranges from "Course-final Checkpoints" (BGMI) to "Lesson-progress completion" (Free Fire). Quiz formats were not verified. ONEBE's narrated video per lesson (PRD §6) therefore goes further than GG Life's current India pathways.
4. BGMI and Free Fire pricing is unclear. llms.txt itself says both "free India-only PLAY pathways" and "India-only INR offers", and the landing pages say free for adults 18+ in India. Paid upgrades within a free pathway would reconcile them, but that is a guess.
5. Scale looks early: as displayed on 2026-12-10, each India pathway showed "18 learners enrolled" (a runtime value).
6. Age statements conflict: 16+ for content, 18+ for accounts and India pathways, and "Youth Esports Development" in robots.txt.

## 4. Unknowns for the GG Life team
1. **Valorant** is a v1 game pack in the PRD, and GG Life's public code suggests it is planned (request-access picker, authoring template), but nothing is published. Is it a v1 game pack for ONEBE, and what is its timing? (BLOCKERS Q-5)
2. Will ONEBE-generated courses be **paid**? This decides the publisher IP position ([GAME_IP_POLICY.md](GAME_IP_POLICY.md), BLOCKERS B-006).
3. Has GG Life or Fractal KX contacted KRAFTON, Garena or Riot, or signed any agreement with them?
4. Intended course format (narrated video, text and quizzes, interactive) and languages beyond English?
5. Legal entity and jurisdiction. Who sits on the "GG Life Curriculum Board", and how does external verification work?
6. Is there a brand book (logo, palette, fonts, GG Fox) that ONEBE's own brand should sit alongside?
7. Should ONEBE exports plug into GG Life's platform, Open Badges 3.0 credentials and framework mappings?
8. Age policy for game courses (16+ or 18+)? Will under-18 learners ever see ONEBE content?
9. What disclosure does GG Life want on AI-assisted courses?
10. robots.txt marks pricing, organisations and India as legacy redirect paths. Which pages hold the current pricing and organisation offers? llms.txt still lists `/for-organizations`.
