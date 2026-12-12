# Project Workflow

[中文](README.md)

Keep long-running AI projects in local Markdown. You set the direction, review the proposed tickets and authorize the work. Agents return evidence and decisions for your review.

From this directory, with Python 3.10 or later, install for Codex with `python3 install.py`. For Claude Code add `--platform claude`, or use `--platform both`. Missing dependencies are installed with pip in a user directory. Reopen your client to discover the skills.

Open a session at your project root. Use the equivalent named skill in your client.

1. `$project-setup` — establish goals and project rules or adopt an existing project.
2. `$decision-session Help me decide what to do next.` Review the plan and explicitly approve ticket publication.
3. `$ticket-run Continue through the approved tickets in the specified series.` Specify the scope, resource limits and stop conditions. Publishing alone does not authorize execution.
4. `$decision-session Review the results and recommend decisions.` Repeat steps 3 and 4 as needed. Ask ticket-run to resume an interrupted run before starting another.

Use `$grilling Help me think through this idea.` anywhere, even without a project. Ask for project materials in your preferred language.

Goals live in `PROJECT.md`. Work, discussions and decisions live under `workflow/` and `wiki/`. Evidence goes under `results/`. Your project files remain readable after uninstalling. The client and model provider determine how model requests are handled.

See [operations](docs/usage.md) for upgrades, conflicts and uninstall options. Thanks to Matt Pocock for [Skills for Real Engineers](https://github.com/mattpocock/skills). [Credits](ACKNOWLEDGEMENTS.md) · [MIT](LICENSE).
