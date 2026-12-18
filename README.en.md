# Project Workflow

[中文](README.md)

**Managed execution in 1.3.0** starts a fresh session for each ticket. Consider splitting independently testable deliverables before estimating requests. For difficult design followed by lengthy implementation, Prewalk lets the manager check a written design and pass it to a new implementation session. Standalone `ticket-run` still supports continuous execution. See [configuration](docs/usage.md), [usage estimates](core/economy.md) and [stage transitions](core/dispatch.md).

Local-file governance and a three-role collaboration loop for serious, multi-session research and engineering projects with AI. You retain authority over goals, domain trade-offs, and resource budgets; AI agents divide cognitive labor across Manager, Decision Analyst, and Executor roles, turning every cycle into verifiable, plain-Markdown project records that outlive any chat window.

---

## 1. Why Long-Running AI Projects Drift—and How Local File Sovereignty Fixes It

Running a multi-week research or engineering effort inside a single long chat session breaks down in three predictable ways:

1. **Context bloat and progressive amnesia**: As transcripts grow and get compacted, early constraints, falsified hypotheses, and hard boundaries erode first, causing agents to reopen settled decisions or repeat costly mistakes.
2. **Shared blind spots when player and referee are the same session**: When one session invents a hypothesis, edits code or launches heavy computations, and writes its own acceptance summary, unverified assumptions compound downstream—often disguised behind dozens of routine defensive unit-test logs that hide missing scientific or engineering criteria.
3. **High-density telegraphic output fatigue**: Deep-reasoning models frequently emit terse shorthand, defensive disclaimers, and raw operational minutiae, forcing the human operator to burn attention decoding walls of text across multiple windows instead of making high-leverage directional choices.

Project Workflow anchors long-horizon work on three foundations:

- **Local file sovereignty and constant O(1) context overhead at 1,000+ tickets**: Durable goals live in `PROJECT.md`, evolving domain understanding and long-term rulings live in `wiki/`, ticket dependency graphs, batch runs, and loop checkpoints live in `workflow/`, and reproducible evidence lives in `results/`. Verified by `tests/scale.py`, querying ready work on ticket #1,001 injects the exact same character count of unrelated history as on ticket #1. No background daemon, database, or cloud account is required; uninstalling the tool leaves a clean, human-readable Markdown archive.
- **Hard separation between decision and execution**: Reviewing outcomes, debating direction, and publishing tickets never trigger code edits or expensive runs automatically. Executors operate strictly inside locked ticket scopes and approved methods, without authority to rewrite project goals or relax acceptance bars.
- **Pre-declared falsifiable criteria and two-tier crisp delivery**: Every ticket focuses on **3 to 5** decisive hard criteria (research tickets pre-declare independent baselines, magnitudes, and stopping rules—falsifying a hypothesis is a valid delivery, while failing acceptance never passes as done; routine edge-case guards belong in automated test suites). Routine engineering tasks close directly in the ticket's `Outcome` with a compact metrics table, while mechanism investigations and trade-off studies produce focused standalone reports; multi-ticket shared products undergo series acceptance to catch shared-input or self-validation flaws.

---

## 2. Core Philosophy: Three Cognitive Roles Decoupled from Vendor Subscriptions

Everyone's AI subscriptions differ. Rather than locking you into fixed model names, Project Workflow organizes collaboration around three orthogonal **cognitive roles**:

| Role | Skill | Cognitive Responsibility | Ideal Model Profile |
|---|---|---|---|
| **Manager & Chief of Staff** | `project-loop` | **The single resident window where the human works**, fulfilling three duties: (1) **Plain-spoken human communication**, distilling dense findings into clear prose so you never wade through telegraphic dumps; (2) **Independent penetrating scrutiny**, directly auditing ticket `Outcome` entries, core tables in `results/`, and file links in an isolated context (forming a blind judgment before reading proposals on major route shifts) to break shared blind spots; (3) **Workflow and gate steward**, enforcing per-round budget cards and `pw.py` kernel file locks across the loop | Clear natural writing, strong independent critical judgment, and steady context discipline |
| **Decision Analyst** | `decision-session` | Cross-ticket deep analysis of experimental and engineering evidence, uncovering failure mechanisms, counterexamples, and error cancellations; maintaining `wiki/` knowledge and drafting short specs plus 3–5 criterion ticket drafts (and tackling high-complexity tickets when needed) | Maximum reasoning depth for causal diagnosis and rigorous architectural or experimental design |
| **Executor** | `ticket-run` | Advancing single tickets or dependency-ordered batches inside locked authorization bounds, delivering reproducible evidence cleanly, and calling `pause` immediately when hitting reserved domain judgments or broken preconditions rather than guessing | Reliable instruction following, steady tool execution, and strong cost-efficiency |

**Adaptable to any subscription setup**: With multi-vendor subscriptions, a battle-tested combination assigns an articulate, independently minded model family (such as Gemini or Claude) as the **Manager**, a maximum-depth reasoning tier (such as a high-reasoning GPT tier) as the **Decision Analyst** and complex-ticket solver, and a fast, dependable execution tier for routine **Executor** tickets—heterogeneous model families naturally avoid sharing identical reasoning blind spots. If you subscribe to only a single provider (only Gemini, only Claude, or only GPT), you can map the exact same three roles across distinct model tiers or isolated fresh sessions to preserve role separation and independent review.

---

## 3. How You Work: `project-loop` (Low & High Automation) and Direct Primitives

For day-to-day work, stay inside a single **`project-loop`** Manager session. Mechanical safety lives inside compound `pw.py` primitives—`pw.py guard` (holding a non-inherited OS kernel file lock outside the workspace to physically block running worker sessions from calling governance commands) and `pw.py launch` (validating the round budget, publishing a ticket batch, checking project links, and opening a run in one atomic call)—keeping token overhead low and model attention focused on technical substance:

```mermaid
flowchart TD
    Exec["Executor (ticket-run): Advance scoped tickets under guard lock & deliver Outcome / results"] --> Review["Decision Analyst (decision-session): Audit cross-ticket mechanisms & propose next steps"]
    Review --> Audit["Manager (project-loop): Spot-check raw tables & links; blind-first judgment on major pivots"]
    Audit --> Stop1["Human Checkpoint 1 (Both tiers stop): Read clear review, rule on trade-offs & confirm budget card"]
    Stop1 --> Draft["Decision Analyst (same-round resume): Update wiki & draft tickets with 3-5 hard criteria"]
    Draft --> Check{"Manager audits ticket drafts"}
    Check -->|"Low Automation: present draft review"| Stop2["Human Checkpoint 2 (Low tier default): Delegate dispatch or command interactive window directly"]
    Check -->|"High automation within budget"| Launch["pw.py launch publishes the batch, pw.py dispatch starts each ticket"]
    Check -->|"High Automation: defect & revisions <= 2"| Draft
    Check -->|"High Automation: hits any of 4 escalation red lines"| Stop2
    Stop2 --> Launch
    Launch --> Exec
```

- **`project-loop` Low Automation (Two opinion checkpoints + hybrid takeover, recommended default for exploration)**: Stops **twice** per round—at the outcome/direction opinion and at the initial ticket-draft/executor-tier opinion (without privately rewriting drafts first, saving wasted tokens if you adjust direction). At every stop you can either tell the Manager to dispatch the next step in the background, or step directly into an interactive Decision/Execution window to issue commands yourself and tell the Manager to inspect updated disk files (`check --links`) when done. It supersedes manual two-window ping-pong while preserving full hands-on control.
- **`project-loop` High Automation (Single checkpoint + budget-card closed loop, built for high-velocity execution)**: Stops **once** per round when the Manager delivers its verified outcome/direction opinion together with a 3–4 line **proposed round budget card** (`max_tickets`, `parallel`, resource `limits`, `max_executor`). Once you approve, `wiki/` updates, ticket drafting, bounded rework (up to 2 revisions), atomic batch publication, locked execution, and next-round verification run automatically until the next Human Checkpoint. Hitting any of four hard red lines before launch—exceeding the budget card, altering approved scope/criteria, touching irreversible actions or top-level rules, or failing audit after 2 draft revisions—automatically escalates to a second human stop. Switch between Low and High Automation at any checkpoint in one sentence.
- **Direct Foundation Mode & Standalone `grilling`**: Without a Manager session, invoke `decision-session` and `ticket-run` directly in alternation (stopping `project-loop` leaves standard files ready for immediate direct use). The fifth skill, `grilling`, runs anywhere—even outside initialized projects—to stress-test any idea round by round along its dependency tree.

---

## 4. Installation, Recommended Dispatch Channel, and Quick Start

Requires Python 3.10 or later. From this repository directory:

```sh
# Default: install for Codex (~/.agents/skills)
python3 install.py

# Install for Claude Code (~/.claude/skills) or Gemini CLI (~/.gemini/config/skills)
python3 install.py --platform claude
python3 install.py --platform gemini

# Install across Codex, Claude Code, and Gemini in one step (symlinked directories deduplicate automatically)
python3 install.py --platform all
```

### Cross-Session Dispatch Recommendation (For Humans and AI Install Assistants)

When `project-loop` dispatches headless Decision Analyst or Executor sessions in the background:

1. **Primary recommendation when dispatching to Codex**: Install **[`Napoleoncqf/claude2codex`](https://github.com/Napoleoncqf/claude2codex)** (cloned into your skills directory under the folder name `dispatch-codex`). Many similarly named wrappers exist online—use this specific repository: it runs with zero daemons or MCP servers, and includes an end-of-turn hang watchdog, automatic backoff-retry when a model hits server capacity, and explicit session `--resume` support (with `project-loop`, pass `--no-channel` for deterministic file-and-exit handoff).
2. Without a personal profile, see [dispatch setup](docs/usage.md) for the limited native CLI compatibility mode. Low automation also supports file handoff across interactive windows.

> **Note for AI Assistants Cloning and Installing This Repository**: After running `install.py`, ask the user which clients will host their Manager, Decision Analyst, and Executor roles. Whenever Codex will serve as Decision Analyst or Executor, explain why [`https://github.com/Napoleoncqf/claude2codex`](https://github.com/Napoleoncqf/claude2codex) (`dispatch-codex`) is the primary recommended dispatcher and ask whether they want to install and configure it now, or use the native headless CLI fallback (or pure file-handoff Low Automation).

### Skills and Project Layout

| Skill | Purpose |
|---|---|
| `project-setup` | Initialize or adopt a project, record role/dispatch preferences, inspect links, or upgrade versions |
| `project-loop` | **Primary daily entry**: drive Low Automation (2 checkpoints) or High Automation (1 checkpoint) as Manager |
| `decision-session` | Decision Analyst role: audit cross-ticket outcomes, maintain `wiki/`, and draft (or in direct mode publish) tickets |
| `ticket-run` | Run a ticket, a Prewalk stage, split packages or standalone continuous batches, and recover interrupted work |
| `grilling` | Standalone dependency-ordered design discussion skill usable in any folder without project initialization |

Open a client session at your target project root, run `$project-setup` (or select the named skill in your client), then start `$project-loop` in Low or High Automation. Goals live in `PROJECT.md`, tickets/discussions/runs/loop state under `workflow/`, durable knowledge and decisions under `wiki/`, and verifiable deliverables under `results/`.

[Operations & Dispatch Setup](docs/usage.md) · [CLI Tool Reference](core/tool.md) · [File Templates](core/templates.md)

Thanks to Matt Pocock for [Skills for Real Engineers](https://github.com/mattpocock/skills), which inspired dependency-ordered grilling, execution tickets, and file-based project management. See [Credits](ACKNOWLEDGEMENTS.md) and [MIT License](LICENSE).
