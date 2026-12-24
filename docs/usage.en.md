# Installation, dispatch, and recovery

[中文](usage.md) · [Home](../README.en.md) · [Configure dispatch](#configure-dispatch) · [Upgrade](#upgrade-an-existing-project) · [Recovery](#recover-interrupted-work)

Project Workflow runs locally with Python 3.10 or later. The skills, internal guides, generated headings, and some CLI messages are in Chinese. You can ask the manager to work with you in English. Keep command names, ticket IDs, and YAML keys unchanged.

## Install

Download a [release](https://github.com/erra-yg/project-workflow/releases) or clone the repository. Run the installer from the directory containing `install.py`.

```sh
python3 install.py --platform all
```

| Platform | Skill directory |
|---|---|
| `codex` (default) | `~/.agents/skills` |
| `claude` | `~/.claude/skills` |
| `gemini` | `~/.gemini/config/skills` |
| `both` | Codex and Claude Code |
| `all` | All three, resolving shared directories once |

The installer checks [dependencies](../requirements.txt) and uses pip in its own user directory if needed. Use `--offline` when the dependencies are already available. Existing local edits and conflicting skill names stop installation. Inspect them before using `--replace SKILL` for each approved replacement. Use `--reuse-grilling` to retain a compatible existing copy.

The installer prints the path to `pw.py`. The commands below use a POSIX shell. On Windows use the available Python 3 command and the printed path. The filesystem needs file locks and same-directory hard links. Start a new session and verify that the client can see the [five skills](../README.en.md#6-skills-and-documentation).

## Start or adopt a project

Open the directory where the project records belong. Ask `project-setup` to inspect the existing instructions and access boundaries, identify active work, and agree on goals, success criteria, and authorization. Keep any specialized engineering or research rules. The manager should merge existing entry files with your approval. The initializer refuses to replace differing files.

For an empty directory you can initialize explicitly. The examples below use a shell variable pointing to the installed CLI.

```sh
PW="$HOME/.local/share/project-workflow/pw.py"
python3 "$PW" init --platform all --goal "Evaluate local search" \
  --success "Compare both query groups" --boundary "Keep the production index intact"
python3 "$PW" check --links
python3 "$PW" list --ready
python3 "$PW" loop status
```

The project goal lives in `PROJECT.md`. The version and local rules live in `workflow/PROJECT_RULES.md`. Read the original ticket and any extra conditions before starting work. The ready list checks direct dependencies only.

## Configure dispatch

**Manual handoff works without an adapter.** In low automation, have the manager save the brief under `workflow/discussions/`. Open the desired client in the same project, give it that brief, and ask the manager to check the delivered files when it returns. You can also run `decision-session` and `ticket-run` directly.

For automatic dispatch, choose a compatible client that you are authorized to use. For Codex we recommend [claude2codex](https://github.com/Napoleoncqf/claude2codex), installed as `dispatch-codex`. Check the local version's options and session handling. The adapter is a separate installation.

1. Run `python3 "$PW" models --template` to view the [sample profile](../core/models.example.yaml).
2. Create or merge `~/.config/project-workflow/models.yaml`. If set, `XDG_CONFIG_HOME` replaces `~/.config`. Keep this file personal. Model identifiers and executable paths belong to your installation.
3. In `clients`, set an absolute executable path or one starting with `~/`. Each argument occupies its own list entry. The adapter must accept `-m`, `-e`, `-p`, and `--resume`, and report `SESSION=<id>` on standard error. The example uses `--no-channel` for file-based handoff.
4. In `models`, replace the sample names with identifiers your client accepts. List reasoning levels eligible for authorized dispatch under `auto`. Levels under `explicit` require a fresh approval reference via `--permit`. Leave both lists empty for a model you will select manually. In `roles`, update the matching `model@effort` preferences. A preference alone grants no permission.
5. Check the result before dispatching. A missing or stale quota reading means you need to check the provider separately.

```sh
python3 "$PW" models --role implementation --requests 180
python3 "$PW" models --quota
python3 "$PW" guide dispatch
```

### What the manager does

The manager drives the loop. Tell it the goal, automation level, allowed resources, and decisions reserved for you. In a routine high-automation round you approve the direction and budget. Low automation adds a review of the proposed tickets. Scope changes, unresolved defects, and other exceptions can require additional decisions.

| Operation | Manager's responsibility |
|---|---|
| `loop start --mode low` or `high` | Start a new loop after checking for existing runs and authorization. |
| `guard --role decision` | Start an independent reviewer with `--phase reviewing --model NAME --reasoning LEVEL --instruction TEXT`. Within that round, resume with the recorded session ID, model, and effort. |
| `loop approve` | Record actual approval, ticket and parallel limits, resources, and model ceilings. For example, `--max-executor worker@medium --max-analysis planner@high` uses sample names. Separate multiple entries with commas. Analysis inherits the execution ceiling if omitted. |
| `launch`, `claim`, `dispatch` | Publish the approved batch, claim tickets, and start separate sessions. Submit parallel ticket IDs together. The project governance lock stays held until the batch returns. |
| `advance`, `resolve` | Inspect the files before accepting a stage. A successful process exit alone cannot establish that the task passed. |

Without a model profile, `guard -- …` can wrap a native CLI in compatibility mode. The execution role is limited to a single-ticket run in `single` mode without model ceilings. See the [Chinese command examples](usage.md). Configured execution uses `dispatch`.

### Prewalk

Use the [example ticket](../README.en.md#1-a-round-of-work) when design is difficult and implementation is lengthy. Give each ticket its own Markdown design path. The manager checks the plan, records `advance ID accept --owner OWNER --evidence TEXT`, and dispatches the same ticket to a fresh implementation session. The CLI compares the plan digest before implementation. The manager can resume the designer for one clarification if authorized by `supplement: true`. Optional `review: true` returns the work to the designer. Use a separate session when independent review is required.

## Monitor usage

```sh
python3 "$PW" usage --run RUN_NAME --summary
python3 "$PW" usage --id S-I02 --detail
```

Replace identifiers with real ones. The summary groups recorded requests by model and stage and lists tickets with incomplete coverage. External job durations can be recorded using `advance ID measure` with the owner, evidence, and incremental `--compute-seconds` or `--wait-seconds`. These times may overlap.

The built-in meter supports `telemetry: codex` (`rollout-*.jsonl`) and `telemetry: agy` (`transcript.jsonl`, combining `input_tokens + cache_read_tokens` and tracking `CHECKPOINT` compactions). It cannot determine exact subscription charges. Estimated `requests` guide planning. Only use `request_limit` with explicit approval and a client that reports its session early, exposes usable telemetry, and responds to `PW_LIMIT_FILE`. Sampling and client shutdown take time.

From 1.3.1, `loop status` also reports read-only `manager_context` (automatically reading `CHECKPOINT` compactions and context size under `agy`) and whether `workflow/loop-handoff.md` exists, supporting voluntary manager-session rotation at natural stop points. Prewalk designs and handoff files include a short excluded-paths/pitfalls section, and `workflow/PROJECT_RULES.md` starts with a concise hard-redline summary (≤15 lines).

From 1.3.2, rounds package **2–4 related or complementary tickets per wave** by default (single-ticket exceptions must be justified or are sent back by the manager), keep `low` automation for human draft review after manager pre-cleanup (limiting checklists to 2–4 genuine trade-offs), skip redundant `reviewing` sub-sessions when wave results are clear, separate silent all-green background checks from critical human commentary (with optional concise `workflow/OPERATOR_VIEW.md`), define explicit red/green manager autonomy boundaries, and enforce Outcome-only closeout for engineering tickets with 1–2 screen concise reports for research tickets.

On Linux, after checking the identity of a running process, use `python3 "$PW" wait-job --pid PID --timeout SECONDS` in an environment where that process is visible. Exit 124 means the waiting period expired. Check the process before waiting again. Inspect the actual job result separately.

## Upgrade an existing project

Install the desired version alongside the previous one. Each project selects a release using the `version` field in `workflow/PROJECT_RULES.md`. Installing new skills alone leaves that selection intact. A missing release or different package under the same version requires attention.

1. Have `project-setup` compare the two versions, identify active writers, and record owners, dependencies, approval limits, pending decisions, and running jobs. Preserve recoverable copies. Pause new assignments affecting those files.
2. Rehearse on a separate copy. Keep original IDs, ticket paths, owners, run membership, models, and acceptance criteria. For 1.3.0, check claimed and paused tickets for missing `flow` records. A fresh claim initializes the field. Resuming preserves existing fields.
3. For an interrupted ordinary implementation, once the old session has stopped writing, the following is an example of the missing ticket metadata. Register an implementation session ID only after independent verification. Keep paused tickets paused until their conditions and authorization are satisfied.

   ```yaml
   flow:
     stage: implementation
     status: interrupted
     sessions: {}
   ```

4. With approval, switch the project's version and merge the reviewed metadata. Verify owners, ready tickets, pending work, and `check --links`. Check `loop status` on versions from 1.2.0 onward. Avoid recreating a run already in progress. Historical usage is not backfilled automatically.

## Recover interrupted work

Check `show ID`, the run file, `workflow/loop.md` if present, and the actual processes, queues, locks, and outputs. Exit 75 indicates exhausted quota and 76 indicates the request limit. Verify whether the active run is on hold and whether other jobs are still running. Obtain permission to resume. Use `continue` only for a held run and `resume` for a paused ticket with its original owner and run.

For an interrupted stage, use `advance ID retry` with the verified session or `advance ID handoff --handoff PATH` with a nonempty project-relative handoff file. Both require `--owner` and `--evidence`. Confirm the prior writer has stopped, then dispatch. Preserve external work that is still active.

## Uninstall and test

From the distribution directory, run `python3 install.py --uninstall --platform all`. Add `--keep-grilling` to retain the standalone discussion skill. The installer protects locally edited skills, restores saved originals where applicable, and retains project files, backups, and version copies.

To check the distribution offline, run the tests in temporary directories.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B tests/scale.py
```
