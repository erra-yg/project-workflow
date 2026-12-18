# Project Workflow

[中文](README.md) · [Install](#0-install-and-get-started) · [Example](#1-a-round-of-work) · [Roles](#2-who-does-what) · [Budgets](#3-spending-time-and-quota-well) · [Releases](https://github.com/erra-yg/project-workflow/releases)

**An AI workflow for research, software development, and engineering projects that span many sessions.**

Three weeks into a project, I want as much freedom to choose a model for the next task as I had on day one.

That's harder than it sounds. By week three, a handful of conversations contain the reasons behind an interface, the experiments that went nowhere, and the assumptions we agreed to revisit. “It already knows the project” starts to carry a lot of weight when I pick a model.

I'd happily spend a good chunk of my reasoning budget working out why two experiments disagree. Once the method is settled, I can often use a cheaper model to implement it and run the next batch. And when it's time to reconsider the whole approach, I'd like a fresh pair of eyes on the evidence.

So I started keeping decisions and evidence in local files, choosing models by task, and agreeing up front on what result would settle each question. I keep a manager session open to coordinate the work, check results, and bring decisions back to me.

Project Workflow packages those habits into **five agent skills and a local Python CLI**. You can use one model in separate sessions, mix reasoning levels under one subscription, or work across providers. With dispatch configured, **the manager is usually the only session I talk to.**

## 0. Install and get started

### Ask your agent to install it

Give an agent with terminal and local file access this prompt.

```text
Read https://github.com/erra-yg/project-workflow and install Project Workflow.
Recommend a role assignment based on my clients, subscriptions, and model
preferences. Tell me which handoffs can run automatically and which need me.
Verify the skills and CLI without starting any project work.
```

### Install it yourself

Use Python 3.10 or later. This installs the skills for all three clients.

```sh
git clone https://github.com/erra-yg/project-workflow.git
cd project-workflow
python3 install.py --platform all
```

For a single client, substitute one of these commands for the last line.

| Client | Command |
|---|---|
| Codex | `python3 install.py --platform codex` |
| Claude Code | `python3 install.py --platform claude` |
| Gemini CLI | `python3 install.py --platform gemini` |

### Start a project

Open a fresh session in **your own project's root directory**. For a new or existing project, try this.

> Use `project-setup` to set up this project. Check existing instructions, goals, and work in progress. Agree on the scope of your authority with me.

Once the project is ready, give the manager a question to investigate.

> Use `project-loop` to manage this project. Review the evidence so far, recommend what to do next, and propose a budget. Wait for my approval.

The skills and internal guides are written in Chinese. You can request English reports and discussions. See the [English setup and operations guide](docs/usage.en.md) for installation, configuration, and recovery.

File handoffs work without a dispatcher. Automatic dispatch requires a compatible client and a [personal model profile](docs/usage.en.md#configure-dispatch). For Codex we recommend [claude2codex](https://github.com/Napoleoncqf/claude2codex), installed as `dispatch-codex`.

<details>
<summary>Instructions for an agent installing Project Workflow</summary>

Check Python, available clients, and existing skills. Preserve local edits. Ask which models the operator wants for management, analysis, execution, and review. Check availability and permission separately. For Codex, explain how the recommended adapter resumes specific sessions and passes work through files. Ask before adding it. Check the installed client's arguments and subscription limits, verify the CLI, skill discovery, and project version, and confirm authorization before dispatching real work.

</details>

## 1. A round of work

Imagine you're building a search tool for a local document collection. Keyword search works. Would semantic search be worth maintaining? This fictional example uses high automation. The numbers are illustrative. Lines in angle brackets summarize work happening in the background.

```text
Operator
  I have 100,000 documents. I keep losing papers when all I remember
  is the idea. Try semantic search. Watch what happens to exact names.

  <Manager checks the project record and commissions an analysis>
  <Decision Analyst investigates the implementation and evaluation options>
  <Manager checks the evidence>

Manager
  Let's score the two query types separately. The overall hit rate
  could hide a regression in one of them.

  S-I01  Build a benchmark and measure the baseline. Standard reasoning.
  S-I02  Build and test a hybrid prototype. Use a stronger model for
         design and a standard model for implementation.

  <Alternatives, acceptance criteria, and estimated usage>
  Two tickets, one at a time. Build one full experimental index.
  Leave the production index untouched. Reserve high reasoning
  for analysis and design.

Operator
  Approved. Go ahead.

  <Decision Analyst records the decision and drafts two tickets>
  <Manager checks dependencies, budget, and acceptance criteria>
  <S-I01 · Executor measures the baseline>
  <S-I02 · Designer delivers the plan. Manager checks it and hands it off>
  <S-I02 · A fresh session implements the plan, builds the index, and tests it>
  <A new Decision Analyst reviews the results. Manager checks raw data and usage>

Manager
  More searches succeed overall, but exact-name searches got worse.

  Target document in the top ten       Baseline     Hybrid
  Exact names                            96/100     88/100
  Descriptions of the content            61/100     82/100
  Total                                 157/200    170/200

  I'd keep the current default and investigate whether we can
  detect the query type and route each search automatically.
  <Evaluation data, usage, and proposed budget for the next round>

Operator
  I'll choose. Add a --semantic flag and skip the classifier.
```

Once the project was underway, you made one decision during the round. You approved the plan and budget. Your last message sets the direction for the next round and saves an entire investigation.

<details>
<summary>See the files and the second ticket</summary>

```text
PROJECT.md                          Goals, success criteria, and boundaries
wiki/                               Decisions and their rationale
workflow/PROJECT_RULES.md           Project rules and pinned version
workflow/discussions/search/        Proposals, drafts, and design notes
workflow/tickets/S/S-I02.md         Ticket and outcome
workflow/runs/                      Authorized scope for each run
workflow/usage/S-I02.json           Available usage records for this ticket
results/                            Reports and links to primary evidence
```

Here is the second draft. Replace the example model names from the [sample profile](core/models.example.yaml) with actual client identifiers.

```markdown
---
title: Implement and evaluate hybrid search
depends_on: [S-I01]
executor:
  mode: prewalk
  model: worker
  reasoning: medium
  analysis: {model: planner, reasoning: high}
  design: workflow/discussions/search/hybrid-plan.md
  requests: 180
---
## Acceptance criteria
1. Use the same corpus snapshot, queries, and target documents as S-I01.
2. Report top-ten hits by query type and save per-query changes for review.
3. Verify the production index is untouched. Record build time and peak memory.
```

The CLI assigns the ticket ID at publication. The executor writes the findings, limitations, and evidence locations in the ticket's `Outcome`.

</details>

## 2. Who does what

| Role | Responsibility |
|---|---|
| **You (Operator)** | Set direction, authorize resources, and decide which trade-offs and results you accept. |
| **Manager** | Talk to you, coordinate the work, check primary evidence, and make recommendations. |
| **Decision Analyst** | Investigate causes, compare options, interpret results across tickets, and draft the next set. |
| **Executor** | Handle one ticket or stage in a dedicated session. Design, implement, test, or run experiments and return evidence. |

A **ticket** describes a piece of work you can evaluate on its own. One model can fill several roles in separate sessions. The manager also checks whether the output of one ticket is suitable input for the next.

| Who handles each step? | High automation | Low automation |
|---|:---:|:---:|
| Review findings and approve direction and budget | **You** | **You** |
| Record decisions and draft tickets | AI | AI |
| Approve tasks, assignments, and acceptance criteria | AI | **You** |
| Dispatch work and handle handoffs | AI | AI |
| Check results, tally usage, and prepare recommendations | AI | AI |
| **Usual decision points per round** | **1** | **2** |

```mermaid
flowchart TD
    A["Analyst reviews results, Manager checks evidence"] --> B["You · Approve direction and budget"]
    B --> C["Analyst drafts tickets, Manager reviews them"]
    C -->|Low automation| D["You · Approve tickets and assignments"]
    C -->|High automation within scope| E["Manager dispatches each ticket"]
    D --> E
    E --> F["Executor delivers, Manager verifies"]
    F --> A
```

<sub>Diagram adapted from the [original project loop](https://github.com/erra-yg/project-workflow/blob/33626f7/README.en.md) using [GitHub's Mermaid example](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams).</sub>

The counts assume dispatch is configured and work stays within scope. I like to review individual tickets while exploring a new direction. Once the method and acceptance criteria are clear, I'm happy to approve a budget and let the manager proceed. You can switch modes at a decision point.

Prefer to pick sessions yourself? Ask the manager to write the brief to disk. Work in another window, then return and ask the manager to check the files. You can also alternate between `decision-session` and `ticket-run` directly.

## 3. Spending time and quota well

I budget **my attention**, **model quota**, and **compute time** separately. They trade off against each other. Spending more reasoning on experimental design can save days of compute. Asking one question about a requirement can eliminate the experiment altogether.

### Choosing a model

| What you have | How to use it |
|---|---|
| One model | Separate analysis, execution, and review into different sessions. Adjust reasoning effort where supported. |
| Several models on one plan | Reserve deeper reasoning for difficult choices. Use a lower-cost model for routine implementation and batch work. |
| Multiple subscriptions | Factor in model strengths, remaining allowance, reset times, and client capabilities. |

### When to use Prewalk

The hardest part of a task can be concentrated in the first few decisions. In the search example, the important choice was how to measure quality. Once the query set, breakdown, and acceptance criteria were fixed, another session could take it from there.

**Prewalk splits a single ticket into design and implementation sessions.** The designer records the method, interfaces, steps, checks, and stop conditions. The manager reviews the plan and hands it to a fresh session if the scope and authorization still hold. The owner and acceptance criteria stay with the ticket. You can authorize one clarification round or a final review by the designer.

| Work | My choice |
|---|---|
| Clear method, short task | Have a lower-cost model do it directly. |
| Hard reasoning, little implementation | Keep it in one strong session and save the handoff. |
| Hard design, lengthy implementation | Use Prewalk. |
| Each experiment may change the method | Keep the research session together. |
| Several independently useful results | Write separate tickets with explicit dependencies. |

### Long sessions and long jobs

The manager estimates requests separately from machine time. By default, an estimate above 150 requests prompts a review of splitting or handing off work. Keeping a ticket above 400 requires a written reason. Repeated context compaction, large inputs, or successive waits without output are reasons to reconsider the session.

For a long job, a local process can wait on its PID, reducing model calls to check progress. At the end of a round, the manager can review request counts by ticket, model, and stage, plus token totals and recorded compute and wait times. External timings need to be recorded. Built-in metering depends on readable local Codex logs. Missing data stays unknown. These figures cannot determine the actual charge against a shared subscription.

The [scale test](tests/scale.py) holds the ready task constant and adds either 0 or 1,000 completed tickets. The two queries returned identical output. That measures how much text the candidate list contributes. The full session still needs to read whatever evidence the task requires.

## 4. Why I let an agent work for hours

**Decide what would settle the question.** Each ticket has three to five criteria that matter to the outcome. Routine safeguards belong in automated tests. Finding the exact-name regression answered the search question. A well-supported negative finding can complete a research ticket.

**Get a separate review.** Each round starts a fresh analysis session. The manager checks the underlying evidence. For a major change of direction, the manager records an independent assessment of the facts and counterexamples before reading the analyst's recommendation. You get to see where they disagree.

**Enforce what the CLI can check.** It checks dependencies, ticket counts, parallelism, and approved model ceilings. During dispatch, a file lock outside the project restricts other sessions from changing scheduling state through the same tool. Prewalk compares the design's SHA-256 digest before implementation. File permissions, machine limits, and domain judgments need their own controls.

**Know when to stop.** Budget overruns, expanded scope, changes to acceptance criteria, irreversible actions, or material defects after two draft revisions come back to you. If quota runs out or a configured request limit trips, check the job state before resuming. Monitoring can lag. External jobs may still be running.

The manager session drives scheduling. After an interruption, the next session checks existing processes, queues, and outputs against the project record before starting more work.

## 5. When it earns its keep

Repeated experiments, handoffs, and independent review justify the setup. For a short prototype or a one-off script, I'd usually skip the management loop.

The CLI runs locally without a separate database or daemon. Dispatch depends on client support and your authorization. Locks coordinate processes sharing the same filesystem and locking conventions. Installing the skills verifies placement. Check dispatch, resume, and metering separately for each client.

## 6. Skills and documentation

| Skill | When to use it |
|---|---|
| [project-setup](skills/project-setup/SKILL.md) | Set up, inspect, or upgrade a project. |
| [project-loop](skills/project-loop/SKILL.md) | Manage rounds, dispatch work, and check results across tickets. |
| [decision-session](skills/decision-session/SKILL.md) | Review evidence, prepare decisions, and draft tickets. |
| [ticket-run](skills/ticket-run/SKILL.md) | Execute a ticket or stage, work through a series, or recover interrupted work. |
| [grilling](skills/grilling/SKILL.md) | Test an idea and its assumptions, even outside a project. |

[English operations guide](docs/usage.en.md) · [Sample configuration](core/models.example.yaml) · [Handoffs in Chinese](core/dispatch.md) · [CLI reference in Chinese](core/tool.md)

## 7. Version history

[Changelog](CHANGELOG.md) · [GitHub Releases](https://github.com/erra-yg/project-workflow/releases)

Each project pins its own version in `workflow/PROJECT_RULES.md`. You can migrate projects independently after installing an update.

## 8. Credits and license

Thanks to [Matt Pocock](https://github.com/mattpocock/skills) for sharing the engineering skills and practices that inspired this project, including the original `grilling` skill. See [acknowledgements](ACKNOWLEDGEMENTS.md) and the [MIT license](LICENSE).
