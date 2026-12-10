# GG Life: public-information research

- Owner: ws:product. Accessed: **2026-12-10**. Source: gglife.app public pages only.
- Method: robots.txt and the Terms were read first and respected. The strictest group (`User-agent: *`) was followed, even though named AI crawlers are allowed everything. No login, no sign-up, no form submitted.
- **Facts** carry a source URL. **Inferences** are labelled. **Unknowns** are questions for the GG Life team. Many `/learn/…` pages render their catalogue client-side, so lesson lists there are **not verified**.

## 1. robots.txt and terms

- `https://gglife.app/robots.txt` allows `/` but disallows authenticated and internal paths, plus several public-looking pages:
  - account and app paths: `/app/`, `/login`, `/my-learning`, `/educator`
  - public-looking pages: `/pricing`, `/for-organizations`, `/pathway`, `/india`, `/how-it-works`, `/certifications`, `/news`, `/roadmap`, `/request-demo`, `/team-presentation`, `/esports-glossary`, `/api`, `/developers` and others
  - **None of these were fetched.** The contact form was read but not submitted.
- `https://gglife.app/terms` ("Last updated: December 2024") has no clause on scraping or automated access. It names the operator as "GG Life", "Address: Frisco, Texas", with no legal entity. It bars using GG Life for "any activity that breaches a game publisher's terms of service".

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
| "No subscription". "BGMI and Free Fire: India-only INR offers". | https://gglife.app/llms.txt |
| Event & Tournament Operations: about 2 h, 16 lessons, **$29**, certificate. "Practice planning, running and closing a fictional esports event through documented decisions." | https://gglife.app/learn/event-tournament-operations |
| Esports Educator: "5 courses, 19 assessed modules … and a 12-part Program Pack", separately priced | https://gglife.app/llms.txt |
| Free pathways: Lead Your First Esports Team; Play Better as a Squad; a Parent's Guide to Gaming, Online Communities & Digital Safety | https://gglife.app/llms.txt |
| Organisations: tournament staff training, educator preparation, cohort planning, with "human assessment of submitted work" | https://gglife.app/for-institutions |
| GG Fox free tools ("no sign-in required") | https://gglife.app/gg-fox |

### Games named
| Game | What is public | Source |
| --- | --- | --- |
| **BGMI** | "BGMI Rank-Up Path": rotations, engagements, end-game basics. About 5 h. "Free for adults 18+ living in India". "No rank guarantee." Advanced levels in development. Shows a trademark and non-affiliation notice naming KRAFTON, and says content is "original and grounded in publicly documented game mechanics". Hero images are captioned "Illustration". | https://gglife.app/bgmi |
| **Free Fire** | "Free Fire Rank-Up Path": Battle Royale cover and routes, Clash Squad economy and loadouts. About 5 h, free, India adults 18+. Shows a trademark and non-affiliation notice naming Garena. | https://gglife.app/free-fire |
| Fortnite, Minecraft BedWars | Quick Learns for US adults; Parent Hub | https://gglife.app/, https://gglife.app/for-parents |
| Roblox | "Roblox Creator", coming soon | https://gglife.app/ |
| **Valorant** | **Not named anywhere** in the fetched pages or the public JavaScript bundle | all pages above |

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
3. Lessons probably include narrated media with captions and quizzes: the pages mention "narration and caption accuracy" and "quiz quality". Exact formats are not verified.
4. BGMI and Free Fire pricing is inconsistent between sources: "Free" on the landing pages, "INR offers" in llms.txt.
5. Scale is early: each India pathway shows "18 learners enrolled".
6. Age statements conflict: 16+ for content, 18+ for accounts and India pathways, and "Youth Esports Development" in robots.txt.

## 4. Unknowns for the GG Life team
1. **Valorant** is in the PRD but nowhere on GG Life. Is it really a v1 game pack? (BLOCKERS Q-5)
2. Will ONEBE-generated courses be **paid**? This decides the publisher IP position ([GAME_IP_POLICY.md](GAME_IP_POLICY.md), BLOCKERS B-006).
3. Has GG Life or Fractal KX contacted KRAFTON, Garena or Riot, or signed any agreement with them?
4. Intended course format (narrated video, text and quizzes, interactive) and languages beyond English?
5. Legal entity and jurisdiction. Who sits on the "GG Life Curriculum Board", and how does external verification work?
6. Is there a brand book (logo, palette, fonts, GG Fox) that ONEBE's own brand should sit alongside?
7. Should ONEBE exports plug into GG Life's platform, Open Badges 3.0 credentials and framework mappings?
8. Age policy for game courses (16+ or 18+)? Will under-18 learners ever see ONEBE content?
9. What disclosure does GG Life want on AI-assisted courses?
10. Can GG Life share the robots-disallowed pages (pricing, organisations, India)?
