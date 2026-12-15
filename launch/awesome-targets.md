# Awesome list submission targets

All URLs were reachable (HTTP 200, GitHub slug or redirect target) on **2026-12-15**.
Re-check reachability and list rules on submission day. Do not open submissions
until the GitHub repository `lewisliu620/audio-agent-toolkit` is public and the
README badges render correctly.

## Submission mechanics (common to all)

1. Fork the list repository, add one entry in the correct category, keep the list's
   formatting and alphabetical ordering.
2. Open a pull request; describe what the project does and why it fits the list.
3. Some lists ask for an issue or form first; follow the specific guidance below.
4. Entry description must match reality: v0.1 Python + ffmpeg local toolkit, **not**
   a DAW, not a cloud service.

## Targets

| # | List | URL | Fit | Submission method |
| --- | --- | --- | --- | --- |
| 1 | Awesome FFmpeg (transitive-bullshit) | <https://github.com/transitive-bullshit/awesome-ffmpeg> | FFmpeg wrapper / CLI tooling under libraries or CLI section | Fork + pull request editing the README; match existing entry format |
| 2 | Awesome FFmpeg (awelist) | <https://github.com/awelist/awesome-ffmpeg> | Same topic, independent curation list | Follow its `CONTRIBUTING.md` (formatting, scope, category placement); fork + PR |
| 3 | Awesome Python (vinta) | <https://github.com/vinta/awesome-python> | Python CLI / audio-related utility | Read the list's `## Contributing` section; fork + PR, place in the appropriate Python tooling category |
| 4 | Awesome CLI Apps (agarrharr) | <https://github.com/agarrharr/awesome-cli-apps> | Command-line application | Fork + PR; match the table/category format used in the README |
| 5 | Awesome AI Agents (e2b-dev) | <https://github.com/e2b-dev/awesome-ai-agents> | Agent-facing local tool / CLI bridge | Open a pull request **or** use the list's submission form; keep alphabetical order and the correct category (per README guidance) |
| 6 | Awesome Selfhosted (awesome-selfhosted) | <https://github.com/awesome-selfhosted/awesome-selfhosted> | Local-first, self-hostable processing tool | Follow the list's Contributing section; license and tech tags required by its format |

## Notes and cautions

- Two FFmpeg lists (#1, #2) overlap; pick one first to avoid duplicate cross-posting friction.
- #5 (AI agents) fits only if the MCP/agent-bridge angle is real in the submitted
  version. If v0.1 ships CLI + HTTP only, describe it as an agent-callable local tool,
  not an agent framework.
- #6 (selfhosted) requires the project to run without a hosted service; the local
  web UI and CLI qualify, but state the ffmpeg system prerequisite in the entry.
- Check each list's excluded-license and duplicate rules before opening the PR.
- Star counts and adoption claims must not be added to the entry; describe scope only.
