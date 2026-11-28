# Marketing skills for AI agents — vendored install

Installed: 2026-11-28
Source: https://github.com/coreyhaines31/marketingskills.git (default branch `main`)
Upstream README / license: MIT, Copyright (c) 2025 Corey Haines.

## What was installed

- **53 skill folders** from upstream `skills/` copied into this repo's `skills/`
  (existing 82 skills kept; no name collisions). Total: **135 skills**.
- Upstream `tools/` merged into this repo's `tools/` — its SKILL.md files link to
  `tools/REGISTRY.md`, `tools/SETUP.md`, `tools/integrations/*.md`,
  `tools/clis/*.js`, etc. Existing `tools/instagram-growth-os` was preserved.
- Upstream `scripts/` merged into this repo's `scripts/` (referenced by a few
  skills, e.g. `scripts/build_recipe.py`). Existing `kaam.sh`, `unlimited`,
  `push-with-workflows.sh`, etc. were preserved.
- `__pycache__/` and `*.pyc` excluded from the copy.

Live install: `skills/` → `~/.config/opencode/skill/`, support files →
`~/.config/opencode/tools/` and `~/.config/opencode/scripts/`. `setup.sh` step
[5/8] performs the same copies on a fresh server, so the skills survive a
rebuild. OpenCode discovers the skills from `~/.config/opencode/skill/`.

Skill families: ab-testing, ads/ad-creative, analytics/attribution,
SEO (seo-audit, ai-seo, programmatic-seo, schema, link-building,
site-architecture, aso), copy/content (copywriting, copy-editing, emails,
cold-email, social, sms, image, video), CRO (cro, signup, onboarding, popups,
paywalls), growth/retention (referrals, free-tools, lead-magnets,
churn-prevention, community-marketing, co-marketing, events), strategy
(marketing-plan, marketing-ideas, marketing-psychology, marketing-council,
marketing-loops, pricing, offers, launch, competitor-profiling, competitors,
reverse-engineer-marketing, directory-submissions, prospecting, public-relations,
influencer-marketing), and sales/revops (revops, sales-enablement).
`product-marketing` is the shared foundation skill the others read first (it
expects `.agents/product-marketing.md` in the user's project).

## Dependencies and cost

No new pip/npm/apt packages. The skills are Markdown prompts and their support
files are Markdown / stdlib JavaScript / Python. The core library is free under
MIT and works without accounts or API keys. Some *optional* integrations
documented under `tools/integrations/` (Ahrefs, Semrush, AIsa, Similarweb, etc.)
require the user's own credentials and may carry third-party costs; they do not
change the core skill recommendations (upstream README "Partners" section states
this explicitly).

## Upstream attribution

Built by Corey Haines (https://corey.co). Related paid offerings mentioned in the
upstream README are optional and not required for these skills: Conversion
Factory, Swipe Files, AI Marketing Training, Magister, Coding for Marketers.
Full license text: upstream `LICENSE` (also summarized in requirements.txt).
