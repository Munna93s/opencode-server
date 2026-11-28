# Automotive skills — source & attribution

Installed: 2026-11-28
Pack: `automotive-skills` (10 skills)
Source: https://skilldb.dev/skills/automotive-skills
Pack docs: https://skilldb.dev/docs
Publisher: SkillDB (`dev_chad@skilldb.dev`)

## What was installed

Ten prompt-only Markdown skills, one folder each under `skills/`:

| Folder | Source page |
|--------|-------------|
| `car-audio-install` | https://skilldb.dev/skills/automotive-skills/car-audio-install |
| `car-buying-selling` | https://skilldb.dev/skills/automotive-skills/car-buying-selling |
| `car-detailing` | https://skilldb.dev/skills/automotive-skills/car-detailing |
| `car-mechanics` | https://skilldb.dev/skills/automotive-skills/car-mechanics |
| `car-modification` | https://skilldb.dev/skills/automotive-skills/car-modification |
| `classic-car-restoration` | https://skilldb.dev/skills/automotive-skills/classic-car-restoration |
| `electric-vehicle-tech` | https://skilldb.dev/skills/automotive-skills/electric-vehicle-tech |
| `motorcycle-riding` | https://skilldb.dev/skills/automotive-skills/motorcycle-riding |
| `motorsport-fundamentals` | https://skilldb.dev/skills/automotive-skills/motorsport-fundamentals |
| `off-road-driving` | https://skilldb.dev/skills/automotive-skills/off-road-driving |

## Adaptation notes

- SkillDB pages were read through the public web reader; the SkillDB API key,
  `npx skilldb` CLI and MCP server were **not** needed for this install.
- Skill bodies are the published Markdown verbatim. Each file got an OpenCode
  `SKILL.md` YAML frontmatter (`name`, `description`, `user-invokable`,
  `metadata.source` etc.) and a title heading so OpenCode discovers them.
- Descriptions were written locally with trigger phrases so `kaam.sh` and the
  model can route automotive questions to the right skill.
- No scripts, binaries or dependencies: no new pip/npm/apt packages.
- `setup.sh` step [5/8] restores the whole `skills/` tree into
  `~/.config/opencode/skill/`, which is how these become live on a fresh setup.
- No license file was published alongside these skills on the site; the
  `metadata.author` field records the publisher without asserting a license.
