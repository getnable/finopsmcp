# Changelog

All notable changes to finops-mcp (nable).

## Unreleased

Coding-agent budgets a team writes down, held at the agent's next call, and
coding-agent spend a person can carry into a paid workspace.

- **AI budgets in the org model.** A new fact kind, `ai_budget`, in
  `nable.org/budgets.yaml`: a monthly budget in list-price-equivalent US
  dollars (`monthly_usd`, above 0) for a `team` (with an optional
  `per_person_usd`, what each of its people may spend), a `person` (a new
  subject kind: an email or `github:LOGIN`, matched without regard to case)
  or the `org`. Validation names the field it refuses (`value.monthly_usd`,
  `value.per_person_usd`, `subject.kind`, `subject.id`). Only an `ai_budget`
  fact may be about a person, and `ai_budget` facts live in `budgets.yaml`
  alone, so 0.13.0, which reads its own eight files and warns about any other,
  ignores the file. `nable org set ai_budget --subject team:payments
  --monthly-usd 5000 --per-person-usd 400`, at a terminal or with `--as WHO`,
  writes a confirmed one; without either it is refused. `budgets.yaml` is one
  of the guard's own files wherever the org model is.
- **The guard holds an agent to them.** At every call the AI budget gate
  already sees (each Bash command and each MCP call in Claude Code; shell
  commands in Cursor and Codex), the guard compares this machine's
  month-to-date (UTC) coding-agent spend at list price with the person's
  budget, else their confirmed team's `per_person_usd`, and with the team's
  and the org's `monthly_usd`. Only a confirmed personal budget displaces the
  team's `per_person_usd`: beside a proposal both apply, and the stricter
  answers. Over one: ask, with `action_type: ai_budget`
  and a reason naming the budget's file and fact key, the figure, its price
  source (`llm_prices`, by provider and date) and that it is this machine
  only (a team's or the org's figure can only be under-counted, and it says
  so); deny under `FINOPS_GUARD_STOP_ON_BUDGET=1`, `on_budget_breach: deny`
  or `nable ai-budget`'s on_breach stop. Close (80%): a note, at most every 30
  minutes. A proposed budget, or one from a repo nobody trusted, only asks.
  The stricter of this and `ai-budget.json` answers. Only tokens of a model
  `llm_prices` has a cited row for are dollars; the rest are counted and said.
  An org model or a transcript that cannot be read is no opinion, as before.
  Without a `budgets.yaml` the org model is not read at all: a stat or three.
- **Whose budget.** `FINOPS_GUARD_PERSON`, else git's `user.email` for the
  agent's directory, read once with `git config --get user.email` and kept in
  `guard-person.json` beside the ledger until git's config files change. The
  guard asks before an agent runs `git config` to change `user.email` (set,
  `--add`, `--replace-all`, `--unset`, `unset`, `--remove-section user`,
  `--edit`), or to write `include.path` or an `includeIf.<condition>.path`
  (or remove or rename those sections), since an include can set it; reading
  any of it stays silent. The files git reads it from (the repo's
  `.git/config` and a worktree's, `~/.gitconfig`, the XDG `git/config`,
  `GIT_CONFIG_GLOBAL`, the system file) are among the guard's own files, so a
  shell command or a file tool that writes one asks. As a backstop, when git's
  email for a repo changes since the guard last read it, the next call asks
  once (`action_type: ai_budget_change`), naming both, and the earlier email's
  budgets still apply for the rest of that UTC month. `nable guard doctor`
  says whose budgets apply and this month's figure (`ai_budgets` in `--json`,
  with `earlier_this_month`).
- **Coding-agent usage in `nable cloud connect`.** A new payload record kind,
  `agent_usage`: one line per (install id, UTC day, developer, agent, model,
  project) for the closed UTC days of the last 28 (fewer when Claude Code's
  `cleanupPeriodDays` is lower than 30: an older day could be read short, and
  the dry run says where the window stops and why), keys sorted, no spaces:
  `agent` (`claude_code`, `codex`, `cursor`), `basis` (`list_price`), `day`,
  `developer`, `kind`, `model` (as the agent logged it), `price_source` (the
  `llm_prices` row), `project` (the repo's identity only when the org model
  holds a repo_path fact for it, else `unmapped`), `source` (32 hex, made once
  per install), `tokens` (`cache_read`, `cache_write`, `input`, `output`),
  `unpriced_tokens`, `usd` (priced tokens only, at most 6 places, rounded up)
  and `v`. The developer is the sender: `--as WHO`, else at a terminal git's
  `user.email`, then `$USER`; with neither the records are left out, and
  `--no-agent-usage` leaves them out on purpose. The dry run shows the count,
  the days, the developer, the agents, the models, the projects named, the
  tokens, and the USD with its basis and price source, and the confirm code
  covers every record. No prompt, file content, path, host name or machine id
  is in a record: a model logged as a path is sent as `unknown`, and a repo
  whose identity is not a plain name (a directory name with a tab in it) as
  `unmapped`. Cursor counts only when its Admin API read is scoped to one
  person (`CURSOR_ADMIN_USER_EMAIL`), and only for the days that read covers
  (from the day before this month); the dry run names the days it leaves out
  as not read. A send goes whole each time, a day's records always in one
  batch (the box replaces, for each install, developer, day and agent sent,
  the records it holds, so a project the org model maps now replaces the old
  record), and is refused before anything leaves when the box's status does
  not list `agent_usage` among what it accepts. A day too large for one
  request leaves the usage out, said.
- `llm_prices.ModelPrice.cost_exact` (exact decimal) and `citation()`.
- **A team budget holds on the team's whole figure.** `nable cloud status`
  also reads the box's month to date for one person when the box's status
  lists `standing` in a new `reads` field (otherwise it says the box does not
  offer it yet, and asks nothing): `POST /api/free-tool/standing` with exactly
  `{"person": P}` and the bound analyst key. P is `--as WHO` (new on
  `status`), else `FINOPS_GUARD_PERSON`, else git's `user.email`, as the guard
  resolves whose budget it is, and only when it is an email or `github:LOGIN`
  of at most 320 characters (otherwise nothing is asked, and the value is not
  repeated). The answer is kept beside the ledger as `cloud-standing.json`
  (0600): the box, the workspace reference the answer names
  (`workspace_ref`: on a pooled box every workspace sits behind one URL, so
  the URL cannot say whose figures they are), when it was fetched, the UTC
  month, the person, the figures as decimal strings and each team's coverage.
  The key is never in it. An answer that names no workspace is not kept. It
  is kept only where the guard would use it: about the guard's own person,
  and from the box and workspace this machine last sent to (or any, before
  its first send); `--as` someone else, or another workspace's key, shows
  the standing and leaves the guard's file as it was. `status` prints the
  person's, each of their teams' and the org's month to date, the box's
  budget standing, and per team how many of its people sent, the latest day
  and the oldest last day; `--json` adds `standing`. A refused or unreadable
  answer exits 1, names who was asked, and keeps the last file; a standing
  the workspace's plan does not include (403 `not_on_plan` or
  `plan_required`) is said as that and exits 0.
- **The guard takes the larger figure, never the sum.** For each org model
  budget that applies on this machine (the person's, a team's
  `per_person_usd` and `monthly_usd`, the org's), the figure compared is the
  larger of this machine's UTC month to date and the box's. A sum would count
  this machine twice once it has sent its usage. The box's figure counts at
  any age for this UTC month, this person and the box and workspace this
  machine last sent to (`cloud-box.json`, written by `nable cloud connect
  --send` with the workspace reference the box's status gave; a box that
  named none binds no workspace, and no standing counts until the next
  send), or any box while it has sent to none. The reason names both
  figures, how far the box's own records for that figure run (the person's
  last day, a team's people who sent and their latest and oldest last days),
  the box's as-of time (its newest receipt from anyone in the workspace) and
  age, and which, the larger, was compared; the ledger line adds
  `budget_figure` (`compared`, this machine's `machine_usd` and
  `box_figure_read`), and neither it nor the reason the ledger keeps carries
  the box's figure, host or times: the ledger goes to whichever workspace
  this machine sends it to (`decision` and `action_type` are unchanged).
  `FINOPS_GUARD_STOP_ON_BUDGET=1` and `on_budget_breach: deny` deny on the
  box's figure too. Only the local `budgets.yaml` sets a threshold: the box's
  budgets are shown, never compared. No file, last month's, another person's
  or box's, a malformed one or one over 64 KiB: this machine's figure alone,
  and `nable guard doctor` says why (`ai_budgets.box_standing`). The gate
  reads the file and never opens a connection. `cloud-standing.json` and
  `cloud-box.json` are among the guard's own files.
- **The month to date, priced once.** With an org model budget, the guard
  priced every response of the month on every shell and MCP call: about
  370 ms a call over 40,000 responses. A month cache in the data dir (0600,
  `ai-budget-month.json`, `ai-budget-month.total.json` and one file per
  transcript under `ai-budget-month/`) keeps each transcript's responses
  priced, keyed by its path, size, mtime and inode, the UTC month and the
  `llm_prices` table. Over unchanged transcripts a call prices nothing; a
  transcript that only grew has its new lines priced and nothing else; any
  other change, a new month or another price table makes it again. Measured
  on a synthetic month of 40,000 responses in 400 transcripts: about 4 ms a
  call unchanged, about 25 ms after one transcript grew. The figure is the one pricing every
  response gives; a response two transcripts hold counts once, the larger
  copy, so a copy rewritten lower in either does not lower the month. A
  transcript that cannot be read is left out of that call's figure and said,
  and nothing about it is kept, so the next call reads it again: a failed
  read is never kept as $0. `FINOPS_DATA_DIR` written with a `~` (as a
  `settings.json` env entry gives it) is expanded, so the cache, `ai-budget.json`
  and `cursor-usage.json` sit where the guard protects them. The transcripts
  themselves are not among the guard's own files, and `nable guard doctor`
  says so. The cache files and `ai-budget-tally/` are among
  the guard's own files. Codex and Cursor responses are read each call and
  priced once each. `ai-budget.json`'s own spend cap still prices per call.
- **`nable cloud connect --delete-org-file NAME`** (repeatable; NAME one of
  the org model's file names, anything else exit 2 without the name echoed)
  adds `{"file": NAME, "kind": "org_file_delete", "v": 1}` lines ahead of the
  org model, so the dry run shows them and the confirm code covers them. A
  delete and the org model after it always travel in one request: a file this
  machine also carries applies after its delete, even when the workspace held
  that text before and replaced it. A box whose status does not list
  `org_file_delete` among what it accepts is refused before anything is sent.
  The box's per-file answer (applied, unchanged, stale with when it was
  replaced, deleted) is printed, and `status` lists each file's sha256, bytes,
  upload time and key when the box gives them.
- Tests: the guard's glob test no longer reads the machine's own `/tmp`; it
  passes with a temp dir of 5,000 entries and with an empty one, and a glob
  past the guard's listing limit asking is asserted on its own.
- **Purchase authority, written down.** A new fact kind, `authority`, in
  `nable.org/authority.yaml`: per purchase kind a paid workspace's reservation
  agent buys (an `action_class` subject, `rds_ri`, `elasticache_ri` or
  `database_savings_plan`, a subject kind only authority facts may use), its
  `rung` (`off`, `recommend` or `approve_each`; `rung: off` written without
  quotes, which YAML reads as false, is off), `max_commitment_usd_per_plan`
  (optional, finite, 0 or more), `approvers` (`email:` entries only, required
  at `approve_each`) and `expires` (a date, required at `approve_each`, after
  and at most 366 days after the entry's `confirmed_at`, else its
  `proposed_at`). Each refusal names its field (`subject.id`, `value.rung`,
  `value.approvers`, `value.max_commitment_usd_per_plan`, `value.expires`).
  `nable org set authority --class C --rung R [--max-commitment-usd N]
  [--approver email:X]... [--expires DATE]`, at a terminal or with `--as WHO`,
  writes a confirmed entry; without either it is refused. No adapter, pack or
  agent proposal may write one, `nable org init` never makes the file, and
  authority facts live in `authority.yaml` alone, which holds nothing else.
- **The strictest entry answers.** `OrgModel.authority(today=...)` gives per
  kind the strictest of every live entry, a proposal included (each can only
  narrow): the lowest rung, the smallest bound, the approvers every entry
  names (none in common reads as nobody may approve) and the earliest expiry,
  with the keys behind it. A rejected or superseded entry counts for nothing;
  an entry from its `expires` date (UTC) holds its kind at recommend. A
  refused entry is never only a warning: one whose kind can be read holds
  that kind at recommend, and one whose kind cannot, or a file that cannot be
  read, holds every kind there; each is listed with its file, entry and
  field. `nable org authority [--json]` shows it all, and `nable org status`
  has an Authority line. A rejection never turns an entry into a refusal (its
  dates are not held to it); a confirmation that would put an entry's expiry
  out of range is refused, naming `value.expires`.
- **A typo in `authority.yaml` can only stop approvals.** A value field an
  authority entry does not name (`max_commitment_usd` for
  `max_commitment_usd_per_plan`, say) is refused, naming `value.<key>`, and
  holds its kind at recommend, where other fact kinds keep unknown fields: a
  misspelt bound was kept and ignored. A mapping that holds a key twice
  (`rung: "off"` then `rung: approve_each`) makes the file unreadable, where
  YAML keeps the last value in silence. An approver must be plain ASCII, as
  lowercasing KELVIN SIGN gives `k`, another mailbox. An entry dated (its
  `confirmed_at`, else `proposed_at`) more than a day after today holds its
  kind at recommend until that date, so a year of authority cannot start
  years ahead. The org model's parse cache moves to version 3, so a parse
  made before is not reused.
- **`authority.yaml` is one of the guard's own files** in a repo's
  `nable.org/`, the data dir's org model and `FINOPS_ORG_DIR`, named on its
  own: a write, move, truncation or deletion by an agent asks, by Claude
  Code's file tools and by shell (through a glob and a redirect too), and the
  reason names it. `nable guard doctor` says so (`authority` in `--json`,
  with how many entries were refused).
- **A git command that rewrites the org model's files asks.** `git merge`,
  `pull`, `rebase`, `cherry-pick`, `revert`, `am`, `apply` (not `--check`,
  `--stat`, `--numstat` or `--summary`) and `reset --hard` (or `--merge`,
  `--keep`), and the `patch` program, change files named in a commit or a
  patch the guard does not read: each now asks whenever the repo holds one of
  the guard's own org files (`nable.org/`, or `nable.org/authority.yaml`'s
  directory). In a repo with no org model they never ask. A branch switch
  is judged by what it would change (below).
- **`nable cloud connect` never sends an `authority.yaml` wider than this
  machine shows.** `nable org authority` answers with the strictest entry
  across every layer the org model reads (a repo's `nable.org/` and the data
  dir's model under it); cloud connect sends one directory. When the
  `authority.yaml` it would send answers wider for any purchase kind (a kind
  not named, a higher rung, and at approve_each a larger bound or none, an
  approver not named here, or a later expiry), it is left out of the payload,
  in the dry run and so in what leaves, with the reason naming the stricter
  file and `--org-dir`. The workspace keeps what it holds. A send says when
  the workspace held an `authority.yaml` (or its delete) instead of applying
  it, because it would widen purchase authority there: a workspace admin with
  the purchase grant confirms it on `/rds-ri`.
- **`nable cloud connect` sends `authority.yaml` only to a box that says it
  takes it.** A box whose status does not list `org_file:authority.yaml` in
  `accepts` would refuse the batch whole, so the send is refused before a
  byte leaves, naming `--without-org-file authority.yaml`; so is a
  `--delete-org-file authority.yaml`. `--without-org-file NAME` (repeatable,
  any org model file, a name that is not one a usage error that does not
  repeat it) leaves that file out: the dry run names it (`org_files_left_out`
  in `--json`), and the confirm code covers the bytes without it.
- **`FINOPS_DATA_DIR`, read in one place.** `finops._datadir.env_data_dir`
  is the one reader, and every module that kept a file in the data dir asks
  it with its own default: a leading `~` expands, and a relative value is
  refused, as is a value with whitespace before or after it (a shell splits
  `$FINOPS_DATA_DIR/guard-off` on it, so stripping it would protect the
  directory a command then writes unasked), so the default is used
  everywhere, the guard protects the directory nable actually writes, a
  command says so once on stderr, the guard hook never fails over it, and
  `nable guard doctor` names the value and the directory used (`data_dir` in
  `--json`).
- An org model file holding a date YAML cannot construct (`2027-02-30`) is
  now "not readable as YAML", named with its fix, instead of an error out of
  every command that reads the model.
- Asking before an agent writes the coding agents' transcripts (D118) is not
  built in this release, and SECURITY.md and `nable guard doctor` keep saying
  so.
- Tests: the org model tests read no date at import (a fixture freezes it,
  so a run whose clock crosses midnight passes), and the onboarding tests
  make their files under pytest's `tmp_path`, leaving nothing in the system
  temp dir.
- **Your workspace's effective rate beside list price (D146 to D148).** A
  paid workspace's status answer may carry a `rates` block: per EC2, RDS and
  ElastiCache usage type and region, the workspace's own on-demand factor
  (what its bill paid, net of private pricing, against the public on-demand
  price of the same line items), a blended factor, the share of that usage
  that ran on commitments, the window and its as_of. `nable cloud status` and
  `nable cloud connect --send` keep it as `cloud-rates.json` beside the
  ledger (0600) only when it comes from the box and the workspace this
  machine last sent to, and otherwise show it and say why; a block that is
  not the shape this version reads is refused whole (`finops.cloud_rates`;
  `rates_kept` in `cloud status --json`). An ask, deny or warning on an EC2
  `run-instances`, an RDS `create-db-instance`, an ElastiCache
  `create-cache-cluster` or a saved Terraform plan holding those resources
  then says what it is "at your effective rate", with the factor, its window
  and as_of, and that the ask is judged at list price. Nothing is judged at
  it: the decision, the rule, thresholds, the velocity cap and budgets read
  the list figure exactly as before, and where a price book prices the SKU
  the book's figure stands and no effective rate is applied. A rate that is
  missing, more than 45 days past its as_of, another workspace's or box's, or
  not held for that usage type and region says "Priced at list price" and
  why. The region is the one the command names (`--region`, or an inline
  `AWS_REGION=` or `AWS_DEFAULT_REGION=`), the one its list price is figured
  in; a command that names none is priced at us-east-1's list price while
  the AWS CLI may launch it elsewhere (the environment's region, `--profile`),
  so no rate is matched and it says so. Nothing on the priced path reads the
  AWS CLI's config file. In a saved plan each resource takes the region of
  the provider it is made through (`provider = aws.west`), a constant only;
  a variable, or a provider naming no region, matches no rate.
  `cloud-rates.json` is one of the guard's own files. The guard reads it with
  no connection, and only on a priced call.
- **The ledger says what it priced (contract 2).** A verdict line on a priced
  launch carries `priced` (product code, region, usage type, quantity, unit,
  the hours a month priced over, and the hourly rate one unit was priced at;
  a list for a plan of several), `price_basis` (`effective` or `list`) and,
  at an effective rate, `effective` (that monthly figure, the factor, the
  blended factor, as_of, window and the workspace reference). `monthly_usd`
  and `total_usd` stay the figures the guard judged. Every field is new and
  optional, and `nable guard verify-log` and every reader read the lines as
  before.
- **The post hook names what an approved priced create made (D149).** Its
  `ran` line records `created`: the EC2 instance ids, RDS and ElastiCache
  ARNs, and terraform `[id=...]` values in those forms that the tool printed
  (Claude Code's tool_response, Cursor's output, Copilot's toolResult), at
  most 20, raw, of the kinds the ask priced, so a paid workspace can find
  them on its bill at day 30. Nothing is recorded for a deny, a decline or an
  unpriced call. The post hook still never imports the guard. `nable cloud
  connect`'s dry run counts the lines that name such ids, and the ids.
- **An ElastiCache `create-cache-cluster` is priced and can ask.** Its nodes
  at the ElastiCache table's node-hour rate for the engine (or the org's
  price book rate), so a large cluster now asks at the threshold like any
  other launch, where before it passed unpriced.
- **A git branch switch that rewrites the org model's files asks (D157).**
  `git checkout BRANCH` or `COMMIT` and `git switch [--detach] REF` compare
  the org directory's tree at HEAD and at the target, read from the repo's
  own objects (loose, and packed with OFS and REF deltas), refs and
  packed-refs, in a worktree too, in process and under the guard's meter: no
  subprocess and no network (`finops.guard_git`). A different tree asks,
  naming the files; the same tree with no local changes under it stays
  silent; a branch made at HEAD (`checkout -b`, `switch -c`, `--detach`)
  stays silent. When it cannot tell (an unresolvable ref, a missing object, a
  spent meter, a repo that replaces objects with refs/replace or grafts) it
  asks whenever the repo holds org files, as the rewrites above do. A switch
  that is not forced to the same org tree stays silent, since git carries
  local changes over; a forced one (`-f`, `--force`, `--discard-changes`,
  or paths read with `--pathspec-from-file`) asks when the files on disk
  differ from the target's, read by content, so moving HEAD first with
  `git update-ref` or `git reset --soft` does not hide it. Short options
  are read one letter at a time (`-qb NAME`, `-fq`). A switch, checkout,
  restore or stash through another git directory, index, object store or
  work tree (`--git-dir`, `--work-tree`, `--namespace`, `GIT_DIR`,
  `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `-c core.worktree`) asks wherever that
  work tree holds org files, as does `read-tree -u`, `checkout-index` of
  all files (or one under the org directory), `bisect` when it checks a
  commit out, `sparse-checkout`, `submodule update`, `merge-file`,
  `merge-index`, `mergetool` and `filter-branch`. An alias (from `-c
  alias.NAME=...` or the git config files the guard reads) is judged as
  what it runs; a shell alias, one the guard cannot read (a config with an
  include), and a command git does not ship (git-lfs, git-flow) ask
  wherever the repo holds org files. Every git file is read without
  waiting, so a FIFO in place of one is "could not tell", never a hook that
  runs out of time. `nable guard doctor` no longer lists the branch switch
  as a gap, and names what git runs for you (a hook, a filter, a merge
  driver) as one.
- **Each box figure dated by its own as_of.** The box's standing sends an
  as_of on each figure (the person's, each team's and the org's: the latest
  receipt among the records in it). The guard's reason, the figure's age and
  `nable guard doctor` now use the compared figure's own as_of, and the
  answer's top-level as_of only for a box that sends none.
- **RDS and ElastiCache at their region's listed rates.** An RDS instance
  (a shell command, or an `aws_db_instance` in a saved plan) is shown at the
  RDS table's rate for its region, Multi-AZ included, and an ElastiCache node
  (`create-cache-cluster`, or an `aws_elasticache_cluster` in a saved plan) at
  a new committed table, `price_data/elasticache_on_demand.json`: Redis,
  Memcached and Valkey current-generation node-hour rates for the same 16
  regions as the RDS table, built by `scripts/build_elasticache_price_tables.py`
  from AWS's public Price List offer files (version 20261014221139, read
  2026-10-22). Each region's own rate is shown and recorded, and the figure
  the guard judges is never below us-east-1's: in a region that lists the
  resource for less, the ask is judged at us-east-1's figure and the reason
  says the region's own rate beside it, so no ask that 0.13.0 raised goes
  away. A saved plan's basis names the regions its resources are priced in.
  The tables are read without waiting, from the package, at most 16 MiB.
- **An effective figure only on an exact list price.** The workspace's
  effective rate applies only to a SKU whose list price is that region's
  exact rate (an RDS or ElastiCache table row, or EC2 in us-east-1). An EC2
  SKU priced at nable's floor for another region says "Priced at list price"
  and why ("nable holds REGION's EC2 floor (the us-east-1 rate xF), not that
  region's listed rate"); in a line of several SKUs only the exact ones are
  priced at the workspace's rate. The effective figure is the exact list
  times the factor, rounded up to the cent, never below it.
- **Several SKUs, each with its path and planned name (contract 2).** Every
  priced SKU in a ledger line now carries `path`: `cli` for a shell command,
  `terraform` for a saved plan. An `aws_db_instance` or an
  `aws_elasticache_cluster` that a saved plan creates (a create, never a
  replace) carries `identifier`, the name the plan gives it, when the plan
  knows it and it is in AWS's form; one from an `identifier_prefix`, or
  computed at apply, carries none. A paid workspace finds it on its bill by
  that name at day 30: matched by name, believed until seen on a real bill.
  Older lines (a single `priced`, or a list without `path`) read as before in
  `nable guard verify-log` and every reader. `nable estimate PLANFILE` reads
  a plan file without waiting and refuses one that is not a regular file
  ("pipe a plan to `finops estimate -` instead").
- **`nable cloud connect` counts the planned names.** The dry run says how
  many ledger lines name a planned identifier, and how many identifiers, beside
  the created ids, and that a name is matched by name, believed until seen on
  a real bill. What a send posts is byte for byte the payload the dry run
  showed.
- **The guard's reads never wait (D171).** Every file the guard and its post
  hook read is opened without waiting and read only when it is a regular
  file (`guard_paths.open_regular` and `read_regular`): the org model's files
  and its git metadata, packs and their index, the ledger and its anchor,
  `cloud-rates.json`, the box standing, `budgets.yaml` and the budget
  summary, `nable.policy.yaml`, approvals, the AI budget tally and
  transcripts, price data, adapter configs and settings, and the guard's own
  reads. A FIFO or a device in place of any of them is reported as not read,
  never as zero, and the hook returns inside its budget.
  `tests/test_guard_reads_ratchet.py` walks the static import closure of
  `finops.guard` and `finops.guard_outcome` (function-level imports included)
  and fails on a read that could wait or a write not on its allow-list with
  its reason. The AI budget gate's Codex rollout and Cursor cache readers,
  the background refresh's state and the vault's machine id and key file
  read through `guard_paths` too, so the ratchet lists no read as not yet
  converted; a FIFO in place of a Codex rollout is not read, never waited on.
- **Authority for classes that move no money.** authority.yaml now governs
  `tag`, `ticket` and `offhours_schedule`, with the rungs off, recommend,
  approve_each and, for these classes only, `bounded`: no ask within a bound
  a person wrote (tag keys, tickets a UTC day and repositories, environments,
  resources a call), an ask outside it. A purchase kind at bounded is refused
  naming `value.rung`. Only a confirmed entry in a trusted org model holds
  bounded; a proposal, an expired, refused or unreadable entry holds the
  class at approve_each. `nable org set authority --class tag --rung bounded
  --tag-key team ...`, `nable org authority` and `nable org status` show
  them. `nable guard reverse [HASH] [--why]` records that a call in a class
  was undone. On a machine that sends to a paid workspace, the workspace's
  standing (`authority-standing.json`, from the bound box and workspace
  only) can only narrow: a class the workspace demoted after a reversal asks
  until an admin lifts it. Release 0.13.0 reads an entry for one of these
  classes as unknown and holds every purchase kind at recommend, so upgrade
  every machine before writing one. See `docs/AUTHORITY-CLASSES.md`.
- **The guard asks the authority ladder.** After its own verdict, the guard
  consults `finops.guard_authority.ladder_verdict` for shell commands and MCP
  calls. The stricter of the two answers: the ladder never softens a verdict
  or removes an ask, the guard's figures, rule and estimate stand, and when
  both ask the ladder's sentence is added. The line carries
  `authority_class`, `rung` and `within_bound`, and `authority`: what the
  call acted on (op, resources, tag keys, repository, schedules, group,
  environments), the class's rung in the file, its bound and why a call was
  outside it, redacted like the command and at most 4,096 characters (past
  that only its single values stay, with `trimmed`), without the approvers.
  A call the guard would pass in silence that the ladder places in a class is
  recorded as an allow line with its tool_use_id, also when no file names
  the class (rung `none`), and those lines are what the ticket bound counts. A ladder that raises changes no decision and is
  recorded as `authority_trouble`. `nable guard doctor` reports the ladder's
  classes (`authority_classes` in `--json`). `nable cloud status` and
  `connect --send` keep the box's authority block through
  `finops.authority_standing` and print what it says.
- **The ladder reads a class call however it is written.** A call inside a
  loop, a conditional, a subshell, a group, a function, a case branch or
  `eval` is in its class, as are `gh issue new`, `glab issue new` and
  `gh issue -R OWNER/NAME create`. `aws scheduler create-schedule` or
  `update-schedule` whose target is in a file, at a URL, in a variable or in
  `--cli-input-json` is in `offhours_schedule` with its resources unread. A
  command too long or too odd to split into words is matched by scans that
  are linear in its length: a padded command with a hint word in it used to
  take the ladder 34 s, past the hook's timeout, which fails open.
- **Where a ticket goes.** A `gh` or `glab` ticket that names no `-R` goes
  where the CLI would put it: `GH_REPO` (on the command or in the
  environment), the remote `gh repo set-default` marked, or the repository's
  one remote, with git's `insteadOf` rewrites applied. Several remotes and no
  default, a `cd`, a git command or a variable it reads changed earlier in
  the command, or an include in the repository's config leave the repository
  unread, so a bound that names repositories asks. The line records the
  repository judged at every rung, and `tickets`, how many the command
  opens.
- **max_per_day counts tickets.** Two tickets in one command count as two,
  and a command that would pass the day's bound asks. A day whose ledger is
  more than the guard reads at once (`guard_ledger.recent` now says when its
  window did not fit) is not counted, so the bound asks, never counts low.
- **A scheduled scale-up is a capacity change.** `aws autoscaling
  put-scheduled-update-group-action` (and its batch form) that sets a
  desired, minimum or maximum capacity above zero, or one the guard cannot
  read, is judged as the same change made now (`asg-scheduled-capacity`,
  infra_apply) and is never in `offhours_schedule`. A schedule to zero stays
  in the class.
- **A class call through an MCP server.** An AWS or shell MCP server's call
  is judged on the ladder as the shell command it amounts to, so tag and
  off-hours rungs hold there too.
- **The account an off-hours stop runs in.** The org model's subjects read
  `AWS_PROFILE` and `AWS_DEFAULT_PROFILE` set in the command, and the
  environment's when the command names no profile. At bounded, every account
  the stop runs in (the default profile's when none is named) must map to a
  confirmed environment; keys or another AWS config file in the environment
  or the command, or a profile that maps to no account, leave it outside the
  bound.
- **Each command is priced in its own region.** A command of a chained line
  is priced and recorded in the region it names itself, or the one an
  earlier `export AWS_REGION=` set; a `--region` on another command of the
  line is not where it runs. When the guard cannot pair a line's commands
  with what was written, it names no region for them.
- **An older parse of authority.yaml is read again.** The org model's parse
  cache moves to version 4, so a parse a machine kept while it ran a release
  that refused these classes (and so held every purchase kind at recommend)
  is not reused for an unchanged file. A refused entry's warning now says
  what it holds at which rung: a purchase kind at recommend, a class that
  moves no money at approve_each, and for a class it cannot read, both.
- **Every report says nable.** The weekly email digest was headed "FinOps
  MCP" and the weekly Slack insight named no product at all. Every report,
  digest and alert nable sends now starts with the name and ends with one
  footer line, `Generated by nable · getnable.com`. One module,
  `finops/notifications/brand.py`, holds the name, the site and the footer
  for Slack, Teams, email and HTML. Slack headers read `nable · Weekly Cost
  Intelligence · <period>`, `nable · FinOps Daily · <date>`, `nable · Cost
  Anomaly · <severity>`, `nable · AWS credit alert` and `nable · AI spend
  alert`; Teams cards the same. The weekly email subject is `nable weekly:
  $12,340 tracked spend, <period>`, and a report subscription's summary line,
  which is its Slack notification, its email subject and its Teams post,
  starts `nable · <report name>`. Report emails go out from `nable
  <address>`; a `FINOPS_SMTP_FROM` that already has a display name is left as
  it is. The Slack and Teams senders add the footer to any message built
  without it, and Slack notification lines that lack the name get `nable: `
  in front. The HTML export's page title is `nable · <title>`. The footer
  links getnable.com (two of them pointed at the GitHub repo). No image is
  fetched, so an air-gapped install renders the same. Numbers, findings and
  layout are unchanged. CSV exports stay data only.
- **Coverage says how far from the target, and which answers close it.**
  `nable org status` and the `get_org_coverage` tool already reported the
  share of the last 30 days of spend with a confirmed owner. They now add the
  path to the 80% target: the fewest open questions, most dollars first, whose
  answers get there, each with the command a person runs and the share once it
  is answered ("55.0% of spend has a confirmed owner. 1 answer takes it to
  80.0%, past the 80% target."). `org.path_to_target()` prices a question by
  reading coverage again with its facts confirmed, in memory, so a yes that
  moves no spend is not a step; nothing is written. The spend is read once
  and shared, and at most 3 x max_steps questions are tried, so the cost does
  not grow with the number of open proposals. With no cost history it says
  the spend was not read and projects nothing.
- **The org model's format is published.** `docs/ORG-MODEL.md` is the spec
  for a `nable.org/` directory (files, the fact envelope, values by kind, and
  the rules a reader must follow: only confirmed is the org's word, only a
  person confirms, precedence, untrusted directories), and
  `docs/org-model.schema.json` is its JSON Schema, draft 2020-12.
  `nable org schema` prints it. The schema is generated from the model's own
  constants (`finops.org.schema`, which imports nothing but the model), and
  tests hold the published file equal to the generated one, pass every kind
  of fact nable writes through it, and check that what the loader refuses it
  refuses too.
- **The nightly anomaly check reads history once.** It asked for each
  series' baseline separately: one query for every service, account and
  region that billed yesterday, so an estate with 3,000 series made 3,000
  round trips to the database each night. It now reads the eight-week window
  once and hands every series its own rows. The number of queries no longer
  grows with the size of the estate. What is flagged is unchanged.
- **Billing timing is no longer read as a cost change.** `explain_cost_change`
  and `explain_recent_cost_drivers` compare two rolling windows, and a charge
  that posts on a schedule (support, a subscription, a commitment's recurring
  fee) can land twice in one and once in the other. With flat usage that was
  reported as a rise of one full fee and as "pure cost inflation". Both tools
  now read the daily series (stored snapshots per service, else the
  connector's daily totals), find charges that repeat weekly, biweekly or
  monthly, and restate each window with the charge spread over the days it
  covers (`billing_timing`, `cost_change.accrual_basis`,
  `net_change_run_rate_usd`). Verdict, signals and unit economics are computed
  on that basis; the as-billed figures stay. Only a charge seen to repeat is
  restated: one large day is listed under `isolated_charges` and left in.
  With no daily series the change is reported as billed and the cause is not
  asserted.
- **An estimate no longer stands in for the bill once the bill can answer.** A
  change verified before CUR had a week of settled data is priced at the
  effective rate or list price and labelled. Nothing re-read those rows, so
  the estimate stayed as the verified figure for good. `verify_savings` now
  re-prices every verified row not yet measured on the bill
  (`remeasure_estimated`, reported under `remeasured`), a measured $0
  included. A deleted resource, absent from the bill after the change, is
  measured at $0 when the bill covers that window; it used to fall back to an
  estimate every time. The after window stops at 30 days. The HTML report,
  the dashboard and the Slack and Teams digests print the bill-measured
  figure under "verified" and show confirmed changes priced by estimate
  separately.
- **`explain_cost_change` answers without business metrics.** With none on
  file its whole answer was "No business metrics on file." It now returns
  what `explain_recent_cost_drivers` returns for the same window (the net
  change, the services that rose and fell, billing timing), with
  `business_context.available: false` and what recording metrics with
  `set_business_metrics()` would add. With metrics on file the answer is
  unchanged.
- **Shared costs and roll-ups.** `tag_rules.yaml` takes two new sections.
  `shared_costs` names pools (matched on team, service, account, provider or
  environment) and how each is spread over teams: in proportion to direct
  cost, evenly, or by fixed weights. `hierarchy` rolls teams up into levels
  you name (domain, zone, business unit). `get_costs_by_team` returns the
  result under `allocation`, with the pool every shared dollar came from. It
  reconciles to the input total, and a pool that cannot be placed is reported
  with its amount, never dropped. See docs/COST-ATTRIBUTION.md.
- **The plugin's guard reads a settings hook whole before standing aside.**
  With the nable plugin installed, its hook leaves a tool call to a hook
  `nable guard install` wrote in a Claude Code settings file, so each call is
  judged once. It now does so only for a command that is, word for word, one
  install writes (the `finops` program or the pinned `uvx` form, with the
  `; exit 0` wrapper), and no longer for a command that merely names the
  guard. A project's `.claude/settings.json` and `settings.local.json` arrive
  with the repository, so they count only when the entry has the shape install
  writes, its program is not a file inside the project, and a `uvx` form is
  pinned to the running release. Your own user settings file is taken as
  written. Anything else and the plugin's guard judges the call itself. A
  project install whose `finops` lives in a virtualenv inside the project is
  therefore judged by both hooks (one prompt, two ledger records) until it is
  reinstalled with `nable guard install --global`.
- **`slice_costs` by date is a time series for AWS.** Grouped by `date`, AWS
  spend came back as one row per service dated 1970-01-01. The AWS connector
  wrote each record's period with a UTC offset the FOCUS translator could not
  read, and the fetch never asked Cost Explorer for days. With `date` in
  `dimensions`, `slice_costs` now reads AWS at daily granularity (still one
  Cost Explorer query per account) and each record carries its own day; with
  `granularity="MONTHLY"` each record carries its own month. The translator
  reads any ISO 8601 timestamp, offset or fractional seconds included. A
  provider that reports one figure for the whole window still lands under a
  single date, and the answer now says so in `time_series_note` and names it.
  Slices without `date` fetch exactly as before.
- **`estimate_change_cost` and `check_action_policy` read a plan however the
  client sends it.** `terraform_plan_json` is taken as the JSON text, as the
  object itself (some clients parse a JSON-looking string before sending it,
  and the call was refused with "Input should be a valid string"), or as the
  text encoded a second time (which answered "'str' object has no attribute
  'get'"). JSON that is not a plan object is refused by name: the error says
  `terraform_plan_json` must be the object from `terraform show -json` and
  what it got instead.
- **`slice_costs` names a field the source does not report.** Grouped by
  `RegionId` or `ResourceId`, the default AWS read (per service) answered one
  "(none)" row holding the whole total, which reads as a breakdown. The answer
  now carries `dimension_notes`: which provider has no such field, that the
  "(none)" row is the total (or, beside a provider that has it, that provider's
  spend), and for AWS that `via="cur"` reads it from the Cost and Usage Report.
  A filter or exclusion on a missing field is named the same way.
- **`end_date` is exclusive, and the answer says so.** `slice_costs` and
  `get_cost_summary` read `[start_date, end_date)`. The descriptions now say
  it, and `period` carries `end_exclusive: true` and `last_day`, the last day
  covered. `slice_costs` refuses a window with no days and gives the end date
  for a single day, as `get_cost_summary` does. The CUR path (`via="cur"`)
  read through the end of `end_date`, one day more than the default path for
  the same dates; it now reads the same window and no longer scans the month
  after the last day.
- **AWS `ServiceCategory` reads short keywords as whole words.** The category
  of a service outside the fixed table was guessed by substring, so "ai"
  matched "Elastic Container Service" and "Simple Email Service" and both were
  filed under AI and Machine Learning; "ml", "db", "rds", "ecs", "eks", "ebs",
  "efs" and "vpc" matched the same way. Those are now whole words (a product
  code such as `AmazonRDS` still reads as its name, and a name ending in DB is
  a database). Container and Kubernetes services are Compute; Elastic File
  System is Storage; Virtual Private Cloud and Elastic Load Balancing are
  Networking. A slice filtered to `ServiceCategory` "AI and Machine Learning"
  no longer includes a container or an email service.
- **A budget's run rate divides by the days that have cost data.**
  `run_rate_monthly` was spend divided by the calendar days gone by, so a bill
  that trails the calendar (the normal case: a day or two) or a gap in local
  history read as less spend, and `estimate_change_cost` judged a change
  against that lower figure. It is now spend over the days of the period that
  have cost rows, scaled to the whole period. Each budget in
  `check_budget_status` and `nable budget ci-gate --json` carries
  `run_rate_basis`, `days_with_cost_data`, `days_elapsed` and `spend_through`
  (the newest day with cost data), and the budget in an `estimate_change_cost`
  answer carries the basis and a `run_rate_note`. An invoice is one lump on one
  date and is not counted as a day of spend; a budget with nothing else to
  read keeps the calendar basis and says so.
- **A policy block says what is permitted.** `check_action_policy` asked about
  a type it does not know ("scale_up", "deploy") answered `block` with no
  list, which read as the launch being forbidden. An allowlist block now
  carries `allowed_action_types` and a `hint`: an unknown type is named as
  unknown, the permitted types are listed, and a change being created or
  applied is pointed to `infra_apply` or `terraform_apply` (only when the
  policy permits them). Every answer carries `policy_in_force` (the allowlist,
  `max_auto_monthly_usd`, `escalate_one_way_doors`, `on_budget_breach`), and
  an answer with a cost check carries `cost_note`: `gate` is the answer to
  report, `cost.verdict` is the budget check alone. The description's example
  for `action_type` now matches the types the gate knows. No verdict changes.

## 0.13.0 (2026-10-18)

The free on-ramp to commitments: see what an account has committed to and
when it ends, have the guard ask before an agent buys one (an EC2 Capacity
Reservation with a commitment duration among them), and price RDS in sixteen
regions, Multi-AZ included, from cited Price List rows.

- **`nable commitments status`.** The RDS, EC2, ElastiCache, Redshift,
  OpenSearch and MemoryDB reservations in each region (found the way `nable
  scan` finds them, or `--regions`) and every Savings Plan, every page, with
  class or type, count, engine or product, offering type, term, start, end,
  days left, state, and the fixed and recurring charges as AWS reports them.
  RDS, ElastiCache, Redshift, OpenSearch and MemoryDB report no end date;
  theirs is the start plus the term, and says so.
  - Redshift is read with DescribeReservedNodes (paged by Marker), MemoryDB
    with DescribeReservedNodes (by NextToken), and OpenSearch once, with the
    opensearch API's DescribeReservedInstances, its NextToken followed by
    hand (botocore has no paginator for it). That call lists reservations
    bought through either OpenSearch API, so a legacy Elasticsearch
    reservation is not counted twice. A Redshift node in pending-payment or
    exchanging is still held, and counts as live for `--fail-within`.
  - Free reads only by default. A read that failed is listed as not read,
    per service and region, with its reason (denied, throttled, expired and
    so on), never as a zero or "none found". Where botocore's endpoint list
    names no Redshift, OpenSearch or MemoryDB endpoint in a region (MemoryDB
    is in 19 of the 34 regions the bundled botocore lists EC2 in), that
    service is not called there: it is listed under `not_offered`, and is
    neither a failed read nor a zero.
  - "Matched now" compares each active RDS, EC2 and ElastiCache reservation
    with what is running this minute (free describes of DB instances, EC2
    instances and cache clusters, only where an active reservation is).
    Reservations of one kind share what runs, size flexibility is not
    counted, and it is never called billed utilization. For Redshift,
    OpenSearch and MemoryDB it reads "not compared". Savings Plans say billed
    utilization needs Cost Explorer and that an account sees only its own
    plans.
  - `--spend` reads billed utilization from Cost Explorer
    (GetReservationUtilization by subscription,
    GetSavingsPlansUtilizationDetails), at most five pages a query, and
    prints what it can cost on stderr before the first request ($0.01 each).
  - `--dry-run` lists every call and IAM action without reading credentials.
    `--json` is one document on stdout, a failure included.
  - Exit codes: 0 every read succeeded, 5 some failed, 4 every commitment
    read was denied (the Redshift, OpenSearch and MemoryDB ones included), 3
    credentials expired, 6 no credentials. With `--fail-within DAYS`: 1 a
    commitment that was read ends within DAYS (this wins), 2 a commitment
    read failed (cannot check), else 0. A service not offered in a region
    changes none of them.
  - The IAM templates gain an OptionalCommitments statement
    (`IncludeCommitments`) of seven Describe actions:
    rds:DescribeReservedDBInstances, ec2:DescribeReservedInstances,
    elasticache:DescribeReservedCacheNodes, savingsplans:DescribeSavingsPlans,
    redshift:DescribeReservedNodes, es:DescribeReservedInstances (OpenSearch's
    call, under IAM's es prefix) and memorydb:DescribeReservedNodes.
    cloudformation/readonly-key.json is regenerated; the published copy is
    updated when it is next published.
  - `examples/github-actions/commitments-status.yml` runs `nable commitments
    status --json --fail-within 30` every Monday through `uvx --from
    finops-mcp==0.13.0`, with a read-only role assumed through GitHub OIDC (no
    stored key), keeps the JSON as an artifact for 90 days, and fails on exit
    1 or 2. scripts/check_release.py reads each recipe's install as a release
    carrier, and scripts/bump_version.py moves it.
- **The guard asks before these AWS commitment purchases.** Each CLI
  operation below is pinned to its operation in botocore's service model, and
  asks through `nable guard check`, the hook, and the MCP call_aws and use_aws
  paths, with AWS global options (`--profile`, `--region`) before or after the
  service name:
  - Savings Plans `create-savings-plan`.
  - EC2 `purchase-reserved-instances-offering`, `purchase-host-reservation`,
    `purchase-scheduled-instances`, `purchase-capacity-block`,
    `purchase-capacity-block-extension`,
    `accept-reserved-instances-exchange-quote`, and
    `create-capacity-reservation` with `--commitment-duration` (below).
  - RDS `purchase-reserved-db-instances-offering`; ElastiCache
    `purchase-reserved-cache-nodes-offering`; MemoryDB
    `purchase-reserved-nodes-offering`; Redshift
    `purchase-reserved-node-offering` and `accept-reserved-node-exchange`;
    Redshift Serverless `create-reservation`; OpenSearch
    `purchase-reserved-instance-offering`; Elasticsearch (`es`)
    `purchase-reserved-elasticsearch-instance-offering`.
  - SageMaker `create-training-plan` and `extend-training-plan`; Bedrock
    `create-provisioned-model-throughput` with `--commitment-duration`
    (without one it is hourly and does not ask); MediaLive, MediaConnect and
    Device Farm `purchase-offering`; Outposts `create-order`; Glacier
    `purchase-provisioned-capacity`.
  - Each of those through Python (a heuristic, like the one for deletes): a
    `-c` one-liner, combined flags ending in `c`, code on stdin from a
    heredoc or a pipe, a boto3 client by the operation's method name, and a
    botocore client's `_make_api_call` by its API name; for the two with a
    term, with the term's parameter anywhere in the code, a dict built
    before the call included. The AWS CLI run as `python -m awscli` is read
    as `aws`, and an aws command whose service or operation is a variable or
    a substitution asks, since the guard cannot read what it runs. So does
    one whose service or operation xargs, parallel or find's -exec fills in
    (`... | xargs -I{} aws ec2 {} ...`, the -I string in its place, `find
    ... -exec aws ec2 {} ...`, or `... | xargs aws rds` with nothing after
    the service), and a Capacity Reservation or Bedrock Provisioned
    Throughput they hand words the guard never sees, which may be its term.
    `xargs grep aws` and `xargs -I{} aws s3 cp {} .` say nothing.
  - These come from one table (`COMMITMENT_PURCHASES` in guard.py), which
    also drives the commitment floor, `nable guard reconcile` and the
    commitments-bounds pack's rule. A purchase added to it without a test
    case, a CloudTrail event source or a pack match fails the tests.
  - A Terraform, OpenTofu or Terragrunt apply, or a `pulumi up`, that creates
    `aws_rds_reserved_instance`, `aws_elasticache_reserved_cache_node` or
    `aws_ec2_capacity_block_reservation` (or the Pulumi `rds.ReservedInstance`,
    `elasticache.ReservedCacheNode` and `ec2.CapacityBlockReservation`)
    asks: from a saved plan's creates, or else from the configuration the
    apply reads (the root module, its local modules and `.terraform/modules`;
    every module below a Terragrunt directory; a Pulumi project's own source,
    its dependencies left out). A configuration too large to read asks.
  - A dry run excuses a purchase only when the shell hands the CLI
    `--dry-run` as an argument of its own: not in a comment, not inside
    another option's quoted value, and in use_aws only from `DryRun: true`.
    The pricer holds to the same rule: `aws ec2 run-instances
    --instance-type p5.48xlarge --count 8 # --dry-run` read as a launch and
    was then left unpriced as a dry run, so it passed with no figure and no
    ask; it is priced, and asks. A dry run excuses only the command it is
    in: a real one in a subshell, a group or a substitution elsewhere in the
    line (`(aws ec2 describe-instances --dry-run); aws ec2 run-instances ...
    # --dry-run`) excuses no other, whether a launch, a Capacity Reservation
    or a fleet.
  - An MCP shell tool that takes the program in `command` and argv in
    `args`, `argv` or `arguments` is judged as the joined command line.
  - Never weaker than an ask: no policy (escalate_one_way_doors off, a high
    max_auto_monthly_usd, purchase_commitment on the allowed-actions list),
    pack, learned threshold or one-time approval turns a commitment purchase
    into an allow, in the policy gate and in the guard's final verdict. A
    pack's deny still denies. In Codex CLI, Gemini CLI and Cline the deny
    says it is never approved out of band, and no approval id is offered.
    The policy gate's reason now says buying a commitment "commits money for
    a term", not that it "cannot be cancelled".
  - A figure only where the command carries one (a Savings Plan's
    `--commitment`, an EC2 `--limit-price`) or a cited rate prices it (a
    Capacity Reservation, below). Otherwise the ask says the offering id
    fixes the price, which the guard cannot look up offline, shows no
    figure, and names the count the command buys where it gives one
    (`--db-instance-count`, `--cache-node-count`, `--node-count`,
    `--instance-count`).
  - Every one of those purchases is a dangerous action for a read-only key
    (`rds:Purchase`, `ec2:Purchase`, `savingsplans:Create`,
    `elasticache:Purchase`, `memorydb:Purchase`, `redshift:Purchase`,
    `es:Purchase`, `ec2:CreateCapacityReservation` and the rest by name), and
    `nable setup aws --check-scope` asks the IAM simulator about one action
    for each. A key that cannot call the simulator is checked by the probes
    that need none, an EC2 Reserved Instance purchase and a one-instance
    Capacity Reservation among them, each as a dry run; whatever those
    cannot reach is listed as not read, never as denied or allowed, and the
    key is reported as not proven (exit 1), not as correctly scoped.
  - Not covered, so an agent's use of them is not asked about as a
    commitment purchase: `aws ec2 modify-capacity-reservation` (it can raise
    a reservation's count, and the guard does not read the reservation it
    changes); Terraform `aws_ec2_capacity_reservation` and Pulumi
    `ec2.CapacityReservation` (judged as any apply is); a Python script
    file's contents (`python3 buy.py`); `python3 -W` or `-X` with a separate
    value before `-c` (`python3 -W ignore -c "..."`); `eval` of a string the
    command builds; a variable in a global-option position (`aws --$OPT x rds
    purchase-reserved-db-instances-offering ...`); a Terraform registry module
    before `terraform init` has downloaded it into `.terraform/modules`; and
    a Terragrunt saved plan.
- **EC2 Capacity Reservations.** `aws ec2 create-capacity-reservation`, and
  the same through use_aws, call_aws, the hook and Python:
  - With a commitment duration (`--commitment-duration`, `CommitmentDuration`
    in use_aws, in Python or inline in `--cli-input-json`) it is a
    commitment purchase under the floor above. It is priced at count x the
    cited on-demand hourly rate x the duration's hours when the guard's table
    lists the type: 8x p5.48xlarge for 31,536,000 seconds is 8 x $55.04 x
    8,760 hours, about $3,857,203 (EC2_HOURLY, AmazonEC2 us-east-1 offer
    20261012193925). A type the table does not list, or lists only by
    scaling from its family, gets no figure, and the ask says why. The ask
    quotes the API reference's words for the term ("a minimum duration for
    which you commit to having the future-dated Capacity Reservation in the
    active state in your account after it has been delivered") and does not
    say it cannot be cancelled. With `--cli-input-json file://...` the term
    may be in the file: the floor holds, and the ask says the guard did not
    read it. Added up with other changes in one command, its total is said
    as billed hourly over its commitment term, never as a one-off order.
    Against a budget it counts only the hours it bills before the period
    ends (count x hourly x the hours left, capped at the term), and the
    over-budget sentence says it bills by the hour over its commitment. A
    command that mixes a launch with a term counts both.
  - Without one it is priced the way `run-instances` is: count x hourly x
    730 a month, judged on the launch threshold; with `--end-date-type
    limited` and an end under a month away, for the hours until then. The
    reason says it bills from when it is created, whether or not anything
    runs in it: the offer bills an unused reservation (UnusedBox) at the
    on-demand (BoxUsage) rate for each of the 174 Linux types nable lists
    (checked by hand against the offer file, not by a test). A
    standard zone (`--availability-zone sa-east-1a`) prices it in its region,
    at the regional floor launches use.
  - Only Linux/UNIX on shared tenancy is priced. Another platform, dedicated
    tenancy, a Local or Wavelength Zone, a type the table does not list, or
    an end date that cannot be read or has passed: each asks, with no figure
    and why. `aws ec2 create-capacity-reservation-fleet` asks with no figure,
    and so does Python that creates a reservation or a fleet without a term.
- **A flag set twice to different values gets no figure.** The guard read
  the first `--instance-type` or `--commitment`; argparse, which the AWS CLI is
  built on, keeps the last. `create-capacity-reservation --instance-type
  t3.micro --instance-type p5.48xlarge --instance-count 8` was priced as eight
  t3.micros, `create-savings-plan --commitment 0.01 --commitment 250` as $7 a
  month, and the same reservation without a term, or a launch written that
  way, passed with no ask (the Savings Plan and launch cases were already in
  0.12.0). Now any command the guard prices that sets one flag to two values
  has no figure, the ask names the flag and both values, and a launch or a
  reservation written that way asks instead of passing. The same value twice
  is priced as before.
- **`nable guard reconcile` reads each commitment purchase above.** Its
  CloudTrail event names come from the guard's table, each with its event
  source (OpenSearch's and Elasticsearch's under es.amazonaws.com), and a
  ledger command that names one purchase accounts only for that operation's
  event from that service: a Device Farm `PurchaseOffering` is not explained
  by a MediaLive one. A `CreateCapacityReservation` or
  `CreateProvisionedModelThroughput` event is a commitment when its request
  names a commitment duration, a create when the request was read and names
  none, and a commitment when the request could not be read.
  `CreateCapacityReservationFleet` is read as a create. That is 41 event
  names, one LookupEvents query each per region at 2 a second, about 21
  seconds a region.
- **The commitments-bounds pack names its bounds for each of those
  purchases.** Its purchase rule matches every AWS CLI purchase above, typed
  or through an MCP call: any `purchase-*` or `accept-reserved-*` operation,
  a Savings Plan, a Redshift Serverless reservation, a SageMaker training
  plan or its extension, an Outposts order, and a Capacity Reservation or
  Bedrock Provisioned Throughput with a commitment duration. It does not
  read SDK code or an input file; the guard asks about those itself, without
  the bounds named. The pack is still version 1.0.0, with new content.
- **Two guard tests no longer need uv.**
  tests/test_guard_learning.py::test_install_upgrades_an_existing_install_in_place
  and tests/test_guard_telemetry.py::test_reinstalling_is_distinguishable_from_a_first_install
  put a stub uvx on PATH, as tests/test_guard_plugin.py does. With finops in
  a venv under /tmp and no uvx on PATH, they failed.
- **Regional and Multi-AZ RDS rates, each a cited Price List row.**
  `aws_prices.rds_rate(instance_class, engine, region, multi_az=False)`
  returns an `RdsRate` (the listed USD string, region, engine, deployment,
  SKU, source and date) or None. It reads
  `src/finops/price_data/rds_on_demand.json`, which
  `scripts/build_rds_price_tables.py` builds by hand from the public AmazonRDS
  offers (version 20261006224050, read 2026-10-17): 16 regions, MySQL,
  PostgreSQL and MariaDB, Single-AZ and Multi-AZ, No license required,
  current generation, 17,970 rows. Multi-AZ is the offer's own row, never a
  doubled Single-AZ hour (PostgreSQL db.r5d.xlarge in us-east-1 is $0.571
  and $1.143). Aurora, Oracle, SQL Server and anything not listed get None.
  Every us-east-1 Single-AZ row of `RDS_HOURLY` and `RDS_HOURLY_POSTGRES`
  agrees with it; `rds_hourly` and those tables are unchanged.
- **`nable cloud connect`: the org model and the guard ledger, into a paid
  workspace, exactly as shown.** A dry run by default: it builds the payload
  from the org model files (owners, teams, accounts, environments, tags,
  policy, freezes, approvals) in the resolved org dir and the guard ledger's
  lines exactly as stored, and nothing nable adds of its own (no hostname,
  user name or machine id). The ledger's records are the agent's commands
  and the paths the guard judged, with credentials redacted when they were
  written and nothing else changed, so they can name absolute paths, hosts
  and user names; the dry run counts the records that do and points at the
  saved file. It checks the ledger's hash chain on those very bytes; a chain
  that breaks is shown, with the record it breaks at, and left out. It prints
  the destination host, the file names, the record counts, the byte size,
  the payload's sha256 and a confirm code (the sha256 of the box, a newline
  and the bytes), and saves the exact bytes (0600, beside the ledger, or
  `--out`). It opens no connection. `--out` never names one of the guard's
  own files (its off switch, the ledger, the org model, harness settings),
  a path in nable's data directory, or anything but a regular file of the
  user's.
  - `--send --confirm CODE` builds the payload again and refuses unless the
    code is the one for these bytes and this box: the payload changed since
    you looked, or the dry run was for another box. A send is a person's
    decision, as `nable org confirm` is: without a terminal it refuses
    unless `--as WHO` names who decided, and the guard asks before an agent
    runs `--send`, `--out` or `nable cloud status`, in the CLI's forms and
    through `cloud_connect` and `cli_cloud` in Python, with no one-time
    approval out of band. It asks the box what the workspace holds, then POSTs the rest
    to `/api/free-tool/connect` as ordered batches of at most 256 KiB, each
    a slice of the bytes shown, cut where a line ends. A send that stopped
    resumes from the head the box reports.
  - HTTPS only (`https://host[:port]`, no path, no user info); http,
    another scheme, a redirect and air-gap mode are refused.
  - The workspace key (an analyst key bound to the workspace, made on its
    /workspace page) is read from the new `NABLE_WORKSPACE_KEY`, a
    `--key-file` with mode 0600, or a hidden prompt. It is never taken from
    the command line (`--key`, a word left over and a flag the command does
    not have are refused, and none of them is repeated; nor is a value
    argparse would quote back, such as `--send=X` or an abbreviation, since
    the cloud parsers take no abbreviation and never print what they could
    not read), and never stored, printed or logged.
  - An org file that is a symlink, is not a regular file, is over 128 KiB or
    is not UTF-8 is left out and named; a repo's `nable.org/` nobody trusted
    here is not sent. A ledger over 50,000 records or 32 MiB, the most a
    workspace holds, is left out and says so.
  - `nable cloud status --box https://HOST` shows what the workspace holds:
    org model versions and each ledger chain's records and head.
  - docs/network-manifest.json lists the box a person names as the
    `user_named_workspace` category. Exit codes: 0 done, 1 refused or not
    reached, 2 a usage error, 3 nothing to send.
- **Two usage counts, under a consent that names them.**
  `commitments_status_run`, once per `nable commitments status` that read or
  tried to: the exit class (0, 1 or 2), how many commitments were read, how
  many of those end within 90 days, how many services were not read, and
  whether `--json` was on. `guard_commitment_asks`: how many guard ledger
  records asked before buying a commitment since the last count sent, and
  the window in days, counted from the local ledger at most once a day from
  a CLI or MCP start, never from inside the guard hook (which imports no
  telemetry). Each event is a closed allow-list of integers, booleans and
  enumerations, with counts clamped at 100,000, so no account id, ARN, dollar
  figure, command, path or resource name travels in one. They have no prompt
  of their own: the consent prompt names them, and they are sent only under
  a yes to that prompt (stored as consent version 2) or `NABLE_TELEMETRY=1`.
  A yes stored by the earlier prompt keeps the rest of telemetry on and sends
  neither count, and that person is asked once more, by the same rules.
  `NABLE_NO_TELEMETRY`, `DO_NOT_TRACK`, CI and air-gap mode send nothing, and
  without consent the ledger is not read for it. A count whose
  place in the ledger cannot be remembered is not sent, so no ask is counted
  twice.
- **Guard ledger read helpers.** `guard_ledger.count_asks`, `chain_of` and
  `stored_lines` read the ledger for the two features above; the append path
  and the record format are unchanged.

## 0.12.0

An audit of every dollar figure nable prints, every command run with no
terminal, and every read that can fail. Figures were re-derived by hand from
AWS Price List offers against a fixture account; where a figure changed, the
rule it now follows is below. JSON consumers: see **Changed output** at the
end.

- **Savings are priced at AWS's rates, and inferred ones are kept apart.**
  - Every total separates measured savings from inferred ones. `nable scan`,
    `nable brief`, the full audit (and its CSV and Notion export), the
    savings ledger and `get_nable_roi` report a recoverable figure (measured
    findings) and a "to confirm" figure (findings their own scanner files as
    an inference: Graviton, Database Savings Plans, non-prod schedules, old
    snapshots, CPU-only rightsizing). One fix per resource: the largest
    measured saving counts, and a larger inferred alternative adds only its
    excess to "to confirm". A CPU-only finding reads "low-CPU EC2 instance",
    not "idle".
  - Commitments. Uncovered on-demand compute is read from
    GetSavingsPlansCoverage's `OnDemandCost`, AWS's own figure, instead of a
    guessed `PURCHASE_TYPE` value; an unread input is "not read", never $0.
    A Compute Savings Plan is priced at 26% off EC2 (the AWS rate card's
    m5.large rate, under its median; the range is 18.6 to 29.1%) and 20% off
    Fargate, blended by their share of the window's compute spend, or at 20%
    when that split was not read. A Database Savings Plan is 20% on the
    families it covers only. SP and RI coverage are never averaged (one is a
    share of spend, the other of hours). Tag-scoped analysis reads on-demand
    from Cost Explorer's purchase-type groups, however AWS spells them. The
    full audit says commitment savings come from `get_commitment_analysis` and
    are not in its total. The scorecard states uncovered on-demand per month,
    its headline uses the saving its body shows (no unsourced 0.7 haircut),
    and the commitment-gap ticket says when its figure is a ceiling.
  - Waste patterns price only what was measured: the Savings Plans pattern
    no longer assumes nothing is covered when coverage was not read, the
    weekend pattern counts only spend known to be non-prod on dates that are
    weekends, and log retention is priced from stored bytes older than the
    window (an investigation with no figure when none were read).
  - EBS: gp2 to gp3 is priced at the gp3 gap, not the gp2 bill. Unattached
    volumes and unassociated Elastic IPs say they are what the scan saw.
  - S3: no Standard-IA advice for small objects, and objects under 128 KB pay
    no Intelligent-Tiering monitoring fee. CloudWatch custom metrics use AWS's
    tiered rate with 10 free. A log retention setting saves only what is older
    than it. Data transfer is reported as spend, not an unsourced 30% saving.
  - Idle: NAT gateways are judged on traffic both ways; in-use load
    balancers and AMI-backed snapshots are no longer idle; a failed existence
    check does not orphan a CloudWatch alarm; an unread DB list does not
    orphan every RDS snapshot, and that figure is an upper bound.
  - Rightsizing reads Compute Optimizer as AWS defines its findings. Graviton
    uses like-for-like mappings only. Spot uses the Spot Advisor figure for
    the type, or the median of the figures held (61%, was an assumed 65%) and
    says so. ECS proposes only Fargate sizes Fargate runs. A non-prod stop
    schedule saves at most the hours it stops, and environment tag keys match
    in any case (`env`, `Env`, `ENV`).
  - Regions: EC2 in another region is priced at that region's floor where
    the price tables hold one; anything priced at us-east-1 list says so.
  - Kubernetes: every node dollar is allocated or idle, once, and an AWS spot
    node is priced from the Spot Advisor figure for its type.
  - AI spend: a LiteLLM proxy's spend is shown beside the providers it
    proxies, not added to them. A model-switch saving says it assumes every
    call moves.
  - Price tables: every AWS rate has a source. Corrected rates include
    db.m5.8xlarge ($2.74/h), ElastiCache, OpenSearch, MSK, Redshift,
    DocumentDB and Kendra at list (no guessed fallbacks), Compute Engine at
    us-central1 list with GCP disk and snapshot rates, and Claude Sonnet 5.5.
    A stale Gemini table was dropped.
  - The weekly digest compares weeks of the same coverage and carries the
    rightsizing it found (it always said "No recommendations").
- **A failed read is never a clean bill.**
  - Every AWS call made inside an MCP tool is watched; a tool whose reads
    were denied, throttled or failed (5xx, 401, 429, a bodiless 403) says so
    and is labelled partial or not evaluated. Scanners' own thread pools carry
    the scope, and each call is counted once.
  - AWS Organizations listing failures are errors, not an empty org. An S3
    bucket whose metrics were denied is recorded. A failed AI provider is
    named in the scan. The scorecard grades only what was read.
    `check_budget_status` no longer reports "all on track" about no budgets,
    and `get_commitment_analysis` makes no purchase projection off unread
    coverage.
- **MCP tools.** Every tool carries all four annotation hints, and removals
  are destructive. Write tools refuse an argument they would have dropped.
  A provider-scoped API key now refuses the eight cross-provider tools
  (`compare_providers`, `get_total_spend_all_sources` and six more) instead
  of returning other providers' spend. `get_cost_trends` says it returns
  window totals and points to `slice_costs` for a series. `slice_costs`
  reports `total_shown` as the sum of its rows. `forecast_costs` bounds its
  horizons. Date windows: GCP reads `[start, end)` like Cost Explorer, month
  views ask for whole months, and a same-day window is refused with the
  end date to use. Every stated tool count is the registry's.
- **Guard.**
  - A corpus of 464 commands and MCP calls with expected verdicts. An EC2
    launch is judged in the region the command names. Each shell command in a
    chain is judged on its own, and dry runs pass. eksctl launches and
    production changes by other tools are caught; the AWS CLI, terraform,
    kubectl and helm container images are read as their CLIs; a shell name
    inside a commit message no longer unmasks it.
  - `nable guard check --json` prints the verdict as data. A broken
    `nable.policy.yaml` is named with its line and fix, and `guard check`
    exits 1 on it; the hook keeps its fail-safe.
  - The status footer and `guard doctor` say what each agent's hook sees,
    including that MCP calls are unguarded where the hook sees shell only. A
    hook whose pinned finops-mcp cannot be installed, or whose `uvx` is
    missing, says so.
- **Headless and CLI.** New `docs/HEADLESS.md`: what every command does with
  stdin closed, its `--json`, its exit codes, the environment variables
  (generated from the code and checked by a test), cron and air-gap use.
  New CI recipes in `examples/github-actions`: a budget gate, a scheduled
  scan through a read-only OIDC role, and a guard policy check.
  - `nable upgrade` repins everything nable pinned (editor configs and guard
    hooks) and exits 1 when PyPI is unreachable or a pin does not move.
  - `nable doctor --json` and `--audit`, `finops-doctor --version`, and the
    environment config in effect (with likely typos named).
  - Exit codes that mean something: `setup aws --check-scope` without
    credentials, `setup aws` that connects nothing, `serve` and `credits`
    (hosted only), `license-status` on an invalid key, and `brief --deliver`
    when nothing landed all exit 1.
  - No escape codes into a pipe. A closed stdin answers no:
    `nable aws-cur < /dev/null` no longer deploys the CUR stack.
  - Under `FINOPS_AIRGAP`, the Slack, Teams and email senders refuse, and
    `upgrade` does not ask PyPI.
  - A new cost database is created 0600 before its schema lock; concurrent
    first runs agree on one vault master key and one SQLite schema.
- **Docs.** README, CAPABILITIES, DEPLOY, SLACK, PACKS and CONTRIBUTING now
  claim only what the code does. The README scan example prints what the scan
  prices.
- **Release.** `scripts/check_release.py` and a daily `release-gap` workflow
  report when main's version is not on PyPI (the plugin pins it, so an
  unpublished pin turns the plugin's MCP server and guard off).
  `scripts/bump_version.py` moves the version carriers and nothing else; the
  0.11.0 bump had also raised the `pdfplumber` floor, now `>=0.10.0` again.
- **Changed output.**
  - `nable scan --json`, the full audit, its CSV and Notion export,
    `get_savings_summary` and `get_nable_roi`: the headline figure is the
    measured one, and `recoverable.to_confirm_monthly_usd` /
    `to_confirm_findings` (the CSV's "To confirm" rows) hold the rest. The
    ledger's existing fields are unchanged; the split is added beside them.
  - `get_commitment_analysis` adds `compute_sp_rate`, its basis and
    `combined_coverage_basis`, and returns `monthly_uncovered_on_demand_usd:
    null` with a `not_read` reason when its input was not read.
  - Spot rows carry `savings_basis` and `savings_basis_note`; Kubernetes
    node rows carry `cost_basis`.
  - The cost database gains a nullable `evidence` column on
    `savings_recommendations`, added by the existing migration list.
  - Provider-scoped keys get a tool error from the eight cross-provider tools.
  - Month views (`mom`, `by_service`) request through the 1st of the next
    month, and labels end on the last day read.
  - `nable upgrade`, `setup aws`, `serve`, `credits` and `brief --deliver`
    exit 1 in the cases above where they used to exit 0.

## 0.11.0

- **First-party packs.** Four packs in `packs/`, in the `io.github.getnable`
  namespace, each declaring `support = "first-party"`: releases are signed
  with nable's first-party key, and install refuses an unsigned copy.
  - `packs/change-control` (Change control, SOC 2): guard rules that ask
    about deploys and deny teardowns during a change freeze, and always deny
    admin merges, force pushes to protected branches and branch protection
    changes; freeze-window templates; approval chains proposed from
    CODEOWNERS and exported GitHub settings; CC8.1 change-management
    evidence and change tickets from the guard ledger, as markdown and JSON.
  - `packs/commitments-bounds` (Commitments with bounds): a coverage target,
    a longest term, payment options and migration blackouts that cut
    commitment advice to them, and guard rules that ask before every
    commitment purchase and name the bound it would breach.
  - `packs/ai-spend` (AI spend): a policy that flags AI spend without
    feature or customer tags, guard rules that make every GPU or accelerator
    launch ask on AWS, Google Cloud and Azure, a `check-ai-budget` skill, and
    a report of AI spend by vendor, model, feature and customer.
  - `packs/org-bootstrap` (Org bootstrap): two `nable org init` adapters
    that propose owners and teams from Backstage `catalog-info.yaml` files
    (and, when configured, the catalog API) and from GitHub teams. The
    week-one questions name the pack and the reader that proposed a fact.
- **Pack SDK.** Guard rules may apply `during: freeze` only. A pack rule at
  the guard's own verdict adds its reason to it. Policy files may declare
  `commitment_bounds`. `nable pack report <ns/name> [<report>]` renders a
  pack's report template over the data scopes it declares (`ledger.guard`
  evidence, `ai` spend from `focus.cost`), with `--since`/`--until` or
  `--days N`, `--set`, `--each`, `--json` and `--out`; a template that reads
  an undeclared scope is refused. The `repo.files` data scope hands an
  adapter files it names from the repos it is run for. Adapters get context:
  `cwd`, and `nable pack run --context key=value` for their inputs.
- **Pack credentials and settings.** `[capabilities].secrets` now means
  credentials: besides the pack's log, their values are kept out of
  everything it returns. A proposal or a FOCUS row that carries one in any
  field is refused (the problem names the credential, never the value), and
  sink receipts, problems, `nable pack run` output and pack reports have
  them redacted, so a pack can no longer write its token into `nable.org/`
  YAML. The new `settings` list declares configuration that is not a
  credential (an org name, an API URL), passed the same way and set with
  `nable pack setting set <ns/name> NAME VALUE`; its values may appear in
  proposals. A setting name that reads as a credential is refused. Both are
  shown at install and in audit, and an added name in either waits for
  approval again. A manifest with only `secrets` works as before.
  `org-bootstrap` declares `GITHUB_TOKEN` and `BACKSTAGE_TOKEN` as secrets
  and `GITHUB_ORG`, `GITHUB_API_URL` and `BACKSTAGE_URL` as settings (set
  `GITHUB_ORG` with `nable pack setting set`; a value stored earlier with
  `nable pack secret set` keeps working).
- **`repo.files` reads only what a pack declares.** A pack that declares the
  `repo.files` data scope now names the files it reads in
  `[capabilities].repo_files` (plain names, repo-relative paths such as
  `.github/CODEOWNERS`, or simple `*` and `?` globs), shown at install and in
  audit and diffed on update; the broker refuses a request for anything
  else. Terraform state, private keys, `.env` files, credential files and
  kubeconfigs are never read, declared or not, and a `repo_files` entry
  that could name one is refused at validation. `org-bootstrap` declares
  `catalog-info.yaml` and `catalog-info.yml`.
- **`nable org` output cannot drive the terminal.** `nable org status`,
  `review`, `questions` and `export` (and the confirm, reject and init
  output that lists facts) print control and invisible format characters in
  a fact's subject, value, source or reason as visible escapes, as `nable
  pack` already did. `--json` output was already escaped and is unchanged.
- **The `org.approvals` data scope.** The `ledger.guard` evidence in a pack
  report carries the org model's approval chains and change freezes (the
  logins and emails they name, and who confirmed them) only when the pack
  also declares `org.approvals`; otherwise those tables say they are not
  shown. `change-control` declares it.

## 0.10.0

Decisions become policy: nable stops asking the same thing twice.

- **It knows how each ask was answered.** A post-tool hook in Claude Code,
  Cursor (shell commands) and GitHub Copilot records that an asked command
  ran, linked to the ask in the ledger. An ask that nothing followed reads
  as declined once its session goes quiet for 30 minutes. `nable guard
  report` shows approved, declined and unknown per action class and scope.
- **Inferred thresholds.** When people approve the same kind of change in
  the same scope at least 5 times over at least 7 days, with nothing
  declined or reverted, nable proposes one threshold for that scope, with
  the evidence as the question ("approved 6 times since Sep 19, max
  $1,121/mo, none declined or reverted"). Three declines propose asking
  sooner. A proposal to loosen defaults to no; one-way doors always ask.
  Asks during a change freeze are not evidence either way. `nable learn
  list|show|infer|rollback|restore` shows and manages what was learned;
  rollback and restore take a person.
- **Change freezes.** `nable org set freeze --scope environment:prod
  --start ... --end ... --reason "Black Friday"`. During a freeze every
  priced change and one-way door in its scope asks, or is denied when a
  person confirmed the freeze in deny mode, whatever the thresholds say.
- **Approval chains.** `nable org set approval --scope team:payments
  --action-class rightsizing --approver github:alice`. Remediation pull
  requests request those reviewers, Jira and Linear tickets add them as
  watchers, and a required change ticket gets a placeholder.
- **One-time approval where the agent cannot ask.** In Codex CLI, Gemini
  CLI, Cline and the Copilot cloud agent an ask has always been a deny. The
  deny now carries an id: a person runs `nable guard approve <id>` in their
  own terminal and the identical command is let through once within 15
  minutes, recorded with who approved. An agent cannot approve, and a deny
  set by policy is never approvable. On a terminal the command shows the
  call, its directory and why it was stopped, and approves only on a yes.
- Fixed in a pre-release review: a freeze time past the last UTC instant
  switched the org model off in the hook; an inferred "tighten" for a team
  could lift an environment's lower threshold, and was offered with a yes;
  an agent could record outcomes itself to turn a no into a yes; a retry
  the person declined counted as an approval; an MCP approval carried
  across directories; terminal escapes in a command could disguise what a
  person approved; runs with permissions bypassed counted as approvals; and
  `$(which nable) guard off` and similar spellings skipped the self rules.

## 0.9.0

nable starts learning each org, and grows an ecosystem.

- **The org model.** `nable org init` proposes who owns what from
  CODEOWNERS, Terraform, AWS Organizations, tags and workload names, then asks
  ten questions or fewer, highest spend first, most in bulk. Facts live as
  plain YAML in a `nable.org/` folder you own; agents and adapters only
  propose, a person confirms. Confirmed facts change behaviour: guard asks
  name the owner, team budgets and per-team thresholds follow the repo you
  work in, tickets and findings carry the owner, attribution and prod or
  non-prod detection read your facts first. A cloned repo's `nable.org/` is
  layered under trust: until `nable org trust`, its thresholds may only
  lower yours. New MCP tools read the model and propose facts; none confirms.
- **Packs.** `nable pack install|update|remove|audit|validate|search` for
  add-ons that are mostly data (policies, guard rules that can only tighten,
  playbooks, price books, reports, skills), with capabilities declared in
  `nable-pack.toml`, shown at install and diffed on update. Code packs
  (connectors, org adapters, sinks) run out of process with a scrubbed
  environment and only their declared secrets and data, and only when
  signed or allowlisted by content digest. Price books change the figures
  nable shows, never what the guard lets through: the guard judges at the
  higher of list and book rate. See docs/PACKS.md.
- **The guard guards its own settings.** Writes to the org model, policy,
  packs, ledger, off switch and hook settings ask first, from the shell and
  from Claude Code's Write and Edit tools; so do `guard off`, `org confirm`
  and `pack install` run by an agent from any entry point. The hook now sees
  Claude Code's file-edit tools, answered in about 45 ms for ordinary files.
- **Margin guard.** `src/finops/margin_guard.py` models the cost of every
  plan and a test fails the build if any paid plan drops under 80% gross
  margin, even with every cost at its cap. Metering rules for the hosted
  product never bill overage: at a cap, work degrades or waits, and your own
  model key always works at zero markup. See docs/PRICING-MODEL.md.
- Fixed in a pre-release review: a padded command could stall the new path
  checks past the hook timeout; `finops-mcp` and `python -m` skipped the
  self rules; a proposal could redirect a confirmed owner; a pack regex could
  hang the hook; a pack could rewrite its install prompt with terminal
  escapes; a zero-rate price book made a launch silent.

## 0.8.218

- **The Claude Code plugin turns the guard on.** `/plugin install nable@nable`
  now installs the guard hook with the MCP server, no second step. When
  `nable guard install` has already put the hook in your settings, the
  plugin's copy stands aside, so each command is judged and recorded once.
  `nable guard off` / `on` (or `FINOPS_GUARD=off`) pauses every nable hook,
  and an agent that runs `nable guard off` itself is asked about first.
  Adds `/nable:guard` and a cost skill that tells Claude when to use nable
  and how to answer a guard ask.
- **Cursor spend stays current in the guard.** When the guard's copy of
  Cursor Admin API usage is over an hour old, it refreshes it in the
  background and answers from the copy it has, saying how old it is. The
  hook never waits on the network (`FINOPS_GUARD_BACKGROUND_REFRESH=0` turns
  the refresh off). `FINOPS_GUARD_AUTO_REFRESH_BUDGET=1` does the same for
  the cloud-budget figure, from local cost history, with no billed calls.
- The README and package descriptions lead with the guard, with real output
  for an 8-GPU launch and a `terraform destroy`. New `docs/guard-demo.tape`
  and a launch video script in `docs/LAUNCH-DEMO.md`.
- **A hook that cannot start no longer blocks Claude Code.** The settings
  hook `nable guard install` writes now ends in `; exit 0`, like the other
  agents' hooks, so uvx failing to reach PyPI (it exits 2, which Claude Code
  treats as a block) no longer stops every Bash and MCP call. Re-running
  `nable guard install` upgrades an existing hook in place; `nable guard
  status` flags one that has not been upgraded.
- Fixed: ledger redaction kept secrets but also hid ARNs and KMS aliases;
  `nable why` now looks up Spot Fleet and Spot request launches on Spot
  rows; Gemini uninstall no longer removes a `BeforeTool` list nable did not
  create; Cursor on Windows gets a hook line PowerShell can run.

## 0.8.217

Found by running 30 personas through the real CLI, MCP server and guard
hook, and fixed.

- **The guard prices what agents create, not only what they destroy.**
  Blocking a destroy is becoming a harness feature; pricing a launch is not.
  An hourly cap on approved priced changes (on by default at 4x the
  per-action threshold; `FINOPS_POLICY_VELOCITY_CAP_USD=0` turns it off),
  retry-loop detection for identical creations, RDS, spot, fleet, instance
  type and class changes priced, and saved Terraform plans read before
  apply (an unreadable plan now asks instead of passing).
- **The guard runs in six agents.** Claude Code, Cursor, Codex CLI, GitHub
  Copilot (CLI and cloud agent), Gemini CLI and Cline, each from its own
  documented hook contract, with MCP tool calls gated in Claude Code,
  Cursor and Codex. `nable guard install --all` finds each one present.
  Managed deployment for Claude Code and Codex is in the README.
- **A record you can check.** Every verdict goes to a hash-chained ledger
  with the session id. `nable guard report`, `verify-log`, `export`
  (jsonl or CEF) and `reconcile` (against CloudTrail: what happened with
  no guard record, and what was denied but happened anyway).
- **Red-team fixes.** A padded command no longer times the hook out, a
  held ledger lock no longer stalls verdicts, secrets in commands are
  redacted, 41 evasions that used to pass now ask, and quoted text in
  commit messages or grep no longer does.
- **AI budgets across agents.** Codex CLI usage counts (read locally),
  Cursor too with an Admin API key, cost split by agent. An agent changing
  its own budget is asked about. A guarded shell command with no budget set
  no longer reads a month of transcripts (5.6 s to 0.1 s on 141 MB).
- **Nothing read is not clean.** Rightsizing, cost summaries, board
  summaries, reports, digests and AI provider costs say what was not read
  instead of $0 or "all clean". `nable scan --json` lists every finding,
  unknown regions are rejected, and "nice" means nothing was found and
  nothing failed.
- **Permissions you can verify.** The scan's IAM policy is derived from,
  and tested against, the calls it makes; one manifest generates the
  dry-run policy, `nable iam-template` and the one-click key.
- **One plan table.** Every surface names the same plans and prices, Pro
  activation links the Pro checkout, and nothing promises scheduled
  delivery an open install does not do. New `nable uninstall`.
- **Demo mode is a real preview.** 47 sample-backed tools instead of 198,
  every answer labelled, one consistent dataset, and connect works from
  inside demo.
- **AI cost by project, team, customer.** `get_ai_cost_attribution` and
  `nable ai-costs --by project|workspace|api_key|team|user|tag`, from OpenAI
  projects and keys, Anthropic workspaces, LiteLLM teams, keys, users and
  tags, and Langfuse tags, users and sessions. OpenAI costs now read billed
  dollars (the old query used a grouping the endpoint rejects).
- **Why it spiked.** `nable why` and `root_cause=True` on the anomaly and
  cost-driver tools name the resources behind a rise and the CloudTrail
  change that started them, with who made it and whether the guard allowed
  it. A change is named as the cause only when resource, region and time
  line up.
- **Hard stop on budget left.** The guard weighs a priced change against
  the cloud budget remaining; `on_budget_breach: deny` makes it a block.
  `nable budget ci-gate --fail-on-breach` fails a pipeline step.
- New: DynamoDB provisioned-capacity check, and prices checked against the
  AWS Price List (EC2, RDS per engine, EBS, load balancers, NAT).
- **Fixed in a pre-release code review.**
  - Guard: quote masking, same-line aliases, line continuations and
    backslash escapes can no longer hide a destroy; masking scans in linear
    time, so a padded command cannot outlast the hook timeout; an MCP shell
    tool can no longer run a destroy that does not start the command; a
    budget ask no longer downgrades a policy deny; compound commands are
    priced part by part; changing a budget from the agent asks; Cursor and
    Codex no longer block every command when uvx is offline.
  - Ledger and reconcile: JSON, YAML and header secrets are redacted; a
    ledger that cannot be written is recorded as such; console actions and
    failed calls are no longer matched to agent records.
  - Money: RDS is priced by engine everywhere, idle EC2 by instance price,
    Gateway Load Balancers read from their own metrics, snapshots as an
    upper bound, and no finding collapses across regions. A refused OpenAI
    key is unread, not $0; gpt-5 and gpt-4.1 are priced.
  - Budgets: with no cost data for the period the CI gate says it cannot
    check (exit 2) and the guard says the budget went unchecked.
  - Setup: re-running setup moves a license key into the vault instead of
    dropping it, and `NABLE_TELEMETRY=off` is respected.

## 0.8.216

- **Attribution `priority` now means what the docs say.** Lower number wins,
  first matching rule per field. It used to be the highest number, so a tag
  collision could name a team after a cost-centre code. This changes
  attribution for anyone whose rules collide on a field. An empty result now
  says which configured tag keys AWS is not carrying (cost allocation tags
  must be activated in Billing, and activation is not retroactive).
  New `docs/COST-ATTRIBUTION.md`.
- **Less billed Cost Explorer.** Connecting an account reads history from the
  CUR when one is configured instead of paging Cost Explorer for 90 days, the
  nightly AI monitor no longer calls it for Bedrock, and a failed CUR read
  skips AWS for the night rather than falling back to Cost Explorer.
- **AI/GPU cost categories from the CUR.** Spend is bucketed into ai, compute,
  data, storage, network and other from the ingested export, never Cost
  Explorer.
- An account with under about 7 days of history gets "not enough history
  yet" from anomaly checks instead of "no active anomalies", and fetched
  invoices are stored (every one used to fail silently).
- The published contact address is chandan@nable.sh, and PR-comment
  handling refuses an all-dots owner or repo name.

## 0.8.215

- `nable connect` can see AWS. On a machine whose only credential was
  `~/.aws/credentials`, the most common one any developer has, `welcome` said
  "Found AWS credentials" and `connect` said "No unconnected credentials
  found", then listed eighteen providers the person had never heard of.

  `connect` scanned only the eighteen API-key providers keyed off a single
  environment variable each. AWS is named profiles plus a default chain,
  verified through STS, so it needs the wizard's probe, and `connect` never
  called it. The capability existed and worked; one of the two paths had it.

  The fix adds no new detection. Both paths now reach the same probe through
  shared helpers, because a second implementation is what caused this. Consent
  is unchanged: one prompt, and declining stores nothing.

## 0.8.214

- Corrected the licence on every artifact that publishes one. Seven of them
  still said `Elastic-2.0`, a licence this repo dropped in 9aa5f04 when the
  open-core split landed and the enterprise modules came out. Two source
  headers also pointed readers at `LICENSE.enterprise`, deleted in the same
  commit.

  It reached users. PyPI served `nable` tagged `License :: Other/Proprietary
  License` beside `finops-mcp` correctly marked Apache-2.0, so the metadata
  said the free local tier was source-available with a no-hosted-service
  clause. It is Apache-2.0 and always was.

  Found because a Claude connector directory submission bounced on the MCPB
  bundle's licence.

## 0.8.213

- Kept somebody else's deprecation notice off the first screen. On a first
  run through `uvx nable`, pydantic-settings 2.15 warned about FastMCP's
  `lifespan` field in the middle of "Scanning your account", six lines of
  red above the first real numbers, telling the reader to call
  `model_rebuild()` on a model nobody in the room owns. The CLI now filters
  that one warning class from that one module before it dispatches. Our own
  DeprecationWarnings and ResourceWarnings still come through.

  It shipped because the development venv had pydantic-settings 2.14.2,
  which does not warn, while `uvx` resolves 2.15.0, which does. Invisible in
  every local run, unavoidable for every new user.

- Tagging a release now creates the GitHub Release. PyPI carried 208
  versions and GitHub carried one, cut by hand a month earlier, so every
  directory that reads that feed described a project that shipped once and
  stopped.

- `pyproject.toml` declares a `Repository` URL, so PyPI publishes one and
  downstream indexes link the source instead of showing no repository.

## 0.8.212

- **0.8.211 could not reach anyone who onboarded after it.** `pyproject.toml` was bumped and `src/finops/__init__.py` was not, so a clean install from PyPI reported `nable (finops-mcp) 0.8.210` and, worse, setup offered to write `uvx --python 3.12 finops-mcp==0.8.210` into Claude Desktop and Cursor. `_installed_version()` prefers `__version__` over dist metadata on purpose, because metadata freezes on editable installs, which makes that one constant the version the CLI reports, the version telemetry files every run under, and the version pinned into somebody else's editor config. Found by installing the published package on a clean interpreter and running it, which is the only check that would have found it.
- **The drift now fails the build.** This exact failure already had two tests, on `plugin.json` and on `server.json`, both written after a release broke silently the same way. The file the CLI actually reads had none. It has two now: one comparing the constant to `pyproject`, and one asserting that the version `_installed_version()` hands to the editor-config writer is the version being released.

## 0.8.211

- **nable no longer bills you to look at your own bill.** Every scheduled snapshot called Cost Explorer, which AWS charges $0.01 per request against your account, on a timer, with nobody watching. `billing_access.py` has forbidden exactly that in writing since it was written, and the code went around it: the AWS connector called the guard only to trip the kill switch, then built its own client. Measured, not inferred. The guard now runs on that path, every branch of it including assume-role, and the anomaly backfill with it.
- **Open source is the MCP server and the CLI, and nothing that runs on a timer.** The nine cron jobs, the two-way Slack bot and its 5-minute scheduler now live in the closed hosted layer. What stays is the WORK they ran: `run_snapshot_now`, `run_digest_now` and the rest are still here, still on-demand, still what "take a snapshot now" calls. Nothing here sets the unattended mark any more, so an Apache-2.0 install has no path to a billed request nobody asked for. Not discouraged from: has no path, and a ratchet fails the build if one appears.
- **Scan failures now say what went wrong.** Measured over 14 days: 44 machines ran `nable scan`, 42 hit a failure, 2 ever completed one. 36 of those machines landed in a bucket labelled `other` that named no cause at all, because the audit formatted the exception into a message it must never send and threw the type away before telemetry saw it. The type now survives, the region-argument failure reports a count, and `cli_scan_started` carries a version so a failure rate can finally be attributed to a release. Still no messages, ever: a type name, a count, a classifier output, nothing that carries a path or an account id.
- **What this removes, stated plainly: `FINOPS_ENABLE_SCHEDULER=1` is gone.** If you set it, you had nightly snapshots, anomaly detection and digests running unattended, and you do not any more. That capability now exists only in the hosted product. Two honest halves to that: it was also the path making a billed Cost Explorer request against your account every night without asking, which is why it moved. And the software stays free and Apache-2.0, permanently, which is a promise about price and not about never moving a capability. Everything the cron ran is still here and still callable the moment you ask for it: `take_snapshot_now`, `send_digest_now`, `nable scan`.
- Cost Explorer is untouched for an interactive question. One request is the right price for an answer somebody is waiting for, and it is what lets you point nable at credentials you already have and get a real number in a minute.
- **`finops-slack` moves to the hosted package.** Its 5-minute report scheduler reached a billed Cost Explorer call through the commitments section. If you run the Slack bot, it comes from nable-enterprise now.
- The Cost Explorer price is pinned in one place and a test fails if any of the six copies in the docs drift from it.

## 0.8.210

- **Telemetry is off unless you turn it on.** It used to be opt-out. That is the wrong default for a tool that runs on your machine against your cloud account, and someone on r/selfhosted asked the question plainly enough that the answer had to change rather than be explained. Nothing is sent now without `NABLE_TELEMETRY=1`. `NABLE_NO_TELEMETRY=1` still wins over everything, so a dotfile that turns it off once keeps it off.
- **`nable scan --dry-run` prints every API call and IAM permission before any of them run.** Also asked for directly: a security-minded operator should not have to read the source to find out what a scan touches. The manifest lists all 16 checks, the exact API call each makes, and the IAM action each call needs. Every one is a Describe, List or Get. `--dry-run --json` emits the least-privilege policy itself, generated from the same manifest the scanner uses, so the policy cannot drift from the behaviour, and a test fails the build if a mutating verb ever appears in it. Cost Explorer is absent unless you pass `--spend`, because AWS bills $0.01 per request.
- **The tightest credential each provider can be given, stated per provider.** `nable connect --scopes` prints it before any credential is read. Some providers have a billing-only permission and nable now asks for exactly it: Cloudflare (Account > Billing > Read), Datadog (`usage_read` + `billing_read`), MongoDB Atlas (Organization Billing Viewer), Twilio (a Restricted API key limited to Usage). Some have no such thing, and the table says so rather than implying otherwise: Databricks needs account admin, the OpenAI and Anthropic cost endpoints are admin-gated, Vercel has no per-permission scopes.
- **Twilio no longer wants your Auth Token.** That credential can send messages, buy numbers and spend money, which is a strange thing to hand over to read a usage report. Set `TWILIO_API_KEY` and `TWILIO_API_SECRET` from a Restricted API key and nable prefers them. The Auth Token still works, so nothing breaks because a better option exists.
- **Cloudflare reads the Billable Usage API, which is already FOCUS.** The rows arrive with FOCUS column names on them, so Cloudflare is the first SaaS connector here that does not have to be reverse-engineered into the format. Real charge periods, the list/effective/billed split kept distinct, and a per-line service category: Workers is Compute, R2 is Storage, D1 is Database, Workers AI is ML. The older invoice-level path stays for accounts the endpoint does not cover.
- **Roughly 84% fewer tool tokens on every message.** nable advertised all 198 tools to the model constantly, about 46,700 tokens a message, and 59 of those tools had cost, spend or bill in the name. That is not 59 capabilities, it is a handful of questions phrased 59 ways, and it made the model choose worse while the user paid for the privilege. Only the front door is advertised now: on an AWS-connected machine, 147 tools and 35,705 tokens becomes 17 and 5,584. Nothing was removed. Hidden tools still run the moment something names one, `get_cost_summary` names the ones that expand its own answer, and `FINOPS_FLAT_TOOLS=1` restores the old surface.
- **Broken installs say so before a scan has to.** A dependency that is present but will not import now reports the installed pair and the fix that was verified to cure it, instead of advice pip treats as a no-op.
- Dashboards are first-class objects with real date ranges, and descriptions stopped shipping the input schema twice on every message.

## 0.8.209

- **What nable learns about you is now a ledger you control.** The learning loop already adapts to your decisions: a recommendation source you keep dismissing gets suppressed, one you act on ranks higher, and a dollar floor forms under what you have historically approved. Until now those adjustments happened silently, recomputed live, with no record of when they changed or why. Each one is now a recorded lesson: the sentence ("you acted on 0/12 commitment recs you decided on, so these are suppressed for you"), the evidence snapshot at the moment of learning, and the full history when a verdict flips.
- **Every lesson is reversible, and a rollback sticks.** Roll a lesson back and that key returns to standard ranking everywhere: the rescorer, the watch loop, and the MCP tool all honor it because the override is applied inside the signal itself. The learning never re-learns what you told it to forget, however loudly the data argues, until you restore the lesson, and restoring hands the decision back to live evidence rather than reasserting the old verdict.
- A bucket-level lesson is only recorded when it disagrees with its source ("spot is fine in nonprod but not prod"); agreement is the same lesson twice and is not repeated. `get_recommendation_learning` now returns the lessons alongside the signal.
- Nothing here changes what nable can do: lessons describe ranking adjustments, they never touch detectors, policy, or any cloud. Deterministic, single-tenant, no model calls.

## 0.8.208

- **The guard now prices what your agent is about to launch.** `aws ec2 run-instances --instance-type p4d.24xlarge --count 8` is ~$191,377/mo at list price, and until now the guard waved it through silently: it classifies reversibility, launching instances is reversible, and reversible meant quiet. Reversible is not the same as cheap. Launch commands now get a local list-price estimate (the same on-demand us-east-1 table the Terraform estimator uses, type x count x 730 hours) and ride the existing policy threshold, so `FINOPS_POLICY_MAX_AUTO_USD` (default $500/mo) and your learned adjustments apply. Over the threshold the agent is asked to stop, with the full breakdown in the reason: count, type, hourly rate, monthly figure, and the basis stated plainly. Under it, nothing changes: a t3.micro launch stays silent, because a guard that nags about $8 gets uninstalled.
- The estimate is honest about its edges: `--count 2:8` prices 8 because the guard states the ceiling a human is authorising, an unknown instance type degrades to the old behaviour rather than inventing a figure, and every estimate names its basis (on-demand us-east-1 list price).
- **`nable guard try`: see the guard judge four commands in ten seconds.** Nobody should need to know EC2 flags to evaluate this. The tryout runs four canned agent commands through the real gate, never executing anything: a read-only command (silent), a cheap launch (silent, with its figure), the expensive launch above (asked, with the breakdown), and a terminate (asked, one-way door). Because it calls the real gate, the output cannot drift from actual behaviour. `nable guard` status now points at it.
- **Guard output belongs to the guard.** The setup banner, first-run welcome and PATH warning no longer print ahead of any guard subcommand. The hook path was already protected (the agent harness parses its stdout as JSON); now the human-facing commands are clean too.

## 0.8.207

- **Fixed: the first wall almost every new user hit.** Field telemetry showed 30 machines ran `nable scan` in the last two weeks and 29 of them never completed one. Every instrumented failure across five releases died on the same line: the boto3 preflight, which reported "boto3 is not installed; reinstall with `pip install finops-mcp`". boto3 was installed on those machines. The real cause, reproduced end to end: a version-skewed boto3/botocore pair, typically a new boto3 imported over a stale botocore that pip will not upgrade because the system owns it. The import dies with `ImportError: cannot import name ...`, the old handler caught it, and the advice it printed was a provable no-op, because pip considers everything already satisfied and touches nothing.
- The preflight now separates "absent" from "present but will not import". When the package is present it names the installed pair (`found: boto3 1.43.66 with botocore 1.34.0`), prints the fix that was verified to cure the reproduced machine (`pip install --upgrade --force-reinstall boto3 botocore`), and offers the isolation escape that always works (`uvx --python 3.12 nable scan`).
- The failure event now carries the exception class name and the version strings of the four packages in the import chain (boto3, botocore, s3transfer, urllib3). Versions and class names only: never a message, never a path, because messages carry usernames. Until this release the event carried `error_class: "other"` and nothing else, which is why a wall 29 machines hit in two weeks was invisible for a month.
- A probe failure that is not an ImportError (an extension built for the wrong CPU architecture surfaces as OSError) is now caught and reported the same way instead of escaping as a raw traceback.

## 0.8.206

- **Three detections that look where native advisors never do.** Cloud advisors report utilisation of running compute; almost nothing watches billing configuration and per-operation charges. All three ship with the trust envelope on: a figure is only precise when it was measured, everything else is an honest size band with the exact confirm step that turns it into a number, and every finding survives the adversarial critique pass before you see it.
- **Azure: a reservation locked to one subscription while another pays full price.** A single-scoped reservation cannot discount matching workloads in sibling subscriptions, so its unused hours are lost while the sibling pays on-demand rates. nable flags this only when all three conditions hold: the scope is narrow, the reservation is measurably underutilised, and a subscription it cannot reach spent real money on the same meter. That third condition is the one no native tool computes, and it is what separates deliberate architecture (capacity priority, chargeback) from waste. The recoverable figure is bounded by both sides, the wasted hours and the sibling spend, because either number alone overstates. The fix is a free portal setting: scope to Shared, no exchange, no refund.
- **GCP: Cloud NAT data-processing fees that dwarf the gateway itself.** NAT bills per gigabyte processed on top of its hourly charge, and the per-gigabyte side hides inside the service total. Flagged when the processing fee clears $50 a month and runs at least twice the uptime charge. The classic driver is Google-API-bound traffic that Private Google Access would carry free; the confirm step is a day of VPC flow logs.
- **GCP: Cloud Storage request charges out of proportion to the data.** Class A and B operation fees at 30% or more of storage cost mean the access pattern is filesystem-shaped: many small objects, list-heavy walks, gcsfuse on a hot path. The recoverable figure counts only the excess over a healthy operations share, so ordinary usage is never claimed as waste.
- Honesty over coverage, stated plainly: none of the three has run against a live tenant yet, so SKU and field matching is pinned to documented shapes and the chosen failure mode is silence, not noise. A renamed SKU makes a detection go quiet; it cannot make one invent a finding.

## 0.8.205

- **nable now does the work before you show up.** `nable brief` runs the scan, reviews what it found, ranks it, and drafts each change; a scheduled job does the same thing overnight so it is waiting at six in the morning rather than being requested. Every item carries the four things somebody actually needs before they will touch anything: what it is and what it costs, what breaks if you touch it, the exact change as commands you can read, and how you will know next month whether it worked. It opens nothing, files nothing, and runs nothing.
- **Each finding now says what else is attached to it, and admits what it did not check.** This is the part that makes a drafted delete safe to act on. "Nothing depends on this" and "we did not check what depends on this" look identical in every interface, and only one of them is safe, so nable will only claim a resource is free-standing when it finished the whole checklist for that resource type. Finding one attachment does not close the question either: an idle NAT gateway whose Elastic IP was found but whose route tables were never read is an unknown blast radius rather than a small one, it says so, and it ranks below a smaller finding that was fully verified. Deleting that gateway on a reassuring label takes a private subnet's internet access down.
- **The order is what you can safely do today, not what has the biggest number.** The largest line is usually the one that needs a change window and three approvals. Ease tilts the ranking without overriding it, and every item states why it is where it is, so the order is arguable rather than magic.
- The brief goes to Slack, Teams and email only where someone asked for it (`NABLE_BRIEF_DELIVER`); everywhere else it is written for the dashboard and left there. It never calls Cost Explorer, because every one of those requests bills your account, and never calls a language model, because an unattended nightly loop that spends your tokens is a bill rather than a feature. A provider that fails puts a line in "what nable could not check" instead of producing an empty brief, since an empty brief reads as good news.
- **Fixed: the review pass added in 0.8.200 was doing nothing on the most common findings.** The check that catches a full month of savings claimed against a resource created three days ago, the headline of that release, reads the resource's age. The AWS waste scanners report age as a plain number of days and carry no date at all, so the check quietly found nothing to look at and a $5,000/mo claim on a three-day-old volume passed review untouched. It reads both forms now.

## 0.8.204

- **nable can no longer delete anything, and now it cannot be made to.** `cleanup_idle_resources` was advertised to every MCP client as read-only and non-destructive while its implementation called `ec2.delete_volume`, `ec2.terminate_instances`, `ec2.release_address`, `ec2.delete_snapshot` and `elbv2.delete_load_balancer` behind a `dry_run=False` argument. Its own docstring taught the model how to arm it: "Delete the EBS volumes we just listed (then confirm: dry_run=False)". Anyone whose client auto-approves read-only tools had granted resource deletion without ever being asked. The execution path is gone rather than relabelled, because nable asks you for read-only credentials and a tool that mutates is outside the permission you granted. The tool now returns each resource, its monthly cost, why it is idle, and the exact command to run, and you run it. A test walks every file in the package and fails on any call that would change cloud infrastructure, so this cannot come back quietly.
- **Fixed: `finops setup vault rotate` destroyed every stored credential on any machine with a working keyring.** Rotation re-encrypted the vault with a new key, then saved that key to the key file *only if the OS keyring write failed*. The key file is read first, by design, so on a normal machine the stale old key stayed on disk and nothing could be decrypted again. It printed "Key rotation complete" while doing it. First-run key generation always had the rule right; rotation had its own copy of it, inverted. There is now one implementation both share.
- **Fixed: nable sent a figure from your bill to its own telemetry.** The upgrade-nudge event included `savings_found_monthly` and `roi_multiple`, while the telemetry module's own "What we never collect" list promises "Cost figures or billing data". The second field was the first divided by the price, so removing one alone would have changed nothing. Both are gone; the event now carries only which nudge was shown, which is what it existed to measure. A test reads every telemetry call site in the package and fails on any key that looks like money.
- **Fixed: nine tools computed an authorization check and threw the answer away.** `_srv.require_role("viewer")` as a bare statement reads as protected and enforces nothing. Affects shared-Postgres deployments, where roles are actually enforced; single-tenant installs were never gated by these. All nine now return the denial.

## 0.8.203

- **A fresh install now costs 87% less context per message.** Every tool nable advertises rides in the model's context on every single message you send. On a machine with nothing connected that was 112 tools and roughly 31,000 tokens, about nine cents a message before you asked anything, and around ninety of those tools could answer nothing except "no accounts connected". The user least likely to have got value yet was paying the most for it. A fresh machine now sees 21 tools and about 4,000 tokens: connecting, diagnosing, discovering what is available, the local agent budget, and the preflight guard. The full cost surface appears the moment a provider connects, which is the point. Nothing was removed: a hidden tool called by name still runs, so an in-chat connect works exactly as before.

## 0.8.202

- **Every scan failure now says where it happened.** Within an hour of 0.8.201 shipping, a brand-new machine failed `nable scan` three times in two seconds with an unclassified error and no exception type, from a call site the telemetry could not name. Failure events now carry the call-site line and the version, which together pin the exact statement, so no failure anywhere in the scan can be anonymous again.

## 0.8.201

- **The first run shows you a number before it asks you anything.** It used to configure MCP clients as step 2 and show a cost figure as step 3, so the first question a brand-new user ever got was about editor config files. Of the 118 machines that entered that flow in the last thirty days, 109 left without a trace. The order is now install, see your first number, then put nable in your editor: a silent credential probe, a one-keystroke read-only scan when credentials already exist on the machine, and the connect menu with the one-click read-only AWS key when they do not. The editor step comes after the value moment on purpose, because the number is the reason to want this in an editor at all.
- **Fixed: the credential probe dumped a wall of Azure SDK diagnostics into onboarding.** On any machine without Azure credentials, which is nearly every machine, azure-identity logged its entire failed credential chain, about 25 lines, into the middle of "see your first number". Probes now run silently. The fix is refcounted because the probes run concurrently and logger levels are process global: the first version let the fastest probe restore the levels while Azure was still mid-chain, re-leaking the noise on a timing coin flip.
- **`nable scan` now names network failures instead of shrugging.** 39 of 40 real scan failures in the last thirty days were an opaque "other" that failed in zero seconds: the signature of a corporate machine whose proxy, VPN or TLS interception kills the first AWS call. Those now get their own failure class and a fix line (HTTPS_PROXY, AWS_CA_BUNDLE), and every failure event carries the version and the exception class name, never the message, so no failure bucket can go dark again.
- The cloud connect menu records which option people choose and whether they Ctrl-C out, because 109 of the 118 machines that reached it left invisibly and nothing recorded whether they skipped or tried and died downstream.

## 0.8.200

- **Every recommendation is now reviewed by a critic whose only job is to refute it before you see it.** The first recommendation a new install shows is the whole trust relationship, and the cheapest way to lose it is a confident dollar figure that assumed a full month on an instance launched last Tuesday. Seven deterministic checks now run on every finding, free and offline: a full month claimed against a resource days old, a saving larger than the resource's own cost, a year-long commitment argued from nine days of data, a window too short to contain a weekly cycle, spend already covered by a reservation, a price comparison against a peer in another region, and a claim that is zero, negative, or not a finite number at all. A claim that fails review is not deleted: it is downgraded to an investigation, the precise figure is replaced by an honest size band, and the objections are attached so you can see exactly why. The audit headline only counts dollars that survived review.
- **An opt-in AI critic for the judgment a rule cannot encode.** With `NABLE_CRITIC_LLM=1` and an Anthropic key, claims above $500 that pass the deterministic checks get a second look from a model prompted to refute, never to agree: the utilization average that hides a month-end batch spike, the instance sized for a dependency rather than its own load. Off by default, because nable never spends your API tokens without being asked. The model's output is treated as untrusted input: hard caps, no secrets in the prompt (scanner metadata is filtered by key class before it leaves the machine), and a dead API degrades to no objections rather than a broken audit.
- **Audit findings now carry the evidence the critic holds them against.** Graviton, idle-resource and idle-RDS findings include the resource's own monthly cost, its region and id, and the real observation window, so the strongest checks run on production data instead of waiting for fields that never arrive.
- Hardening from this release's audit: pyasn1 floored at 0.6.4 in the gcp and all extras (published advisories, transitive via google-auth), and the whole pipeline is exercised end to end in tests, from scanner output through review to the exact markdown a user reads.

## 0.8.199

- **Every cloud is detected the same way now, not just AWS.** nable asked boto3 for AWS credentials, which resolves the whole default chain: environment variables, `~/.aws/credentials`, named profiles, SSO, instance metadata, ECS task roles. Azure was asked only whether three service-principal environment variables were set, and GCP only whether `GOOGLE_APPLICATION_CREDENTIALS` was set. So an engineer who had run `az login` or `gcloud auth application-default login`, which is the ordinary state for anyone working in those clouds, was invisible: AWS in that position connected in three seconds, Azure in the identical position was sent through a manual service-principal wizard. Azure now goes through `DefaultAzureCredential`, covering `az login`, managed identity, workload identity and VS Code sign-in, and discovers the subscriptions that credential can see. GCP goes through Application Default Credentials and discovers your open billing accounts. Explicit environment config still short-circuits ahead of any probe, so nothing is slower for people who had already configured it.
- **The first run offers whatever it finds, by name.** It probed AWS alone, so an Azure-first or GCP-first machine was told "no credentials found" on run one. It now names each cloud it detects and offers the same one-keystroke read-only scan for any of them.
- **A connect is recorded against the provider that actually connected.** The event hardcoded `aws`, so an ambient Azure or GCP connect was reported as an AWS connect. Part of why the funnel looked AWS-only is that the measurement made it so.
- **A credential that can see no subscription or billing account is deliberately not treated as connected.** It cannot answer a cost question, and counting it produces the worst outcome available: someone who is connected and still looking at nothing.
- **Fixed: on the 1st of the month, the `mom` and `by_service` views reported every provider at $0.00 and a -100% change.** Same root cause as the scan bug below, on the MCP surface: month-to-date on the 1st is an empty range, the provider fetch errored, and the caller's default turned that error into a clean $0.00. Asking nable "how does this month compare to last" on the 1st got you a fabricated collapse. On the 1st there is no month-to-date to compare, so both views now compare the two months that have actually closed and say so in a `note`.
- **Fixed: on the 1st of the month, `nable scan --spend` reported your cloud bill as $0.00.** Month-to-date on the 1st is an empty date range, which Cost Explorer rejects, so the code returned a hand-made zero: total $0.00, no services named. One day in thirty, nable answered "what am I spending" with a confident wrong number, which is worse than an error because it looks like an answer. It now asks for the month that just closed and labels it, so the headline reads "$48,210 on AWS last month" and the JSON carries a `covers` field saying which window it is. The same boundary took our own CI red at midnight UTC, because three tests read the real clock; the window is now built by a function that gets the date passed in, and the tests run every day of a year through it.
- Detection is memoised for 30 seconds and GCP checks the filesystem before reaching for its SDK. Without that, `google.auth.default()` blocks for six seconds against a metadata server that is not there, on every call, on hot paths. Cold multi-cloud detection went from 3.4s to 0.52s.

## 0.8.198

- **Fixed: onboarding sent AWS CLI v1 users into a command that cannot work.** With no credentials on the machine, nable offered to run `aws configure sso` for you. That subcommand exists only in CLI v2, and v1 is still what pip and older Homebrew formulas install. On v1 it exits `Invalid choice`, and nable then sat in a fifteen-minute watch for credentials that could never appear. The only person who reaches that screen is someone with no AWS credentials, so that was the end of the road for them. nable now reads the installed CLI version and offers `aws configure`, which v1 does have; an unrecognised version takes the path that works on every version rather than assuming v2.
- **A failed login now says so.** The exit code of the login command was ignored, so any failure still led to "waiting for credentials..." with a spinner implying progress. nable now reports what failed and offers two routes that need no CLI at all: AWS CloudShell, which is already signed in, and the one-click read-only key. Found by walking the real first-run flow on a machine with aws-cli/1.38.38 rather than by a test, and the two existing tests covering this screen had encoded the bug by asserting the SSO command was offered whenever `aws` was on PATH.

## 0.8.197

- **Fixed: the MCP server would not start on a fresh install.** The `mcp` SDK released 2.0.0, which removed `mcp.server.fastmcp`. Our requirement had no upper bound, so from that release onward every new install of nable resolved 2.0.0 and `import finops.server` failed with `ModuleNotFoundError`. Anyone installing nable into Claude Desktop, Cursor or any other MCP client got a server that would not launch. The requirement is now `mcp[cli]>=1.28.1,<2`, which keeps the 1.28.1 floor that carries the CVE-2026-59950 fix. **If you installed nable and the MCP server failed to start, upgrade and it will work.** The cap comes off only alongside a port to the 2.x server API.
- The terminal was unaffected throughout, which is what made this hard to see: `entry.py` never imports the server, so `nable ai-budget`, `nable scan` and `nable guard` all kept working normally while the MCP server was dead. A test now asserts the ceiling exists in the packaging metadata, because that is the only thing governing what a stranger's fresh install resolves to.

## 0.8.196

- **Guard installs are now counted.** The guard shipped with no telemetry at all, so when the uv-cache-path bug in 0.8.194 turned up there was no way to answer how many people it reached. `guard_installed` carries three anonymous counters and nothing else: scope (project/global), outcome (new / already / repaired / write_failed), and which command form was written (binary or uvx). `repaired` fires when an install replaced a hook whose command no longer resolves, which is exactly that bug. No paths, no commands, no cost data, and silent under `NABLE_NO_TELEMETRY` like every other event.
- **Removed a real AWS account ID from the source and tests.** It appeared in an audit-log docstring and three test fixtures, and the repo's own screenshot-redaction script listed it as a string to scrub, so it was already understood to be sensitive in one place and published in plain text in four others. Replaced with AWS's documented `123456789012` placeholder. Account IDs are not credentials, but they make enumeration easier and there is no reason to hand them out.
- **The screenshot redaction script no longer publishes what it redacts.** Its find-and-replace map named a real customer and account inline, so anyone reading the script learned the strings it exists to hide. The map moved to a gitignored `scripts/redactions.local.json` and the script now fails with instructions when it is missing.

## 0.8.195

- **Fixed: `uvx nable guard install` installed a guard that stopped working without telling you.** The hook command was resolved with `shutil.which("finops")`, and under `uvx` that points inside uv's content-addressed archive cache (`.../uv/archive-v0/<hash>/bin/finops`). That path is real while the install is running and is a trap to write down: uv reclaims it on `uv cache clean` or `uv cache prune`, and the hash changes on the next release. After either, Claude Code could no longer execute the hook, and a hook that cannot run is skipped silently, so the agent went unguarded on `terraform destroy` and every other one-way door while `nable guard` still reported "installed". An ephemeral path now loses to `uvx --from finops-mcp finops guard hook`, which re-resolves each time it runs. If you installed the guard with `uvx`, run `nable guard install` once more to repair it.
- **`nable guard` now says when the hook is present but broken.** "Installed" used to mean "the entry is in the file", which is not the same as "this will run". It now checks that the hooked command still resolves and reports `installed, but broken` with the fix when it does not.
- **`nable guard install` no longer crashes on an unusual `settings.json`.** A top-level JSON array, a `"hooks": null`, or a `hooks` key holding the wrong type each raised a raw `AttributeError` from inside the installer. Your Claude Code settings hold your model choice, your permissions, and other tools' hooks, so nable now refuses and changes nothing rather than guessing at a repair. A settings file it cannot write reports the path and the reason instead of a traceback.
- Removed a dead "the Budget Guard is part of nable Pro" notice from `guard install`. The guard has been free since 0.8.194 and the branch could no longer fire, but it was one flag flip away from promising a paywall that does not exist.

## 0.8.194

- **The CLI now tells you to run `nable`, not `finops`.** The site teaches `uvx nable`, and `nable ai-budget` is the first command a lot of people run, but its own output pointed at `finops ai-budget`, a name they have never seen and do not have a reason to trust. Same leak in `nable guard`'s install, uninstall and usage lines, and in the agent-team setup steps. All of them say `nable` now. The hook command written into `settings.json` still resolves through the `finops` entry point, which is correct: that one is machinery, not instruction.
- Two regression tests that pinned this copy asserted on the full sentence, so renaming the command inside it would have made them pass without checking anything. They now assert on the wording-independent part.

## 0.8.193

- **`nable scan` now tells you why it failed and what to do.** Telemetry showed every external machine that ran a scan on 2026-07-24/25 failing instantly, three attempts each, then giving up. Two of the failure paths printed a raw AWS library string with no fix line at all: an `AWS_PROFILE` that does not resolve, and an unparseable `~/.aws/config`. Both are now named, and the missing-profile message lists the profiles nable can actually see and offers `--profile <name>`. Since `AWS_PROFILE` is exported in the shell of just about anyone with more than one AWS account, this was the most likely reason a first run went nowhere.
- **Credentials that AWS rejects are no longer reported as expired.** An unknown or revoked access key used to send you to `aws sso login` on a profile that is not SSO. Re-authenticating does not conjure a key AWS has never heard of, so it now says the key is rejected and points at `aws configure`.
- **New exit code 7** for local AWS config that does not resolve, distinct from 6 (no credentials found). A broken profile means the machine has a setup, it is just wrong, and sending that user to `aws configure` when the fix is one word in an environment variable is the wrong advice.
- **Fixed: schema migrations never ran on PostgreSQL.** Column detection used a SQLite-only `PRAGMA`, so on a shared-team Postgres database the error was swallowed and the `ALTER TABLE` silently never happened. Any column added since that database was created stayed missing, and the savings ledger stopped working. Detection is now backend-agnostic and the DDL is generated for whichever database you are on.
- The MCP server is now covered by a smoke test that launches the real process and speaks the actual protocol to it, rather than importing the server in-process. That is the difference between catching "the MCP server will not start" before a release and hearing about it from a user.

## 0.8.192

- **nable now tells you which savings it measured and which it only suspects.** Every deep-audit finding is classified by the strength of the evidence behind it. Something we observed directly (an unattached volume, a Compute Optimizer finding) is a recommendation and keeps its exact dollar figure. Something resting on a single-signal heuristic or an assumed price becomes an investigation: no precise number, an order-of-magnitude band instead, and the steps to confirm it. The audit headline splits accordingly, so instead of one total you get what nable stands behind plus a separate work queue. On a representative account that turned "$1,681/mo of waste found" into "$394/mo measured, $1,288/mo to confirm". The measured number is smaller on purpose. It is the one you can take to a change review.
- **A low-CPU instance is no longer assumed idle.** `get_instance_deep_analysis` now reads the network and disk metrics it was already fetching and ignoring, so a box sitting at 2% CPU while moving gigabytes a day is reported as a workload that is not CPU-bound rather than as waste. It also returns a single verdict instead of two that could disagree: AWS Compute Optimizer wins when it has an answer, because it weighs memory and IO too and prices the change itself, and nable's own read is labelled as the fallback it is. The CPU heuristic no longer attaches a dollar figure at all, since it never measured one.
- **A fix that comes undone is now reported as a regression.** Rightsize an instance, and if it drifts back months later nable says "fixed before, back again (2x)" instead of presenting it as a brand new finding. A regressed recommendation also drops its verified savings, because that figure described a state that no longer holds. A seven-day grace period keeps a change that is still landing from being mistaken for one that was reverted.
- **Anomaly alerts now carry dollars and a next step.** They used to report a percentage and a z-score, which cannot tell you whether +180% is noise on a small service or a budget event on a large one. Alerts now include the daily overspend, what it becomes over 30 days if it holds, and the specific question to ask next. Computed from data nable already has, so no extra API calls and no LLM on the alerting path.

## 0.8.191

- **Opening pull requests in your repos is now opt-in, off by default.** `open_rightsizing_pr` and `open_terraform_tag_pr` are the only paths that write anything outside nable, and they now refuse to push a branch until you explicitly turn them on with `FINOPS_REMEDIATION_ENABLED=true` or `remediation: {open_prs: true}` in `nable.policy.yaml`. Preview modes are unaffected: `dry_run=True` still shows the diff and `patch_only=True` still writes the `.tf` files locally for your own git flow. A security review can now assert "nable cannot open PRs here" as declared config instead of relying on the absence of a GitHub token. Mirrors the existing `FINOPS_CLEANUP_ENABLED` gate, and fails closed on a missing or malformed policy file.

## 0.8.190

- **`nable iam-template` now produces cross-account trust for the managed offering.** When `TrustedAccountId` is set (nable's hosting account), the read-only role trusts that account to assume it, with an optional `ExternalId` for confused-deputy protection; left blank it keeps the same-account instance-profile trust. This is what lets nable host a customer's single-tenant box and read their bill through a persistent role they own and can revoke, no expiring keys, no re-setup.

## 0.8.189

- **`ai-budget` no longer tells you to set a budget you just set.** After configuring a plan with no agent usage yet (no Claude Code logs, or early in the month), the status hid the plan row and printed "Run `finops ai-budget` to set a budget", reading as if nothing saved. It now always confirms the configured plan or spend cap and says usage will fill in as the agent runs. Found by dogfooding the interactive first run.

## 0.8.188

- **Fixed a first-run crash when accepting the budget guardrail on an upgraded install.** Old databases had a `budgets.block_at_pct` column (NOT NULL, no default) that the current model no longer sets, so onboarding's "set a monthly budget" step hit a NOT NULL constraint and dumped a full traceback. A migration now drops that orphaned column so the budget saves cleanly, and if a save ever does fail it degrades to a one-line message instead of a stack trace. Fresh installs were unaffected; this only bit people upgrading from an older schema.

## 0.8.187

- **Connect is now as few keystrokes as `gh auth login`.** When you have no AWS credentials, nable no longer just tells you to open a second terminal and run `aws configure sso`. It offers to run it for you, right there, sharing the terminal so the interactive prompts and the SSO browser sign-in work exactly as if you had run it by hand, then the credential watcher connects the instant the login lands. One flow, one place: run `nable`, answer the browser prompt, you're connected. Consent-gated (a clear `[Y/n]`), TTY-only, and declining falls straight through to watching so nothing is forced.

## 0.8.186

- **The no-credentials setup path no longer dead-ends or stalls.** Telemetry showed the real cliff: of machines that opened AWS connect, most never finished the credential probe, and the ones without credentials sat through 36 to 72 seconds of silence before anything appeared. Two fixes: (1) the probe's deadline is now actually enforced (it was bounded only for result collection, then blocked on stragglers anyway, boto3 sitting on the EC2 metadata endpoint through its retries); it returns in ~0.4s with no credentials and still finds real ones in under a second. (2) When nothing is found, nable now recommends the single command that fits your machine (`aws configure sso`, `aws configure`, or installing the CLI) and then **watches for the credentials to appear and connects automatically**, instead of blocking on an access-key prompt you cannot satisfy without leaving for the console. Set credentials up in another terminal and nable notices, no re-running.
- **No sample data at failure moments.** `nable scan` with no credentials, and the first-run close, used to advertise `--demo`; someone who just tried to see their own bill does not want a sample one. Both now point at the connect flow that waits. `serve --demo` (the dashboard preview) is unchanged.

## 0.8.185

- **`finops ai-budget` now just asks you.** Run it once and it asks two questions, flat subscription or metered API, and what you pay per month, then remembers. No flags to memorize, and any plan cost works, not a hardcoded $200. Flags (`--plan-cost`, `--spend-cap`, `--tokens`) still work for scripts, and the agent can set the budget conversationally through `set_ai_budget`.
- **Two lenses, because the two cases are different.** On a flat subscription the game is not running out: you see how much subsidized compute you pull for your fixed fee (a heavy month can be 20x+ your plan), the cost per 1M tokens on your plan versus list price, and an optional usage cap that warns before you run low. On a metered API key you set a dollar spend cap and the agent gates on estimated spend against it, also with cost per 1M tokens. A subscription is still never called "over budget" off a dollar estimate: the fee is what you pay.
- **The first-run banner leads with your agent's own usage.** When Claude Code logs are on the machine, `nable` opens with a real number pulled locally (tokens this window and burn rate) before any cloud is connected, points at `nable ai-budget`, then bridges to the actual product: guarding the infra that same agent touches (`nable guard install`, cost preflight + policy gate, propose-only). Every coding-agent user has usage, so it is the widest possible front door. Capped so a big log history never stalls the banner, and it shows nothing when there are no logs.
- **`finops upgrade` now actually upgrades the `finops` command.** It used to only warm the uvx cache and repin Claude Desktop, so a `pip install`ed CLI stayed on the old version and the new command still failed right after a "success" message. It now runs `pip install -U` on the environment you are in, then does the editor/Claude Desktop pin as a separate, clearly labeled step. Editable/source checkouts are detected and left untouched; a non-pip install (uv tool, pipx) prints the exact upgrade command instead.

## 0.8.184

- **A local budget for your AI coding agent.** New `finops ai-budget` command and the `check_ai_budget` MCP tool put a budget on the agent itself, not just your cloud. It reads your Claude Code token usage locally (nothing uploaded) and shows where you stand: this window, month to date, burn rate, and a verdict. On a metered API key you set a dollar cap; on a flat plan (Claude Max, Cursor) it shows how much compute you are pulling for your fixed fee, a heavy month can be 20x+ your plan, and the provider covers the difference. Your agent can call `check_ai_budget` before a big task and relay where you stand. Advisory only, it never blocks.
- **Honest by construction.** Token counts and burn rate are exact, read straight from the logs. Dollar figures are always labeled a list-price estimate, never your actual bill, and a flat plan is never called "over budget" off an estimate, because the fee is what you pay. It also does not invent a percentage of a plan's hidden rate limit, no API exposes that. Billable tokens are counted separately from cheap cache re-reads, so the meter measures real work.

## 0.8.183

- **`nable scan` is now cross-provider, not AWS-only.** When you have AI providers, GCP, or Azure connected, one scan shows spend and recoverable waste across all of them in one frame, the normalized cross-provider picture no cloud console gives you. A pure-AWS user sees exactly the v1 output; a machine with only AI keys and no AWS still scans. Built as an assembler over the existing aggregators (`scan_assembler.py`), self-tailoring to `connected_families()`.
- **Free-by-default holds across every provider.** Without `--spend`, the scan touches only free signals: usage-API AI spend (OpenAI/Anthropic/gateways), AWS waste, GCP Recommender, and the free Azure Cost Management + Advisor APIs. Nothing calls AWS Cost Explorer or the GCP BigQuery billing export. Under `--spend`, the cloud spend totals and cloud-native AI (Bedrock/Vertex) fill in, and Bedrock/Vertex are deduped out of the cloud totals so nothing double-counts. A test asserts the default AI path runs with `exclude_cloud_native=True`.
- **One provider never sinks the scan.** Each provider is gathered with its own timeout inside an overall budget; a provider that times out, auth-fails, errors, or returns nothing degrades to a per-provider note while the others still render.
- AI spend is always tagged `[estimated]` and AI recoverable `[early]`, per-provider promotion to trusted comes later.

## 0.8.182

- **One name, one behavior.** `nable`, `finops`, and `finops-mcp` now route through the same dispatcher, so they behave identically. `nable` is the canonical command; the other two are aliases. Previously `finops` skipped the dispatcher and could not act as the MCP server, so it silently diverged from `nable`.
- **Language cleaned up so nable no longer reads as an AWS-only tool.** The CLI `--help`, the onboarding banner, and the PyPI package description now lead with the cross-provider story (AWS, Azure, GCP, Kubernetes, and 15+ SaaS and AI providers) and treat the editor/MCP mode as one way to use nable, not its identity. `nable scan` is stated honestly as the AWS-first on-ramp, with `nable connect` for everything else.
- Onboarding example questions no longer all say "AWS"; they span cloud, Datadog, and AI token spend.

## 0.8.181

- **`nable scan`: the terminal front door, free by default.** One command against your existing AWS credentials prints the recoverable dollars and the top findings ranked by monthly savings, in under a minute, no MCP client involved. It makes **zero paid API calls**: every check reads only free AWS APIs (Describe\*, Compute Optimizer, CloudWatch), so a tool we call free never puts a charge on your AWS bill. It scans all opted-in regions on a 45s budget, returning partial results with a banner instead of hanging, and a clean account gets a proud "no material waste found" instead of an apology.
- **`--spend` is the opt-in spend breakdown.** Month-to-date total + top 3 services + % of bill, added above the recoverable line. It uses Cost Explorer, which AWS meters at ~$0.02 per scan, so `--spend` discloses that cost before making the call. The default scan never touches it.
- **Four typed failure states, zero stack traces.** No credentials (exit 6, offers `--demo`), expired SSO session (exit 3, prints the exact `aws sso login` command), permission denied (exit 4, prints the IAM actions + `nable iam-template`), and partial-with-nothing (exit 5). Partial WITH results exits 0 so `set -e` scripts keep working. Exit 2 stays argparse's for usage errors.
- **`--json` for scripts and CI** (stable schema, chrome on stderr), **`--demo`** (StreamCo sample data, every headline dollar labeled), **`--debug`**, **`--profile`**.
- Caught and fixed on the first real-account run: the EBS-snapshot check crashed in every region on a dead `ClientMeta.client` reference; least-privilege permission errors (ELB/ECR/ECS) flooded stderr instead of staying quiet; and a timed-out scan hung ~45s past its deadline because interpreter shutdown joined the still-running boto3 threads. Snapshot check fixed, analyzer warnings silenced unless `--debug`, and a timed-out scan now hard-exits cleanly the moment it has rendered.
- **First print in well under 2 seconds.** `nable` and `finops-mcp` now route through a light dispatcher (`finops/entry.py`) that lazy-imports the wizard or the MCP server, so a human typing a command never pays the server's import cost first. Piped no-args invocations reach the MCP server exactly as before; a regression test pins both dispatchers.
- **Engine: `run_deep_audit` grew optional `progress_callback` and `deadline_seconds`** for streaming per-region progress and partial-results deadlines. Defaults keep the MCP tool path byte-identical; timed-out regions are reported in `regions_timed_out`.
- `nable --help` now leads with a "get answers" group: the commands that produce value outrank the ones that configure them.
- The `nable` shim is 0.1.2: entry point repointed to the light dispatcher, dependency floor raised to 0.8.181 so cached uv environments can never resolve a build without `scan`.

## 0.8.180

- **Verified savings are now priced off the bill, not the price sheet.** When the scheduled verifier confirms a change landed (EC2 resize, Graviton migration, idle cleanup, RDS downsize), nable measures the realized saving from CUR: the resource's actual daily cost in the two weeks before the change vs after it settled. When CUR is not connected it falls back to the customer's measured effective rate (EDP/commitment discount), then to list price, and every verified row records which basis produced its number (`verified_basis`). The savings ledger reports `verified_bill_measured_monthly_usd` separately, so "measured off your bill" is only claimed when it is true.
- **Fixed: a confirmed change could bank $0.** If a resized instance's type was missing from the static price table, verification recorded a $0 saving. Confirmed changes now fall back to the recommendation's own estimate and are refined against the bill on later runs.
- **RDS rightsizing joined the verified loop.** RDS downsizing recommendations are now persisted to the savings tracker, and a read-only verifier confirms the `DBInstanceClass` switch, so database rightsizing earns verified, bill-measured savings the same way EC2 does.
- CUR per-resource queries accept a `resource_id` filter (matches bare ids and full ARNs).

## 0.8.179

- **Demo mode is now safe for the AI assistant end to end.** In demo mode, no assistant tool call can reach a real cloud account: cost slices, forecasts, commitments, budgets, and savings all answer from the sample dataset, and anything outside it returns a clear "not in the sample" note instead of live data. Previously a free-text question could route to a tool that read real credentials.
- **Demo scale now matches a mid-to-large company.** The sample environment models ~$5.1M/mo across 312 linked accounts and 9 providers, with a realistic 29% untagged share, a mixed-verdict rightsizing set (47 flagged, 12 genuine), and an anomaly with no identified cause. Sample data that looks like a real environment, not a toy account.
- **Saved views ship populated in demo mode**, including tag (`env`), monthly, and untagged-by-account views, so the dashboards gallery answers granularity and attribution questions out of the box.
- **The assistant loop can stream.** `ask()` accepts an `on_event` callback that emits text deltas and tool-start events, so web surfaces can render answers as they generate instead of blocking on the full response. Default behavior is unchanged.

## 0.8.178

- **Demo mode now shows a realistic mid-large company.** The built-in demo dataset (`FINOPS_DEMO=1`) models a CTV/streaming business at ~$673k/mo across 9 providers (AWS, GCP, Azure, Kubernetes, OpenAI, Anthropic, Datadog, Snowflake, Databricks), with a CDN-egress-driven cost story, so a no-credentials walkthrough looks like a real environment instead of a toy account. Every figure is internally consistent across tools.
- **The "what am I connected to" view is populated in demo mode.** `list_connected_providers`, `list_accounts`, `check_connector_health`, and `compare_providers` previously probed real credentials, so with none present they showed nothing connected. In demo mode they now advertise the seeded provider set.

## 0.8.177

- Maintenance: republish the MCP registry entry under the current namespace so directories that mirror the registry stay current. No functional changes to the package.

## 0.8.176

- **The advanced intelligence layer is now part of the nable enterprise product.** Cost-to-code blame (`find_cost_culprit`) and the deep LLM cost-intelligence tools (`get_ai_billing_blind_spots`, `get_llm_unit_economics`) move to the enterprise package. Everything else stays Apache-2.0 and free: the full MCP server, every connector, cost queries, anomaly detection, rightsizing, budgets, forecasting, and the local learning loop.
- **Plugin seam.** The open core loads enterprise tools through the `finops.plugins` entry point when that package is installed; with nothing installed it runs exactly as before.

## 0.8.175

- **nable proposes standing cost rules from what you keep rejecting.** Dismiss the same class of finding for a business reason a few times ("spot on prod, no") and nable offers one durable rule instead of nagging per finding, with the evidence and a one-call confirm. It has an over-suppression guard: a broad rule (a whole provider or environment) only fires when your rejections span multiple finding types, so a run of one type never becomes "ignore all of AWS." New tool: `suggest_cost_policies`.
- **Day-one ranking that already knows your kind of environment.** A brand-new install had no history, so it could only rank findings by raw dollars. Now it starts from expert-seeded priors per segment and finding type (AI-native teams kill idle GPUs first, graviton migrations usually land), then those fade as your own accept/reject history takes over. Findings carry a short rationale for why they're ranked where they are.
- Both are the local learning loop, free. They only shape which proposals surface and never touch a cloud.

## 0.8.174

- **nable now remembers why a finding is intentional.** Tell it once ("that idle box is our DR standby", "spot is fine on batch"), and it stops re-flagging that thing instead of nagging you every cycle. Dismiss a recommendation with a business reason and nable learns it automatically; or teach it directly with `remember_cost_context`. Suppressed findings are never deleted, they move to a `suppressed_by_context` list with your reason, so nothing is hidden without a trail.
- **Generalize the exception, not just the instance.** A learned rule can be one resource, a resource type ("all NAT gateways"), an environment ("anything in dr"), a finding type ("ignore rightsizing"), or a whole provider, optionally scoped to one account. `get_learned_cost_context` shows the operating model nable has built up for your environment; `forget_cost_context` removes a rule.
- This is the local learning loop, and it is free. It shapes which proposals surface and never touches a cloud.

## 0.8.173

- **nable is now open source (Apache-2.0).** The full local product, every MCP tool, connector, the agent team, and the new cost-to-code blame, is Apache-2.0. Read it, fork it, build on it. The hosted control plane is a separate product.
- **New tool: `find_cost_culprit` (cost-to-code blame).** Point it at a resource and it traces the instance-size change to the git commit and pull request that made it, prices the increase at your effective rate, and drafts a propose-only revert. No cloud-native cost tool can do this, because it reads your repo.
- **More is free.** The unified multi-cloud view (compare providers, total spend across every source), unit economics and business metrics, line-item CUR detail, and Azure resource detail are no longer gated. Breadth and insight into your own spend are free; you pay for it to run always-on for a team.
- **The web dashboard moved to the hosted product.** `finops serve` is no longer part of the open tool; the local product is the MCP server in Claude or Cursor.

## 0.8.172

- **MCP tools now carry annotations.** Every tool advertises a title plus a read-only or destructive hint. nable is read-only and propose-only, so 153 of 191 tools are marked read-only, 38 write, and only 3 destructive. Your editor shows cleaner tool names and knows which tools only read.
- **Best-in-class dashboard redesign.** Light mode is now the default (dark is the toggle), with an executive KPI band, an AI-efficiency panel, a what-changed digest, forecast-vs-budget, a saved-dashboards gallery, verified-savings visibility, and provider/date-range controls. The AI Analyst now keeps conversation context, and the what-changed digest is XSS-hardened.
- **Clearer re-auth for expired Azure/GCP sessions.** An expired SSO/OAuth token now tells you how to log back in for that provider instead of surfacing a raw SDK error.
- **First-run polish.** The API-key prompt notes keys are stored in your OS keychain and never sent anywhere; a `uvx` run tells you how to keep nable installed (`uv tool install nable`); and a real connection ends with a come-back nudge.
- **The AI analyst no longer leaks internal tool or function names** into its answers.

## 0.8.171

Upgrade prompt no longer advertises features that are currently free.

With the AI/agent features on the temporary free hold (0.8.168), the Pro upsell
shown when you hit a still-gated feature was still listing Budget Guard, the
Ledger, remediation, and commitment recommendations as paid unlocks. It now skips
any feature that is currently free, so the pitch only lists what actually needs
Pro. Found in the post-swing review.

## 0.8.170

A $0 cash bill no longer reads as free.

When an AWS account is running on Activate (or other promotional) credits, the
cost summary now volunteers the true burn without you having to ask: "Cash bill
$0, but you burned $434 of AWS usage this month. Credits covered $434 (100%).
Your steady-state bill is about $434/mo once the credits run out," plus a runway
estimate when credits are declining. It only appears when credits are materially
covering the bill, so a normal cash-paying account sees nothing extra. The credit
query is cached per account, so it does not add a Cost Explorer round-trip to
every summary. This is the first piece of the burn-comprehension view: gross vs
effective vs cash, surfaced where you already look.

## 0.8.169

When your session expires, nable tells you to log in, not to re-setup.

An expired SSO or MFA session now returns "log back in and ask again", naming the
profile and giving the exact `aws sso login --profile X` command, instead of the
old "re-run finops setup aws". Your account stays configured: nable stored a
profile reference, so once you log back in, the next query just works, no
reconfiguration. Also catches SSO-token expiry, which previously slipped through
as a generic error.

## 0.8.168

The AI and agent features are free for now.

While we get the first users fully set up, the agent team (Budget Guard, the
Ledger), remediation PRs, forecasting, proactive alerts, commitment
recommendations, and AI unit economics all run free. Pricing for them is being
decided separately. This is a deliberate, reversible hold: everything stays
wired the way it was, one flag re-gates it when the paid model ships. Propose-only
is unchanged: the agents still never execute on their own.

## 0.8.167

Honor AWS_PROFILE for account naming, and never store expiring keys.

`AWS_PROFILE=crosstx-mfa finops setup aws` now names the account `crosstx-mfa`,
not `aws-822638974044`. When credentials resolve through the default chain, nable
records the AWS_PROFILE you exported and stores that profile reference, not the
temporary session keys. So a workload account you don't own (no settable alias,
MFA-gated) keeps the name you gave it, and when the session expires nable simply
re-resolves the profile next run and asks you to log in again rather than holding
stale keys. You can list and query these accounts by name with list_aws_accounts.

## 0.8.166

Connected accounts use your profile name, not a bare account id.

When an account has no readable IAM account alias (the common case for an SSO
role, which usually lacks iam:ListAccountAliases), nable was naming it
aws-822638974044. It now falls back to the SSO / CLI profile name you already
use, so accounts read as `fd-sapro` instead of `aws-822638974044`. Order is:
account alias, then profile name, then aws-<account_id>.

## 0.8.165

No more "a keychain cannot be found" popup, and clearer credential messaging.

- On macOS, when there is no login keychain (an altered $HOME, a sandbox, or a
  hardened setup), the OS pops a blocking "a keychain cannot be found to store
  X" modal the instant keyring is called, and catching the Python exception does
  not stop it. nable now checks for the login keychain first and, if it is
  missing, uses its signed file store instead of touching the keychain. The
  trial store (license.py) and the credential vault (vault.py) both carry the
  guard. FINOPS_NO_KEYRING=1 still forces the file-only path everywhere.
- Docs and the site FAQ now say plainly: connecting AWS or GCP by SSO login or
  CLI profile stores no secret at all, nable only references it. Only keys you
  paste directly are encrypted in the OS keyring. This corrects copy that read
  as "nable puts your cloud credentials in your keychain" to security-conscious
  users who keep an empty ~/.aws/credentials and only SSO profiles.

## 0.8.164

AWS Identity Center (SSO) profiles are no longer dropped in silence.

Detection probes each profile with STS GetCallerIdentity, which throws for an SSO
profile whose token is not currently valid, so an Identity-Center-only account
never surfaced and read as "nable only checks ~/.aws/credentials" (real user
report). Now nable finds SSO profiles in ~/.aws/config that are configured but
not logged in, and surfaces them with the exact `aws sso login --profile X`
command, in both connect_aws (in your editor) and `finops setup aws`. Log in,
call connect again, and the account appears. Both the modern sso_session and the
legacy sso_start_url formats are detected; the sso_account_id is read from config
so the account shows even before you log in.

## 0.8.163

One command to a populated dashboard.

- New `finops serve --demo` (so `uvx nable serve --demo` works cold): serves the
  fully populated sample dashboard with auth off and opens your browser. Demo is
  forced, so a machine with a real account connected still shows the sample bill,
  which also makes it the demo-recording path.
- Terraform preflight fix: the untagged-resource check now unions keys across
  tags/tags_all/labels. AWS provider default_tags land in tags_all, so shops
  setting owner/team org-wide were falsely flagged on every resource.

## 0.8.162

Self-hostable dashboard, packaged.

- `FINOPS_DEMO_MODE=1 finops serve` now shows a fully populated dashboard with no
  cloud account connected: month-to-date spend, a projected total, a FinOps
  score, ranked savings opportunities, and the spend trend. Previously demo mode
  populated the MCP tools but left the web dashboard on the empty "connect an
  account" state, so anyone trying it before connecting saw nothing. Demo still
  yields to real data the moment a provider is configured.
- New `docker-compose.selfhost.yml`: a single-container, SQLite, no-Postgres path
  to run the dashboard on a laptop or homelab box. `docker compose -f
  docker-compose.selfhost.yml up -d`, credentials mount read-only, generated
  dashboard password printed to the logs. The full `docker-compose.yml` (TLS,
  SSO, Postgres, control plane) stays for team deployments.
- The public GHCR image now builds for `linux/arm64` as well as `amd64`, so a
  Raspberry Pi or Apple Silicon box pulls it natively.
- README and docs/DEPLOY.md gained a "run it on a server (Docker)" section with a
  one-command demo and the committed dashboard screenshot.

## 0.8.161

Practitioner-driven guard and preflight refinements.

Straight from a platform practitioner describing how their team actually runs
agents ("auto-execute idempotent actions in staging, production still requires
human approval" and "letting an agent tag resources with cost center and owner
avoided billing surprises"):

- The Budget Guard hook now recognizes a production context. A reversible
  mutation aimed at prod (kubectl -n prod, terraform with a prod var, etc.)
  gets a confirm instead of passing silently; staging stays zero-friction.
  Word-boundary matching so "product" never trips it; patterns overridable via
  FINOPS_GUARD_PROD_PATTERNS (set to "off" to disable).
- The Terraform preflight flags newly created resources that support tags but
  carry no owner/cost-attribution tag (owner, cost_center, team, ...), so
  unattributed spend is caught before apply instead of on the bill. Resources
  whose schema has no tags field are never flagged, so untaggable types produce
  no noise.
- Heartbeats now carry the running version, so build freshness is directly
  queryable instead of inferred from the surface tag's absence.

## 0.8.160

Connection-aware tool surface: the model only sees tools you can actually use.

nable advertised every registered tool to the model in every conversation, and
those definitions ride in the model's context on every message: ~44,500 tokens of
recurring overhead for the default 165-tool surface, and models pick tools worse
as the list grows. Now the advertised list is filtered by what this machine has
actually connected, from purely local signals (env vars, vault key names,
accounts.yaml, kubeconfig; cached ~30s; never the network).

- A machine with nothing connected advertises the 105 core tools (cross-provider
  cost/budget/anomaly/forecast plus the connectors), ~29,400 tokens: a 35% cut.
  An AWS-only machine advertises 132 (a 19% cut); Azure, GCP, Kubernetes,
  Databricks, Slack/Teams/Notion, and ticket tools appear only when their
  provider or integration is detected. Bedrock token tools ride the AWS account,
  so AWS alone reveals the LLM family.
- Advertisement-only: nothing is unregistered, and a hidden tool called by name
  still runs (verified against the SDK call path), so the in-chat connect flow
  cannot break. After a successful connect_aws / connect_gcp / connect_azure the
  server re-detects and nudges the client with tools/list_changed; a restart
  also refreshes.
- FINOPS_ALL_TOOLS=1 (the existing escape hatch) and demo mode advertise
  everything.
- Every tool is mapped to exactly one family and a completeness test enforces
  it, so a future tool nobody classifies fails CI instead of silently
  always-advertising.

## 0.8.159

Stale-build users now see the upgrade nudge IN CHAT, not just stderr.

Funnel diagnosis (PostHog, 7 days): ~97% of active machines are running builds
older than 0.8.141, so almost none of this month's onboarding work reaches them.
The staleness self-check already existed but only wrote to a stderr log, which no
human sees inside an editor, so the one channel meant to rescue stale users was
silent.

Now the server startup check stashes the note and the tool wrapper surfaces it on
the first tool result of a session (once per session, only when a newer build
exists): "nable X is out (you are on Y). To upgrade run `finops upgrade` (or `uvx
finops-mcp upgrade` if not found), then restart your editor." The uvx fallback
matters because most editor users launched via uvx and have no `finops` on PATH.
No network in the hot path (the note is computed by the existing background
thread), airgap/no-telemetry honored.

## 0.8.158

The scanner long tail goes parallel.

Continues 0.8.157's audit across the remaining serial scanners:

- Idle scan: one batched describe_volumes per 500 volumes instead of one call per
  stopped instance, and load balancer tags fetched 20 ARNs per call instead of one
  per LB. Per-LB target-health checks (no batch API exists) run through a bounded
  pool. A failed health check counts as healthy so unknown state is never flagged
  idle, and one bad LB no longer aborts the whole region's scan.
- Spot adoption: regions scan concurrently instead of paying the sum of every
  region's latency.
- EFS cross-AZ audit: the async tool ran blocking boto3 serially, which both
  serialized regions and froze the MCP event loop for the whole scan. Each region
  now runs in a thread via asyncio.gather.

Already parallel and left alone: idle's region fan-out, the public IPv4 and
CloudWatch alarm audits, and the provider layer from 0.8.62.

## 0.8.157

Performance audit: parallel scans, no more laptop hangs, a 2.6x faster suite.

- Rightsizing's CloudWatch fallback no longer walks regions x instances serially
  (a 100-instance fleet was 100+ sequential CloudWatch round-trips). Instance
  discovery runs per-region in parallel and CPU metric fetches run through a
  bounded worker pool. An instance whose metrics fail to load is treated as
  fully utilized, so unknown utilization can never be recommended for downsizing.
- GCP project_ids() no longer hangs ~9s on machines with no GCP credentials:
  google.auth's GCE metadata probe (3s x retries) is skipped unless a local ADC
  file or an explicit project env exists, bounded to 1s when it does happen, and
  the answer is cached for the process. Several GCP tools call this per request.
- Contributor DX: the test suite drops from ~42s to ~16s. Web-server test
  teardowns no longer wait on serve_forever's 0.5s poll (26 tests x 0.5s), a
  unit test no longer does a live GitHub org sweep on dev boxes with a real
  GITHUB_TOKEN, and a suite-wide conftest guard strips ambient service
  credentials so that class of leak cannot return.

## 0.8.156

The agent team is Pro. Free stays read-only: talk to your bill.

- New tier boundary, enforced: Budget Guard (check_action_policy + the guard
  hook), the Savings Analyst's drafting (generate_terraform_tag_fixes joins the
  already-gated PR tools), and the Ledger's learning loop (mark acted-on, verify
  savings, the learned approval profile) all require Pro. Free keeps every
  read-only surface: cost queries, anomalies, rightsizing findings, the savings
  ledger view, and the estimate_change_cost preflight.
- The guard hook fails open on the free tier and on any license error: a lapsed
  license can never block someone's terminal. `finops guard install` says
  plainly that the hook stays silent until Pro is active.
- New: get_agent_team MCP tool + `finops agents` CLI. One compact view of the
  three agents, what each does, its status on this install (active / needs
  setup / pro required), and the exact next command: guard install, set a
  budget, connect a cloud, or record a first decision. Ledger warmth
  (COLD/WARMING/WARM) shown so "why isn't nable learning" answers itself.
- Free users hitting a gated tool get one compact payload: what it does, the
  agent-team pitch, the upgrade URL, and the in-chat activate path.
- Pricing surfaces aligned: Dev = "Talk to your bill, read-only"; Pro = the
  agent team (Budget Guard, Savings Analyst, the Ledger) on the site and in the
  structured-data offers.

## 0.8.155

Agent 1 (Budget Guard): the action gate now learns from what you approve.

First of the three agentic pieces. check_action_policy's allow/block/escalate gate
was static (a human-authored allowlist + budget threshold). It now folds in this
customer's decision history: if you habitually decline a kind of action, an action
policy would ALLOW is tightened to ESCALATE so a human confirms it; actions you
habitually approve get a confidence note. This is agent cost-control that learns
from the actions you take, fusing the budget gate with the learning ledger.

Safety invariant (tested): learning is a one-way ratchet toward caution. It can
tighten ALLOW to ESCALATE, but it can NEVER loosen a BLOCK or ESCALATE into ALLOW,
so it can never make an agent act more aggressively than the static policy permits.
The learning is deterministic math over the local ledger, no LLM loop, so it stays
propose-only and token-free.

## 0.8.154

Demo mode now shows the genuine-savings judgment.

The get_rightsizing_recommendations demo fixture was still the old flat "here are
2 underutilized boxes, $828/mo" shape. It now mirrors the real output: per-rec
verdict/score/why/action, savings priced on the customer's real rate (a 22%
effective discount), and the headline that sells the product, $889/mo of raw
"underutilized" collapsing to $218/mo of genuine savings once burst, memory-bound,
and the real rate are accounted for. So a prospect poking the demo sees the
judgment, not a generic list.

## 0.8.153

Savings are now priced on the customer's real rates, not list price.

New shared effective-savings layer (effective_savings.py) that every savings tool
can route through, so a saving is what the customer would actually save on their
environment and their discounts:

- Measured effective rate first: reuses rate_detector (derived from the customer's
  CUR or Cost Explorer, amortized-vs-list), per-service, and already blends in EDP
  / private pricing / negotiated rates that no free recommender sees.
- Commitment coverage as a fallback when no rate data exists. Critically these are
  not stacked: the amortized effective rate already includes the RI/SP discount, so
  applying coverage on top would double-count.
- List price as the last resort, clearly labelled low-confidence with a prompt to
  connect CUR for exact rates.

Rightsizing routes through it. get_rightsizing_recommendations now returns
genuine_monthly_savings priced on real rates plus a pricing_basis block
(effective_discount_pct, rate_source, commitment_coverage_pct, per-row basis +
confidence counts). Token cost unchanged. Same pattern is ready to extend to idle,
Graviton, spot, RDS/ECS, and the audit tools next.

## 0.8.152

Rightsizing now judges genuine savings, not just underutilization.

First pass of deepening existing tools into proprietary reasoning. get_rightsizing_
recommendations used to hand back "this instance is underutilized, here's the
on-demand savings", the same commodity signal every cloud vendor ships free. It now
scores every recommendation against the reasons a rightsizing call is usually wrong
and returns a verdict (genuine_savings / review / likely_false_positive), a 0-100
score, and a one-line rationale:

- Burst/peak guard: low average with high peaks is a workload that needs headroom,
  not a downsize (measured peaks only, so Compute Optimizer's unknown-peak is never
  mistaken for a 0% peak).
- Memory-bound guard: idle CPU with high memory means a CPU downsize starves RAM.
- Commitment coverage: on-demand savings estimates are discounted by the account's
  actual Reserved Instance + Savings Plan coverage, so a downsize on a committed
  instance is not counted as a saving that is already paid for. New top-level
  genuine_monthly_savings reflects the discount.
- Magnitude: trivial changes are demoted on the real (adjusted) dollar figure.

Token cost held flat: the verbose per-row title/description strings were dropped for
the compact verdict/score/why/action, and commitment coverage is fetched once,
cached ~15 min, off-thread, and degrades silently if Cost Explorer is unavailable.
Fixed a dead upgrade nudge that read a key the summary never returned.

## 0.8.151

Security audit pass across the whole codebase, one dependency floor raised.

- cryptography floor raised from >=42.0.0 to >=48.0.1 (48.0.0 has
  GHSA-537c-gmf6-5ccf; fresh installs already resolved past it, the floor now
  guarantees it).
- Audited clean, no changes needed: zero hardcoded secrets in tree or git
  history; all 7 CI workflows SHA-pinned with no pull_request_target; no
  shell=True, eval, exec, pickle, or unsafe yaml anywhere; all SQL parameterized;
  all subprocess calls list-args; TLS verification never disabled; vault and
  accounts files chmod 600; dashboard requires a password by default with
  separate full vs read-only session stores; Slack bot is Socket Mode (no public
  endpoint); outbound hosts are exactly the provider APIs plus opt-out telemetry.

## 0.8.150

The CLI front door: grouped help and did-you-mean.

- finops --help no longer prints a flat wall of 45 subcommands with connectors
  first. Commands render in 8 groups with "start here" (welcome, connect, doctor,
  tools, serve, upgrade) at the top. Self-healing: a future command nobody assigns
  to a group auto-renders under "other" instead of vanishing, and a test flags it.
- A typo'd command gets "unknown command 'welcom'. Did you mean: welcome?" instead
  of argparse dumping all 45 choices in one line.
- iam-template and vault gained the help text they were missing.

## 0.8.149

doctor stops saying "all checks passed" when nothing is connected.

Full-terminal DX audit follow-up. `finops doctor` with zero providers connected
reported "Status: all checks passed" and told the user to restart Claude and ask
about their costs, a question that returns no data at that point. The verdict and
next step now branch on the one thing that gates value: a connected provider.
Unconnected machines get "healthy, but no cloud account is connected yet" and the
exact connect commands (terminal and in-chat).

Also verified in the same audit, no changes needed: all 45 subcommand --help
screens work, Ctrl-C mid-wizard exits without a traceback, `finops serve` prints
its URL and auto-generated password with clear overrides, `finops connect`'s
ambient key scan lists per-provider key URLs, and empty states (vault, profile)
all carry a next step.

## 0.8.148

DX audit: every "not configured" error now points in-chat, not at the terminal.

A live first-run audit found the worst possible contradiction at the exact spot a
freshly wired-in user lands: ask your first cost question with nothing connected
and the error said "Run 'uvx finops-mcp setup' in your terminal ... then restart
your AI client" while the connect hint beside it said "connect in-chat, no
terminal needed." The model repeats the error field, so new users were being sent
back to the terminal-and-restart flow that connect_aws (0.8.140) removed.

- All 27 stale error strings across server.py rewritten: cost tools, AWS tools,
  GCP tools, provider status, vault note, digest message. They now lead with the
  in-chat connect (connect_aws / connect_gcp / connect_azure) and offer
  'uvx nable' as the terminal alternative. No more "restart your AI client."
- The connect hint no longer claims "this is sample data" when it rides on an
  error response with no data attached.
- Dashboard (server_web) empty-state command modernized to 'uvx nable'.

## 0.8.147

Whole-org AWS onboarding in one StackSet, not one grant per account.

- New org StackSet template (iam_setup.org_stackset_template, rendered to
  templates/aws-org-finops-role.yaml): a strictly read-only role deployed to every
  member account at once via a service-managed StackSet, trusting the management
  account. Same least-privilege action set as the single-account role, no write or
  AssumeRole permissions. Auto-deploys to future accounts too.
- finops setup aws --org rebuilt: identifies the payer account, writes the template
  locally, prints the exact create-stack-set / create-stack-instances commands (with
  your account id and org root filled in), then discovers and registers every account
  and verifies the role actually assumes in one, so a missing or still-provisioning
  role surfaces immediately instead of as silent empty scans.
- Reminder in the flow: org-wide COST needs none of this (the payer's Cost Explorer
  already sees every linked account); the role is only for per-account resource scans.

## 0.8.146

First-run activation: catch SSO creds, and stop defaulting to "skip."

PostHog showed the wizard is the wall (199 open it, ~45 finish, 4 connect). Two
first-run fixes, both in the welcome flow:

- Ambient AWS probe timeout raised from 3s to 6s. 3s was too tight for an AWS SSO
  token refresh, so real credentials read as "none" and the user fell through to
  the connect menu instead of seeing their real bill. 6s catches SSO while staying
  bounded (the "Checking..." line is on screen, so it is not a silent hang).
- The no-ambient-creds connect menu no longer defaults to "Skip for now." Pressing
  Enter now takes the AWS connect path; skipping is a deliberate choice. The old
  default made not-connecting the path of least resistance.

No fake data was added: the flow still leads with a real ambient scan and refuses
to show invented numbers.

## 0.8.145

Activate Pro in the editor, no terminal, no restart.

- New activate_pro tool: paste your license key from the receipt email into Claude
  or Cursor and say "activate my license." nable validates it offline, stores it
  locally, and unlocks Pro in the same session immediately. This works because the
  tool runs inside the running MCP server process: store_license clears the cached
  status and get_status re-reads, so the paid plan is live on the next call with no
  editor restart. The old flow (activate in a separate terminal, then restart)
  couldn't do that. The license is still the offline signed key, so the local-first
  no-egress promise is intact.
- Receipt email now leads with the in-editor path (paste the key, ask nable to
  activate), with the terminal commands as the alternative.

## 0.8.144

Green CI and a cleaner README.

- Fix a flaky-on-CI test: the two heartbeat-surface tests asserted on a patched
  module-global `ping`, which cross-test ordering could leave pointing elsewhere
  on Linux CI (passed locally, failed on CI). Extracted the surface logic into a
  pure `_startup_surface()` and test that directly, no telemetry-send dependency.
  Behavior unchanged.
- README: tighter, cleaner intro and description. Same claims, less clutter.

## 0.8.143

Fix the real issue behind 0.8.142: connect_azure no longer routes the Azure
secret through the model.

- connect_azure used to take the Cloud Shell output (which contains the Azure
  client secret) as a tool argument. For the model to fill that argument the
  secret has to be pasted into the chat, which sends it to the model provider and
  any MCP intermediary, breaking nable's local-first, no-egress promise. 0.8.142
  only stopped the secret echoing in a local error string; it missed the actual
  exposure.
- connect_azure now takes no arguments and never accepts the secret. It returns
  the Cloud Shell script and directs you to finish the connect in your own
  terminal with `finops setup azure`, which encrypts the secret into your local
  vault. The model never sees it. It also reports when Azure is already connected.
- connect_aws and connect_gcp were already correct here: they read credentials
  already on the machine, so nothing sensitive ever passes through the model.

## 0.8.142

Security hardening from a scoped audit of the new connect tools.

- connect_azure no longer interpolates a raw store exception into the response.
  That path handles the Azure client secret, so it now returns the exception type
  only, never a raw message that could echo the secret back. No leak was found
  (the audit log never records tool arguments and telemetry sends only the error
  type), this closes the theoretical echo path as defense in depth.

## 0.8.141

Connect any provider in-chat, and start measuring the "ran it but never used it" cliff.

- connect_gcp: in-client Google Cloud connect, same detect-then-confirm shape as
  connect_aws. No-arg call lists the open billing accounts your local gcloud /
  GOOGLE_APPLICATION_CREDENTIALS can see; billing_account_id connects one and
  auto-discovers the BigQuery export. Local-only, never mutates GCP.
- connect_azure: Azure has no local ambient credentials, so this returns the
  Azure Cloud Shell one-paste script (creates a read-only service principal in
  your own tenant) and connects when you paste the single line it prints back.
  nable never runs the script; you run it in your Cloud Shell.
- The unconnected-cost-tool hint now points at all three connect tools, not just
  AWS.
- Heartbeat now carries a 'surface' tag (cli vs mcp_server) so the machines that
  start nable but never call a tool can be split into "ran the CLI once, never
  wired it in" vs "wired into a client, never asked it anything." The fixes
  differ, so we measure before guessing.
- The MCP server now tells the model to proactively offer nable when the user
  mentions a cloud bill or cost, and to offer an in-chat connect when nothing is
  connected, targeting the wired-but-never-used segment.

## 0.8.140

Connect an AWS account from inside your MCP client, no terminal.

The biggest activation leak was that connecting a cloud account required leaving
Claude/Cursor for the terminal wizard, and until you connected, cost tools quietly
returned sample data that looked real, so people never knew to connect.

- New connect_aws tool: detect-then-confirm and local-only. Call it with no
  arguments to see the AWS accounts whose credentials already exist on this
  machine (verified via STS, nothing stored); call it again with account_id to
  connect one. It never creates, modifies, or deletes anything in AWS, and
  credentials stay local.
- Cost tools now flag sample data. When no account is connected, every cost tool
  adds a clear "this is sample data, call connect_aws to see your real numbers"
  hint instead of passing off the demo dataset as real, and records the event
  once per session so the "used a tool but never connected" wall is visible in
  the funnel.
- A named-profile or role connect now correctly counts as connected (it writes
  accounts.yaml but sets no credential env var), so demo data steps aside the
  moment you connect, not only on an access-key connect.

## 0.8.139

More of the OpenCost wiring.

- get_kubernetes_namespace_breakdown now flows through OpenCost when it is
  connected (it already delegated to get_kubernetes_costs); the OpenCost path
  now honors the namespace filter instead of returning every namespace.
- New connect_opencost tool: tells you whether nable is reading real-rate costs
  from OpenCost, and if not, gives the exact copy-paste steps to deploy OpenCost
  and point nable at it. Propose-only: it returns instructions and reads the
  OpenCost API, it never deploys or changes anything in your cluster.

## 0.8.138

OpenCost as a Kubernetes cost source. When you run OpenCost (the CNCF project)
in your cluster and set NABLE_OPENCOST_URL, nable reads its Allocation API and
returns real-rate cost per namespace, including GPU, network, and PV storage,
the things nable's built-in list-price allocator does not price. OpenCost is a
data source here, like Cost Explorer or Datadog; nable adds the agent interface,
remediation, and the verify loop on top, and only ever reads OpenCost.

When OpenCost is not set or not reachable, get_kubernetes_costs falls back to the
built-in zero-setup estimate, now tagged is_estimate with a note that it is list
price and does not cover GPU. So you keep "works with no install" and get real
numbers when OpenCost is present, and the response always says which one you got.

Never fabricate a dollar for a resource we cannot price. Two paths used to emit
a made-up $0.10/hr when an instance type was missing from the price table, which
on a large or GPU instance is off by 100x, and a wrong number that looks real is
worse than an honest "cost unknown".

- idle RDS: an unknown DB class is now left unpriced (savings null, flagged
  unpriced, severity unknown) instead of costed at $0.10/hr. The idle signal
  (no connections) is measured and still surfaces; get_idle_rds_instances counts
  unpriced instances and marks the total a floor.
- Kubernetes node cost: an unknown node type is now excluded and reported under
  unpriced_nodes with cost_is_floor set, instead of silently costed at $0.10/hr.
  Added modern GPU and accelerator on-demand prices (p5/p4de, g5 full family, g6,
  g6e, Trainium, Inferentia) so the common case is priced, not defaulted.

Pre-deploy estimators (terraform_estimate, PR estimator) are unchanged: list
price with fallbacks is correct for hypotheticals, where there is no real bill.

Richer per-account learning signal, so the recommend-and-learn loop has more to
compound on as real accounts use it.

- Approval profile: nable now learns the dollar size and resource types you
  actually act on versus dismiss, not just how often per source. It exposes an
  approval_floor_usd (the 25th percentile of what you have acted on) so a
  recommendation far below what you normally approve can rank lower for you.
  Sparse-data safe: the floor stays unset until there are enough decisions, and
  business-reason dismissals are excluded. Surfaced in get_recommendation_learning.
- Stronger dismiss capture: dismiss_recommendation now nudges for the reason (it
  is what the learning loop runs on), echoes the categorized reason, and tells you
  when a business reason will not be held against that recommendation type. A
  dismissal with no reason gets a gentle nudge to add one.

Still propose-only and single-tenant: this only produces a signal a ranker reads,
it never mutates anything, and it reads only this install's own ledger.

Closes the verify-and-learn loop, the part that turns "here is a list of
maybes" into proven, banked savings.

- Learning now ranks recommendations. get_savings_summary and
  run_full_cost_audit read the per-account track record (how often a
  recommendation type actually gets acted on and how close its predicted
  savings landed to the measured result) and demote or annotate low-yield
  sources, leading with what has paid off on your account. It stays
  propose-only: ordering and annotation change, spend numbers never do, and
  nothing is hidden. On a cold ledger it degrades to plain dollar ordering.
- Verifiers broadened past EC2 rightsizing and idle cleanup: added a
  read-only Graviton verifier (confirms the instance moved to an arm64
  family) and recorded Graviton scans to the ledger so they can be banked.
- Verified banked savings is now the hero number in get_nable_roi and
  verify_savings, the money that actually left the bill, distinct from
  predicted. Fixed an accuracy bug where a verified row missing its measured
  value counted its estimate as banked, overstating the figure.

Also lands the first piece of the watchdog: a read-only spend x utilization
correlator that ranks underutilized resources and prepares (never executes)
the fix. It is dormant foundation, nothing schedules it or pushes yet, and
there is no auto-execute path. Design in internal/watchdog-design.md.

Two things: pricing-name coherence and scan speed.

Pricing: the $25 tier is now called "Pro" everywhere. The product still had
~20 in-app strings (nudges, license errors, docstrings) plus several website
pages calling it "Team plan" while the license and main pricing page said
"Pro." Same price, two names. All unified to Pro; the $1,000 tier's stray
"Team" references corrected to "Startups." No price or model change, only the
name. (The organizational "team" concept, cost-by-team, team scorecards,
shared-Postgres "team mode", is untouched.)

Speed: five scanners that walked AWS regions one at a time now scan them
concurrently, so a multi-region account pays the slowest region instead of the
sum of all of them. Covers Graviton, RDS manual snapshots, EBS snapshot
replication, non-prod scheduling, and the idle-resource scan that runs during
onboarding's first-value moment (it was hitting its 10s cap and showing partial
data on wide accounts). Graviton also stops re-calling STS once per region.

## 0.8.133

Fix from a comprehensive security audit: resource names and tags (Kubernetes
namespaces/releases, EC2/EBS Name tags) are set by whoever has tag or deploy
access in a shared account or cluster, not by nable. They were spliced
unescaped into Jira/Linear/GitHub ticket titles and bodies, and returned
uncapped in tool output, a prompt-injection vector if that text is later
read back into an LLM context. Now stripped of control characters, capped
at 256 characters, and ticket bodies that quote resource metadata carry an
explicit note that it's data, not instructions.

## 0.8.132

`run_full_cost_audit` was missing the two waste categories a plain EC2+RDS
account is most likely to actually have: idle/orphaned resources (unattached
EBS volumes, unused Elastic IPs, old snapshots, stopped EC2, idle load
balancers) and idle RDS instances with no connections in 14 days. A bare
account running "find waste" got a report built from Graviton, Lambda,
S3, Textract, and similar scanners that legitimately found nothing, with no
signal that the two most basic categories were never in the sweep. Both are
now part of the full audit.

## 0.8.131

Fixes from an independent dogfooding review: the Team-plan upgrade nudge
that cites real savings found so far is now prefixed so it never reads as
an audit finding. The Bedrock model-routing tool now returns a top-level
`savings_ceiling_caveat` next to its headline savings number, since a
price-ratio ceiling sitting unqualified next to real dollar figures invited
treating it as a firm plan. `list_idle_resources` now says up front, in
both the docstring and the response, that it only covers 5 resource types
and points to the tools that cover RDS, DocumentDB, Kendra, and Textract,
so a clean scan there isn't mistaken for a clean account. The onboarding
budget save also now logs the real exception on failure instead of
swallowing it silently.

## 0.8.130

Polished the setup flow's visual language: the welcome banner's color
palette (bold/dim/status colors, a fixed-width rule) now carries through
every prompt, not just the banner, and the "3 steps" status column lines
up on the same character offset for every row instead of drifting per label
length.

## 0.8.129

Azure connect now matches AWS and GCP: `finops setup azure` opens Cloud Shell
(already signed in, no local az CLI needed), you paste one generated script
in, and paste one line back. It creates a read-only service principal and
assigns Cost Management Reader, Reader, and Monitoring Reader across every
subscription automatically, replacing three manual `az role assignment`
commands per subscription. Manual service-principal entry and device-code
flow are still available as fallbacks.

## 0.8.128

Fixes MCP Registry publishing, which had silently failed since 0.8.125: the
server.json description exceeded the registry's 100-character limit, so the
registry froze at 0.8.124 while PyPI kept releasing. Description shortened, a
test now guards the limit, and this release catches the registry back up.

## 0.8.127

audit_duplicate_spend now also flags Databricks + Snowflake running at once,
a third cluster alongside LLM inference paths and managed search. Also fixes
a real bug: an invalid provider name passed to get_cost_summary silently
returned every connected provider's spend instead of an error; it now errors
cleanly.

## 0.8.126

New tool: audit_duplicate_spend. Flags spend on two services or providers
doing the same job at once, the kind of waste a plain cost breakdown never
surfaces because every line item looks legitimate alone. Covers duplicate LLM
inference paths (e.g. AWS Bedrock Claude plus a direct Anthropic API key) and
duplicate managed search/retrieval (Kendra plus OpenSearch). Always a
"worth a look" flag, never a precise savings claim.

## 0.8.125

The AWS one-click connect (no local credentials needed) now asks for a single
pasted value instead of two. The CloudFormation stack's Outputs tab has a new
NableSetupPaste entry combining the access key and secret; the setup wizard
accepts it as one paste and falls back to the original two-field entry only if
it doesn't parse. The MCP registry listing also got a fuller description and
an icon.

## 0.8.124

nable never touches the OS keychain when FINOPS_NO_KEYRING=1 is set (also
implied by FINOPS_AIRGAP=1). Use it in CI, tests, demos and any ephemeral
environment: the vault master key and trial state resolve from files only, so
macOS never shows a keychain password prompt and your real recovery key is
never read or rewritten by a scratch run. The test suite now ships with a
global in-memory keyring stub, so developing nable itself no longer prompts
either.

## 0.8.123

Role-based access now reaches SSO sessions on hosted instances. Map your IdP
groups to nable roles with FINOPS_SSO_ADMIN_GROUPS, FINOPS_SSO_ANALYST_GROUPS,
and FINOPS_SSO_VIEWER_GROUPS, and the dashboard agent enforces each session's
ceiling: an analyst login cannot run admin-only tools. Fully backward
compatible: with no mapping configured, SSO behavior is unchanged, so upgrading
cannot lock anyone out. FINOPS_SSO_GROUPS_CLAIM and FINOPS_SSO_DEFAULT_ROLE
tune the claim name and the unmapped-user role.

## 0.8.122

nable now tells you when you are running an old build. A capped, airgap-aware
version check surfaces one line in the welcome flow and the server startup log
when a newer release exists, ending a silent-staleness trap where the uvx
launcher could resolve a five-week-old build on Python 3.10 machines (the
launcher package is fixed too; it now requires Python 3.11+ like the product).
Also fixes a scheduler lock collision where two instances with different
databases on one machine shared a lock and one silently stopped sending
digests and anomaly alerts.

## 0.8.121

The agent guardrail got a hardening pass. It now catches destroy hidden behind
the apply verb (terraform apply -destroy), pulumi destroy, eksctl delete, and
S3/GCS bucket wipes (aws s3 rb/rm, gsutil rm), all one-way doors that
previously slipped through. The shell hook and the check_action_policy tool
now agree: plain terraform apply is allowed by default in both, with budget
escalation intact, where the tool previously blocked what the hook allowed.
And finops guard install writes a hook command that actually exists for uvx
installs instead of failing on every agent command. Clearer errors on
malformed terraform plans, and guard status now points non-Claude-Code agents
at the check_action_policy tool.

## 0.8.120

Faster to value, lighter in your context window. Anomaly detection now works on
day one: nable seeds its baselines from your Cost Explorer history instead of
waiting a week for snapshots. After your first bill renders, nable suggests
three questions tailored to your account's actual shape. A new
nable_setup_status tool lets your AI agent finish your setup for you, without a
secret ever passing through chat. And 27 rarely-used tools no longer load by
default, cutting roughly 25k tokens of tool definitions from every session
(their capabilities remain in the full audit; FINOPS_ALL_TOOLS=1 restores
them).

## 0.8.119

Hosting credits are wired end to end on the software side. A Stripe credit
purchase now records a grant on your customer record, and the new `finops
credits` command applies it to the instance: grants stack within the month,
expire at the period roll, and arm the managed-AI meter on their own. The
dashboard warns in the chat itself once 80% of the month's allowance is used,
so the stop at zero is never a surprise. Upgrade links from in-product nudges
now carry attribution tags so we can see which moments actually convert.

## 0.8.118

Numbers you can defend. The Textract non-prod finding now headlines the
conservative floor of its savings range instead of the best case, with the full
range stated alongside, and that same floor flows through the dashboard, the
savings ledger, and upgrade math. Slack/Teams alerts now page on cost spikes;
routine cost drops are recorded and queryable but no longer page (a
high-severity drop still does, since something may have stopped running;
FINOPS_ALERT_DROPS tunes this). Anomaly summaries separate spikes from drops.
And scan_waste_patterns, benchmark_costs, and forecast_costs no longer require
an account id; nable resolves the connected account automatically.

## 0.8.117

Every tool is now fully documented. All 183 MCP tools describe their parameters
and include example queries, which helps your AI client pick the right tool and
fill its arguments correctly, and completes the description-quality pass started
in 0.8.116. A CI check now blocks any new tool from shipping with a bare
description. The web tool reference is regenerated from the improved docs.

## 0.8.116

Audits got twice as cheap to read. Waste-audit findings carried repeated
boilerplate (the same why/remediation on every resource, empty fields, a
pricing note per finding); the guidance now lives once per category in a
playbooks map and empty fields are dropped, halving tokens per finding, so the
same response budget returns roughly twice the findings. Tool descriptions for
several housekeeping tools were rewritten, with a test that stops new tools
shipping bare ones. And upgrade nudges now cite the deduplicated savings
ledger, so the ROI number in the pitch matches the one in the report.

## 0.8.115

Multi-provider cost answers stay lean as you scale. Cross-provider queries used to
inline every service of every provider, so at ~18 connected providers a single
answer ballooned toward 5k tokens. Now each provider shows its top services and
rolls the rest into a total, cutting the payload ~40% at 18 providers with totals
unchanged. Latency was already flat (the provider fan-out runs concurrently);
this fixes the token cost. Single-provider queries keep full detail.

## 0.8.114

Removed GitHub and PagerDuty as cost connectors. They report usage, not dollars,
so they always showed \$0 and added a line that looked broken rather than any real
cost signal. GitHub ticketing and PR comments are unaffected (separate feature),
and you can still capture GitHub/PagerDuty spend from their invoice emails via
fetch_invoice_emails.

## 0.8.113

Cleaner cost categories and clearer connect-time expectations. Observability
tools (Datadog, New Relic, PagerDuty) and developer tools (GitHub) now get their
own FOCUS service categories instead of landing in a catch-all "Other". And the
providers that report usage rather than dollars now say so when you connect them:
PagerDuty and GitHub explain where the dollar figure comes from, and New Relic
prompts for your contract rates so it can show real dollars instead of $0.

## 0.8.112

Cross-cloud commitment reporting now catches GCP. The FOCUS normalizer detected
AWS Savings Plans and Azure reservations but missed GCP committed-use discounts
whenever the billing export omitted the coded credit type. It now reads the
credit name too, so a GCP CUD is labeled as reliably as the other two and shows
up when you group spend by commitment. The saving already reached effective cost;
this fixes the label.

## 0.8.111

Faster on big orgs. Tag attribution compiles its rules once instead of re-sorting
them for every cost line, and the AWS Organizations reporting path (org rollup,
top-spending accounts, account anomalies, weekly digest) is now read-through
cached like the rest of the cost data. Previously those reporting calls re-hit
Cost Explorer every time, so one session could pay for the same org query several
times over. No behavior change, just fewer API calls and less repeated work.

## 0.8.110

GCP goes deeper. New `get_gcp_recommendations` pulls Google's native Recommender
API: machine-type rightsizing, committed-use-discount buys, Cloud SQL
idle/overprovisioned, Cloud Run cost tuning, and idle VMs/disks/IPs/images,
priced against your real SKU rates instead of list-price estimates. It
complements the resource scanner (`audit_gcp_waste`): the scanner covers you on
day one with read scope; the Recommender API adds depth once Google has ~8 days
of usage. Findings sort by monthly savings and follow the same propose-only
trust model. Needs the Recommender API enabled and `roles/recommender.viewer`.

## 0.8.109

Connect everything in minutes. New `finops connect` scans this machine for
provider credentials (environment, gcloud, gh, ~/.modal.toml,
~/.databrickscfg) and connects them all in one keystroke. GCP setup is now
detect-and-confirm like AWS: it finds gcloud/ADC credentials, discovers your
billing accounts and BigQuery export automatically, no service-account JSON
scavenger hunt. Every paste-a-key wizard now links the exact page where the
key lives, and the welcome flow offers whatever else is on your machine
right after your first bill renders.

## 0.8.108

Accuracy fixes from a platform audit: the savings ledger no longer
double-counts recommendations (the "potential savings" total was inflated
by legacy duplicate rows), cost summaries no longer mislabel an active
account as zero-spend, forecast_costs works without an explicit account id,
and upgrade copy says "$25/mo flat" not "per seat".

## 0.8.107

Pro is now $25/mo ($250/yr, two months free), down from $100. New checkout
links and every price surface updated; Startups is unchanged.

## 0.8.106

The guardrail installs itself, and the docs finally show all 182 tools.

- `finops guard install`: a Claude Code hook that auto-checks every
  infra-mutating command (terraform destroy, kubectl delete,
  terminate-instances, commitment purchases) against your policy before the
  agent runs it. Ask on one-way doors, deny out-of-allowlist actions, silent
  on everything else. Advisory only; nable never executes.
- Tool reference: getnable.com/tools.html lists all 182 MCP tools, searchable,
  generated from source on every release so it cannot drift.
- Terminal URLs (one-click AWS key, docs) are now real clickable hyperlinks
  in iTerm2, VS Code, kitty, and WezTerm.

## 0.8.105

Real data or nothing: the first run never invents numbers.

### Changed
- **The guided onboarding no longer falls back to a sample bill.** Before, a user
  who skipped the credential step, or whose scan came up empty, was shown nable on
  made-up example numbers. Now that path shows an honest empty state ("No numbers
  yet, on purpose") and the fastest way to a real one: the one-click read-only AWS
  key when it is published, plus `finops setup aws` / `finops setup openai`. No toy
  figures ever land in front of someone evaluating the product. `finops welcome
  --demo` still exists as an explicit, clearly-labeled sample walkthrough for
  anyone who wants it.

## 0.8.104

Smarter first run: setup now ends by offering a budget your agents respect.

### Added
- **Post-scan budget step in onboarding.** After the first-run value moment shows
  a real spend number, nable offers to set a monthly budget seeded from that
  number (about 15% headroom, rounded to a clean figure). It heads off the
  find-out-the-hard-way bill and, more to the point, sets the number every agent
  checks against before it acts. The closing line points at `check_action_policy`
  and `check_budget_status`, so an agent builder sees the spend-control story on
  day one instead of in a docs page. Interactive only, skippable with `n`, and it
  never prompts a returning user who already has a total budget.

## 0.8.103

First-run diagnostic fixes: the value moment no longer hangs, and the package metadata is honest again.

### Fixed
- **The first-run value moment no longer hangs.** The headline spend number was
  computed in under a second but printed only after three optional scans (idle
  resources, AI-spend plan, LLM bill) that ran serially with wall-clock caps
  summing to ~45s. A real new user could stare at "Scanning..." for up to ~40s.
  The headline now prints immediately, and the optional scans run concurrently
  (added wait is the slowest single scan, ~10s, not their sum). Demo mode hid
  this, which is why it kept slipping past.
- **`finops doctor` no longer reads the OS keychain on every run.** It now
  resolves the vault master key in the vault's own order (env, then the 0600
  `vault.key` file, then the keyring), so on a file-first install it reports the
  key correctly without touching (or, on macOS, prompting for) the keychain.
- **Friendlier Snowflake missing-dependency error.** A slim install now gets
  "Run: pip install 'finops-mcp[snowflake]'" instead of a raw ModuleNotFoundError,
  and the setup wizard folds the `snowflake` extra into the pinned launch command
  when Snowflake is connected.
- **`__version__` was stale (0.8.101) while the package was 0.8.102.** Now in sync.
- Retired "plain English" from the first-run wizard screen, the finance persona,
  and the dashboard sandbox (the earlier scrub was web-only).
- Corrected tool count (165/160+ to 180+) and plugin version (0.8.77) in the
  Claude plugin and marketplace manifests, fixed a description typo, and replaced
  the inaccurate "credentials stay in your OS keychain" with "on your machine."

## 0.8.102

The keychain-prompt fix and the FOCUS long tail: one normalized cost dataset across clouds, SaaS and AI.

### Fixed
- **No more recurring macOS credential prompts.** Every license check used to
  read the trial date from the OS keychain and rewrite it, which recreated the
  item, reset its ACL, and made macOS re-prompt on every session ("python wants
  to access system.cache.prefs"). The signed trial file is now the primary
  store and the keychain is written exactly once, at creation. The vault master
  key is likewise resolved from a 0600 key file first, with the keyring as the
  durable recovery copy, so version upgrades no longer prompt either. Set
  `FINOPS_VAULT_KEYCHAIN_ONLY=1` to keep the key exclusively in the keychain.
  The trial keychain entry is renamed to an honest `nable-trial` and migrates
  automatically.

### Added
- **FOCUS 2.0 across the usage-based long tail.** Snowflake, Datadog, MongoDB
  Atlas, New Relic, Databricks, Vercel, Langfuse, Cloudflare, PagerDuty, GitHub
  and Twilio now normalize into the same FOCUS 2.0 records as AWS, Azure and
  GCP, via one generic translator. `get_focus_costs` and `slice_costs` query
  all of them in a single shape.
- **LLM/AI spend in the unified dataset.** OpenAI, Anthropic, OpenRouter and
  LiteLLM spend joins the FOCUS dataset, one record per model with token counts
  and request volume preserved as tags. Bedrock and Vertex are excluded from
  the merge since they already arrive through the AWS and GCP exports, so
  nothing is double-counted. Filter with `provider="openai"` or `provider="ai"`.
- **Agent cost-control gate.** Agents can call `check_action_policy` and
  `estimate_change_cost` before applying a change, getting an allow, block or
  escalate answer against your budgets and policies plus a cheaper path when
  one exists.

### Hardened
- FOCUS translators degrade safely on hostile provider data: non-finite costs
  are clamped, malformed gateway responses drop fields instead of records, and
  internal per-provider payloads no longer leak into `get_llm_costs` responses.

## 0.8.101

Hardening pass: credentials at rest, role enforcement on hosted boxes, and a safer fleet and build pipeline.

### Security
- **The vault master key can live off the data volume.** Hosted deployments can
  now supply `FINOPS_VAULT_KEY` from the host environment, so the Fernet key no
  longer has to sit in the same `/data` volume as the encrypted `vault.db`. A
  leaked or snapshotted data volume is then useless on its own.
  `deploy/provision-tenant.sh` generates one per tenant. Existing boxes are
  unaffected: a blank key keeps the previous self-managed key-file behavior.
- **Role enforcement now works on a single-tenant box.** `require_role` honors an
  explicitly attached identity even in permissive SQLite mode, and defaults to
  admin when none is attached, so the box owner can never be locked out. The
  dashboard agent attaches the session's role, and a control-plane analyst login
  gets a real analyst ceiling instead of silent admin.
- **Public image hardening.** `.dockerignore` now excludes `*.db`, `*.key`,
  `*.pem`, `.finops`, and `tenants/`, so no local vault or tenant secret can be
  baked into the published image.

### Fixed
- **Fleet updates fail loudly on a misconfigured fleet.** `deploy/fleet-update.sh`
  preflights that at least one tagged box is reachable via SSM and errors instead
  of dispatching a silent no-op when the per-box role or tag is missing.

### Added
- **CI guard against stale web bundles.** A new workflow rebuilds `web/app.js` and
  `web/tweaks-panel.js` from their JSX with a pinned esbuild and fails if the
  committed bundle is out of date. The pre-commit hook is pinned to the same
  version so the two never disagree.

## 0.8.100

The OS keychain is read once per process, not every few minutes.

### Fixed
- **No more repeated macOS Keychain prompts.** `Vault.default()` and the license
  trial check read the OS keychain on every call, so a long-running server
  re-read it constantly and macOS re-prompted ("python wants to use your
  confidential information") every few minutes. Both now cache the master key and
  the trial date in-process and read the keychain at most once per session. Click
  "Always Allow" on the first prompt and it stays quiet.

## 0.8.99

Audit fixes: tool loading, share links, doctor, and the serve dashboard.

### Fixed
- **MCP tool loading.** The startup banner printed to stdout on the server path,
  the same channel as the JSON-RPC handshake, so a strict MCP client could load
  zero nable tools. The banner now goes to stderr and stdout stays clean.
- **`finops serve` showed $0 for Azure, GCP, and SaaS.** The serve process never
  hydrated the vault into the environment, so providers that read credentials
  from env looked disconnected. It now hydrates and uses the full connector set.
- **Read-only share links are read-only again.** The `/view` flag was injected
  after the page scripts ran, so the "View only" badge never showed and the Ask
  composer stayed live. It is injected in the head now, before the scripts run.
- **`finops doctor` no longer reports "Cost Explorer: ✓" on a real error.** A
  throttle, an expired token, or a network failure was treated as healthy. It
  now reports "could not verify" and never green on an unconfirmed error.
- **The Bedrock cost probe can't hang.** The STS auth check had no timeout; it
  now bounds connect and read and skips Bedrock cleanly on failure.

### Changed
- **A legible "no AI key" message.** The dashboard Ask and the Slack bot now say
  to set `ANTHROPIC_API_KEY` and where to get one, instead of a vague guess.
- **Airgap covers the AI assistant.** `FINOPS_AIRGAP=1` now disables the agent
  (which would otherwise send query results to Anthropic), and SECURITY.md names
  the two egress paths (the assistant and anonymous telemetry) directly.
- **Dashboard polish.** A fresh account reads "not scored" instead of a false
  "healthy", "New view" pre-fills an editable prompt instead of auto-sending,
  and a long answer shows a "still working" note instead of static dots.
- Server error responses (SSO, `/api/data`, mark-done) are generic to the client
  and logged in full server-side, no raw exceptions or account identifiers.
- Docs now state Python 3.11+ (the package requires 3.11), not 3.10.

## 0.8.98

The clean dashboard redesign goes live.

### Dashboard
- **The redesign is now the dashboard, not a mockup.** A left sidebar carries the
  workspace: Dashboards (Cost overview, New view), an Agents group (cost investigation,
  rightsizing, idle cleanup, anomalies, commitments), chat History, and a single-tenant
  security card. The main view opens on a greeting that leads with what nable found
  ("nable found $X/mo to save"), icon-tile metric cards with trend pills, a spend-trend
  chart beside an Ask panel, and a savings-opportunities table.
- **A favicon.** The browser tab showed a generic globe; it now carries the nable mark.
- The agents, the Ask-panel suggestion chips, and New view each open a focused Ask
  session. Review on an opportunity opens it in the agent to draft the change.
- All of it rides the real /api/data wiring: charts, scorecard, opportunities, pinned
  views, and in-session history are unchanged underneath the new design.

## 0.8.97

The dashboard, rebuilt around the agent.

### Dashboard
- **Opportunities-first opening.** Leads with what nable found ("Savings nable found
  $X/mo") and an honest realized counter, instead of a raw cost table. Realized is $0
  on day one, so the opportunity is the value shown first.
- **The sidebar is the AI spine.** A Workspace group, an Agents group (cost
  investigation, rightsizing, idle cleanup, anomalies, commitments) that each launch a
  focused Ask session, and a chat History group.
- **Onboarding checklist** that auto-checks what's already set up (provider connected,
  business context) and hands the rest to the agent, collapsed to a one-line nudge.
- **Cleaner craft.** Surfaced metric cards with icon tiles, one tight metric row
  instead of a sprawling grid, the left rail dropped, tighter panel spacing.
- Fixed a history-click bug that fired a brand-new chat instead of loading the question.
- The 0.8.96 logo edit reached only the fallback copy of the dashboard; it now lands in
  the served file (static/dashboard.html).

## 0.8.96

Faster answers, sharper cost accuracy, a security fix, and managed single-tenant hosting.

### Performance
- **The agent runs its tool calls in parallel.** A question that needs several cost
  lookups used to run them one after another, each a slow Cost Explorer round-trip.
  They now run concurrently, so multi-tool answers come back faster.
- **Cost data is cached to disk, not just memory.** A restart, a redeploy, or the
  next day's first query serves the prior fetch instead of re-hitting Cost Explorer.
  Best-effort: any disk problem falls back to a normal fetch, never to stale numbers.
- Concurrent fetch in the cost-per-commit path and parallel Cost Explorer calls in
  tag-coverage analysis.

### Cost accuracy
- **Bedrock no longer reports $0.** An exact-match SERVICE filter missed Bedrock's
  per-model line items; spend is attributed by service name now.
- **Textract waste no longer inflates the "unknown" bucket N times.** The per-tag
  breakdown resets its buckets correctly.
- Fixed a 30-day-sum bug in cost totals and a GitHub timestamp key mismatch.

### Agent
- **Spend questions get the number, not a waste audit.** "What did we spend this
  month?" now leads with the total and top services instead of pivoting to a savings
  pitch.

### Security
- **Blocked git-ref argument injection (RCE) in the PR tools** and hardened the GCP
  attribution SQL against unsanitized label keys.

### Hosting (managed single-tenant)
- **Closed the deploy gaps found in the first live single-tenant deploy** and pass
  the Anthropic key plus managed-AI budget through to the instance, so the hosted Ask
  tab works.
- Graceful shutdown on SIGTERM so a hosted box survives `docker stop` and restarts.
- Real icon and wordmark logo in the hosted dashboard topbar.

### Site
- Marketing-only front page with the demo front and center; Pricing and FAQ moved to
  /pricing. Centered, consistent layout, Architecture and Security collapsed into
  tabs, and a plain-language overview atop the docs.

### Fixes
- Side-effect-free `--help`, better `finops login` error handling, and genericized
  customer names in tool docstring examples.

## 0.8.95

Login-first activation everywhere.

### Activation
- **Pro-gated tools now point to `finops login`, not a license key.** When a free
  account hits a Pro feature in Claude or Cursor, the upgrade prompt reads "already
  subscribed? sign in: finops login" instead of asking for a key to paste.
- The post-purchase email leads with `finops login` (enter your email, paste the
  6-digit code), keeping manual key activation as a fallback.

## 0.8.94

One-step Pro activation, and managed-AI credits that reset monthly.

### Activation
- **New `finops login` (and `finops logout`): sign in by email, no license key to
  copy.** Enter the email you bought Pro with, paste the 6-digit code we send, and
  nable stores the license locally so the server picks it up automatically. The key
  never has to be copied, pasted, or remembered. `finops logout` removes it.
- `check_license` now reads the license stored by `finops login` from the local
  vault when `FINOPS_LICENSE_KEY` is unset; an explicit env var still wins (CI,
  power users). Validation stays fully offline against the bundled public key.

### Billing
- **Managed-AI credits are use-it-or-lose-it.** The monthly allowance no longer
  carries forward; the ledger resets each period. This backs the credit-based
  hosting add-on (Pro 500 credits, Startups 10,000), billed on top of the flat plan.

## 0.8.93

The policy-bounded guardrail (advisory): an agent can ask "should I apply this?"

### Agent-native
- **New `check_action_policy` tool: an advisory allow / block / escalate gate.**
  Describe a remediation action (rightsizing, idle_cleanup, purchase_commitment, and
  the like) plus the cost change, and nable checks it against a human-authored policy.
  Reversible, allowlisted, in-budget actions return `allow`; one-way doors (delete,
  terminate, buy a commitment) and over-budget changes return `escalate`; disallowed
  action types return `block`. It composes the cost preflight with the policy gate.
- **Advisory only, propose-only intact.** nable returns advice; a human approves and
  applies. It never auto-executes. The auto-execute relaxation (B2) is a separate,
  explicit decision and is deliberately not built.
- New `policy.py` (pure, tested): door classification (two-way vs one-way),
  `evaluate_action_gate`, and `load_policy` with env overrides
  (`FINOPS_POLICY_MAX_AUTO_USD`, `FINOPS_POLICY_ALLOWED_ACTIONS`). 16 new tests; full
  suite 1091 passed.

## 0.8.92

The agent-native on-ramp: a cost preflight agents call before they act.

### Agent-native
- **New `estimate_change_cost` tool: cost preflight with a machine verdict.** Call it
  before applying an infra change (a Terraform plan, a `helm diff`, or a known monthly
  delta) to get `ok` / `warn` / `over_budget` / `no_budget` plus the monthly and annual
  cost delta and the budget headroom. Read-only: it estimates and checks against your
  budget, it never applies anything. Wraps the existing Terraform/Helm estimators and
  the budget enforcer, and is the seed of the policy-bounded guardrail.
- **New `agent` persona for concise, structured output.** Automated callers get terse,
  machine-readable responses instead of human prose. Activate per-process with
  `FINOPS_PERSONA=agent` in the server env (env wins over the config file) or
  `finops config --persona agent`.

## 0.8.91

AI engineering report now works for teams that commit straight to main.

### AI unit economics
- **`get_ai_engineering_report` attributes commits, not just merged PRs.** It only
  looked at merged pull requests, so a repo that pushes directly to `main` (no PRs)
  showed zero AI output even with hundreds of model-authored commits. The model
  trailer ("Co-Authored-By: Claude Opus 4.8 ...") lives in the commit message, so
  commits attribute exactly like PRs do, by model, sized high/medium/low, joined to
  spend for a **cost per commit**.
- **New `unit` argument**: `"pr"`, `"commit"`, or `"auto"` (default). Auto uses PRs
  when the repo has any in the window, else commits, so PR-shops and commit-to-main
  shops both work. The unit actually used comes back in the report's `unit` field.
- Commit sizing uses the GitHub GraphQL history (message + additions/deletions +
  author in one call per 100 commits), so every commit is counted and cost-per-commit
  divides spend by the true count, not a truncated sample.

## 0.8.90

Onboarding fixes from launch-day dogfooding.

### Install
- **`uvx nable` no longer dies on a missing cryptography wheel.** Python 3.10 is the
  one supported version without a prebuilt `cryptography` wheel, so on a 3.10-default
  machine (an Anaconda base, an old system Python) uv fell back to compiling it from
  source and crashed on any arch or toolchain mismatch. Bump `requires-python` to
  `>=3.11` so uv resolves to a 3.11+ interpreter that has wheels. If Python downloads
  are disabled in your uv config, `uvx --python 3.12 nable` forces a good interpreter.

### Setup wizard
- **The closing message now matches the provider you just connected.** It was
  hardcoded to "ask what are my AWS costs" after every connector; connect GitHub and
  it now suggests "what has my AI coding shipped, by model?", connect Slack and it
  says alerts will post to Slack, and so on.
- **Next-step command hints adapt to how you launched nable.** `serve` and `setup`
  hints print as `uvx nable …` for a uvx run (no `finops` on PATH) and `finops …`
  for a pip install.

## 0.8.89

Onboarding seamlessness. The hero command finally launches the good flow, and the
first run can no longer crash or dead-end.

### Onboarding
- **`uvx nable` now runs the guided welcome flow**, not a persona quiz plus a
  26-provider menu. Bare `finops` routes to `finops welcome` (ambient-credential
  scan, value moment, never dead-ends); the full provider menu stays behind the
  explicit `finops setup`. The best onboarding was already built, new users just
  weren't being pointed at it.
- **The value moment can no longer crash the flow.** `_show_value_moment` now
  swallows a failed import (for example a broken or arch-mismatched native
  dependency) or any scan error and degrades to the demo number plus the setup
  close, instead of a raw traceback at the moment the user expects their first
  figure.
- **Next-step hints match how you launched nable.** A `uvx nable` run is
  ephemeral, so `finops doctor` would be "command not found". The welcome flow now
  prints `uvx nable doctor` for uvx users and `finops doctor` for pip installs.
- **No log noise on the first line.** The license status check dropped from INFO
  to debug, so onboarding no longer opens with `INFO License: ... license.py:436`
  before the banner.

### Release hygiene
- Sync `server.json` and the Claude Code plugin pin to the package version (they
  drifted at 0.8.88), so registry and plugin installs never point at a stale
  release. The suite fails if they drift again.

## 0.8.88

Tighten the free tier. Free was handing over the continuous, acting, cross-cloud,
forecasting, and AI-unit-economics surface: the whole product minus a few buttons.
This draws the pull/push line. Free answers when you ask. Pro runs for you.

### Licensing
- **Five new Pro gates** behind `require_pro`: `alerts` (proactive alert policies
  and scheduled push), `forecasting` (cost, Azure, and LLM projections),
  `ai_unit_economics` (cost per PR by model, AI KPIs, the GitHub
  engineering-attribution report), `remediation` (drafting rightsizing and
  terraform-tag PRs), and `cross_cloud` (the unified compare-providers and
  total-spend-all-sources view). 19 tools gate on these.
- **The first value moment stays free.** Cost queries, anomaly detection,
  rightsizing findings, single-provider views, and AI spend totals are never
  gated. Activation is the bottleneck, not generosity: free is connect, ask, see
  a real dollar figure; Pro is it keeps watching, acts, and unifies across clouds.
- **Demo mode unlocks everything.** `require_pro` short-circuits when `is_demo()`
  is true, so the product still demos in full to anyone evaluating it. Gating only
  bites real free-tier accounts.

## 0.8.87

Hardening from a full adversarial audit of the 0.8.86 work.

### Connectors
- **Anthropic Cost API never reports a truncated total as authoritative.** If
  pagination hits the page cap it falls back to the estimate (and logs it) rather
  than returning a partial sum as billed dollars. Undated cost buckets are skipped
  so the daily breakdown and the total stay consistent.

### AI KPIs
- **No more fabricated "F, no cache hits".** A dollars-only Cost API result (no
  token counts) now falls through to the honest "no token-level data" note instead
  of being graded as zero cache usage.

### Hosting and deploy (single-tenant)
- **docker-compose:** persist data into the mounted volume (`FINOPS_DATA_DIR=/data`,
  it was writing to the container home and losing everything on rebuild); bind the
  raw app port to loopback by default so only Caddy's 443 is public; map the
  operator-facing `FINOPS_DATABASE_URL` to the `DATABASE_URL` the app reads so
  team/RBAC mode actually engages.
- **server:** `FINOPS_REQUIRE_AUTH=1` now hard-forbids an unauthenticated dashboard
  even when the password is set to "off".
- **provisioning:** validate the slug/domain, force `chmod 600` on the tenant env
  on every run, pin the EC2 deploy to a release tag (not main HEAD), and document
  revoking the customer's cloud key on offboarding.

### Wizard
- Fix the AWS `provider_connected` telemetry that mislabeled the auth method after
  the one-click menu was renumbered.

## 0.8.86

Anthropic costs now come from the actual billed Cost API, not estimates.

### Connectors
- **Anthropic Cost API.** Anthropic released the organization Cost API
  (`/v1/organizations/cost_report`). nable now pulls actual billed dollars from it
  instead of estimating from token counts × list prices. It activates
  automatically when an Anthropic Admin key is configured (the setup wizard
  collects it) and falls back to the usage-based estimate otherwise. Token-based
  KPIs (cache hit rate, context-window use) keep working, enriched from the
  Usage API.

### Deploy
- **Single-tenant hosted provisioning (AWS EC2).** Hand-cranked runbook plus a
  helper to stand up a managed single-tenant instance per customer, with
  control-plane env wiring (`FINOPS_INSTANCE_ID`, `FINOPS_CONTROL_PLANE_SECRET`)
  for one-click login from the getnable.com account. See docs/PROVISIONING.md.

## 0.8.85

Easier AWS connect: one-click CloudFormation in the setup wizard.

### CLI
- **One-click read-only AWS key.** The wizard's AWS step now offers "One-click
  CloudFormation" alongside paste-a-key and SSO. It opens the AWS console with a
  read-only stack pre-loaded; you click Create, copy the access key from the
  stack Outputs, and paste it back. Collapses the credential step (the spot most
  people abandoned) from a dozen console clicks to two copy-pastes, and it works
  even with no AWS credentials configured locally. The wizard also records which
  connect method you pick (`aws_connect_method`) so we can see which one converts.

## 0.8.84

Fix: no more telemetry log noise in the setup wizard.

### CLI
- **Quieter `uvx nable` setup.** The interactive wizard silenced the AWS SDK and
  the scheduler but not the HTTP client, so `httpx` logged every anonymous
  telemetry POST ("HTTP Request: POST .../capture/") straight into the prompts,
  including on top of "Write config?". The wizard now lowers `httpx`/`httpcore`/
  `urllib3`/`posthog` to WARNING the way `finops welcome` already did. Telemetry
  is unchanged; only the stray log line is gone.

## 0.8.83

The dashboard, reborn: full-screen, true black, and it builds views for you.

### Dashboard
- **Full-screen, advanced-AI redesign.** The Ask tab now fills the screen like a
  real AI console (composer pinned at the bottom, a calm thinking state, crisp
  message rows). The palette is true black, dark-only, and the rigid card grid
  gives way to a flowing layout where panels float on the black with varied
  rhythm.
- **Ask to build a view.** Ask the cost console for a slice ("spend by team this
  quarter") and it pins a live card to your dashboard with no reload, plus a
  managed-AI usage meter per turn for credit billing.
- **Sleek copilot voice.** The chat (and the Slack bot) drop the emoji bullets,
  "TL;DR" headers, and em dashes for a sharp senior-analyst voice: severity in
  plain words, resource ids in backticks.

## 0.8.82

Fix: the dashboard Ask tab works on a default install.

### Dashboard
- **The in-browser cost copilot no longer needs an extra.** The Ask tab calls the
  Anthropic SDK directly, but `anthropic` was only in the `slack` and
  `pr-comments` extras, so a plain `uvx nable serve` returned "nable isn't fully
  set up yet" even with `ANTHROPIC_API_KEY` set. The SDK is now a core dependency
  (it is light: pure Python on httpx and pydantic, both already core), so the chat
  works out of the box once you pass your key.

## 0.8.81

The dashboard, rebuilt.

### Dashboard
- **Full visual redesign of `finops serve` / `nable serve`.** Rebuilt on the Cold
  Graphite design system: dark locked by default, Geist Mono tabular numbers as
  the hero of every metric, ice-blue accents, hairline borders, the proper radius
  scale. KPI cards, charts, the efficiency scorecard, and savings opportunities
  are now instrument-grade, and the Ask tab is a terminal-style cost console with
  a proposed-action card (Approve / Dismiss) instead of generic chat bubbles. All
  data binding is unchanged: this is a restyle, not a behavior change.

## 0.8.80

Fix: the visual dashboard was missing from pip and uvx installs.

### Dashboard
- **`finops serve` / `nable serve` now actually renders.** The bundled dashboard
  template (`static/dashboard.html`) was matched by an over-broad `.gitignore`
  rule, so hatchling's VCS file selection dropped it from the wheel. Every pip or
  uvx install got the fallback "Dashboard template missing" page instead of the
  dashboard. The template is now force-included in the wheel, with a build check
  so it cannot silently drop again.

## 0.8.79

Faster cold start.

### Install and onboarding
- **Slimmer default install.** The Azure and Google Cloud SDKs (and Google's
  grpcio/protobuf chain) are no longer core dependencies. They moved to
  `finops-mcp[azure]` and `finops-mcp[gcp]` extras, so an AWS-only install (the
  common path) downloads far fewer packages and the first cold `uvx` launch is
  much faster. The SDKs are imported lazily and provider detection is env-var
  only, so the AWS path never touches them. The setup wizard folds the right
  extra into the launch command automatically when you connect Azure or GCP, and
  `finops-mcp[all]` still pulls everything. Also synced the Claude Code plugin
  pin (it had lagged at 0.8.77).

## 0.8.78

One command to install.

### Install and onboarding
- **`uvx finops-mcp` is the whole command now.** Run it in a terminal and it
  launches the onboarding wizard; an MCP client (Claude Desktop, Cursor) running
  it over stdio still gets the server. Any subcommand routes to the CLI too, so
  `uvx finops-mcp setup`, `uvx finops-mcp doctor`, and `uvx finops-mcp welcome
  --demo` all work. No more `uvx --python 3.12 --from finops-mcp finops welcome`.
  The site, docs, and README now lead with the short command; the MCP config the
  wizard writes keeps its pinned managed Python for reproducibility.

## 0.8.77

Deep GCP audits, plus a round of security hardening.

### GCP
- **`audit_gcp_waste`.** First resource-level GCP audit: unattached persistent
  disks, reserved static IPs that are not in use, snapshots past an age
  threshold, and idle VMs (CPU joined from Cloud Monitoring). Findings come back
  sorted by estimated monthly savings with by-category, by-severity and
  by-project rollups. Set `GCP_PROJECT_IDS` (the setup wizard now prompts for it)
  to enable it; needs `roles/compute.viewer` and `roles/monitoring.viewer`.

### Security
- **SSO callback hardening.** Removed the unsigned-state escape hatch (state is
  always signature-verified now) and re-validate the post-login redirect to
  same-site paths, closing an account and license-key takeover via open redirect.
- **demo-ask fails closed** when Vercel KV is unset, so the live model never runs
  without a durable cross-instance cost cap.
- **Export path confinement.** `export_cost_report_csv` confines writes to your
  home or temp dir and refuses dotfile targets.
- **Supply chain.** Every GitHub Action is pinned to a commit SHA, `mcp-publisher`
  is pinned and SHA256-verified before it runs, and the trial clock signs with a
  dedicated key.

### Install and onboarding
- **Python 3.10+ is explicit now.** The README, SLACK.md, DEPLOY.md and the plugin
  and editor READMEs state the requirement and decode the cryptic
  `No matching distribution found` pip error (it means your Python is older than
  3.10). A stdlib preflight guard fails every console entry point with a clear
  message on an older interpreter, and `finops doctor` reports the running Python.
- **`finops serve` is secure by default.** It binds `127.0.0.1` instead of
  `0.0.0.0`, so a laptop run never opens a LAN port unprompted; add `--host 0.0.0.0`
  (still password-protected) to share it with your team. It flushes the
  auto-generated password before blocking, so it is visible under a pipe or process
  manager, and skips the LAN-IP probe on a local run.
- **The dashboard tells the truth.** A connected provider whose fetch fails (expired
  token, AccessDenied) now surfaces the error instead of showing a green badge over
  $0.
- **Slack bot tier surfaces before setup.** `finops setup slack` shows your
  Team/trial status up front (the conversational bot is Team-only, with a trial),
  checks the `slack_bolt` dependency instead of letting `finops-slack` crash, and
  every printed `finops-mcp[slack]` install command is quoted so it works in zsh.
- **Brand and font.** The dashboard and login page now use Bricolage Grotesque,
  self-hosted with no external font request, and the MCP server self-reports as
  `nable`.

## 0.8.76

Onboarding instrumentation and a faster ambient connect, aimed at the activation
wall (105 wizard starts, 5 provider connects). Now we can see exactly where people
drop, and the credential-detection step never hangs.

### Activation
- **Step-level funnel events.** The AWS connect flow now emits a `setup_step` event
  at each stage: connect opened, ambient probe done (with candidate count), ambient
  confirmed/declined, no-ambient-creds, manual opened, method selected, one-click
  offered, connect attempted, verify failed. The flow previously fired only start and
  success, so the ~95% who abandoned mid-wizard were invisible.
- **Failed manual connects now report.** A credential that fails verification emits
  `provider_connect_failed` instead of silently returning, so broken-key drop-offs are
  finally measurable.
- **Ambient detection is parallel and time-capped.** `_detect_aws_candidates` probed
  each AWS profile sequentially with multi-second timeouts and no global cap, so a
  machine with several profiles (or an expiring SSO token, or firewalled IMDS) stalled
  onboarding for 30s or more. Probes now run concurrently under a hard 4-second
  deadline, so detect-then-connect stays fast and never freezes. Named profiles are
  still preferred; the default chain is deduped against them.

Full suite: 829 passed.

## 0.8.75

The AI cost moat: optimize, forecast, and monitor token spend, including committed
contracts. Visibility is table stakes; this release moves nable to the layer where
the defensibility is. Plus a stack-tailored "what can you do?" so a connected user
actually discovers the 160+ tools.

### AI commitments & contracts
- **Reserved-Instance analysis for tokens.** A new commitment engine optimizes spend
  against committed AI contracts: prepaid credits, Azure OpenAI PTUs, AWS Bedrock
  Provisioned Throughput, and enterprise rate cards. For each it reports coverage,
  utilization, your effective $/Mtok versus on-demand, break-even, a right-size
  recommendation, and runway, priced against your actual negotiated terms, not list.
  With no contract configured it tells you whether your spend is high and stable
  enough to justify buying one. Tool: `get_llm_commitment_analysis`. Configure
  contracts via `FINOPS_AI_CONTRACTS` or `~/.finops-mcp/ai_contracts.json`, which
  stay on your machine.

### AI forecast & monitor
- **Token-spend forecasting with an exhaustion date.** Projects the AI bill,
  month-over-month growth, and the day your credits or commitment run out, using the
  per-account Holt-Winters forecaster. Tool: `forecast_llm_costs`.
- **Daily token-spend monitor.** Watches for spend spikes and commitment contracts
  needing attention (under-utilized capacity, enterprise minimum shortfall, expiring
  commitment), with a Slack alert and self-healing dedup. Tool: `get_ai_spend_monitor`,
  runs daily via the scheduler. Credits-to-cash stays with the existing credit job to
  avoid double-alerting.

### Discovery
- **"What can you do?" is now tailored to your stack.** It detects everything connected
  (cloud, SaaS, LLM providers, Kubernetes) and renders a capability map grouped by
  outcome, with the asks you'd actually type, the dollar impact, honest per-group tool
  counts, and the highest-value thing left to connect. Replaces a hardcoded AWS-centric
  list that missed most of the product.

### Copy
- The share card and the plugin marketplace listing no longer say "plain English"; the
  positioning is now "FinOps that lives in your AI editor."

Full suite: 822 passed.

## 0.8.74

A security pass (/cso) and a correctness pass (/debug) over the recent work, plus
onboarding polish so a connect-to-value run holds up for a real first user.

### Security
- **Removed `sts:AssumeRole` from the read-only connect key.** It's a privilege-
  escalation primitive, not a read: in an account with a role that trusts the
  account root (common), a holder of the "read-only" key could assume it and gain
  its permissions. The single-account connect never assumes a role, so it's gone,
  and `sts:Assume` is now in the over-privilege guard. The key is now strictly read.
- Corrected the CloudFormation Outputs wording: the secret access key is not "shown
  once," it persists in the stack Outputs; the description now says so and points to
  deleting the stack to revoke.

### Correctness (verified review findings)
- **Credit alarm no longer cries wolf at month start.** AWS posts promotional
  credits on a lag, so a healthy, fully-covered account looked uncovered early in
  the month and could fire a false "credits flipped to cash" alert. It now assesses
  the latest settled month, not the in-progress one.
- **OpenRouter window is end-inclusive.** It was dropping today's spend, and a
  single-day query returned empty. Also hardened the credits fallback against a
  malformed/null API response.
- **Context-window KPI no longer reports nonsense for Anthropic.** With no per-
  request data it was dividing whole-period tokens by 1 and labeling a thousands-
  of-percent figure "healthy"; it now says the data is unavailable, and Anthropic
  populates request counts when the API provides them.
- Fixed `model_sprawl` double-counting `o3-mini`/`o1-mini` as both cheap and
  expensive (substring match), a single-month credit query mislabeled as "no
  credits", a mislabeled `monthly_usd` on the blind-spot tool (now `window_usd`,
  it's a window sum), a dead success-log in the credit-check job, and a corrupt
  alert-dedup file that would re-send daily (now self-heals). Clamped a positive
  credit-clawback row so it can't produce negative coverage.

### Onboarding
- **The value moment shows the token bill, not just the cloud bill.** A user with
  both AWS and a model provider now sees their AI/LLM spend alongside cloud spend,
  the bigger number for an AI-native team and the thing no cloud dashboard shows.
- AI-native fast path: ambient `OPENAI_API_KEY`/`ANTHROPIC_API_KEY` offers an
  instant token-bill scan, plus an explicit OpenAI/Anthropic connect menu option.
- A connected model key that returns no billing data now explains it needs an admin
  key (with the exact URL), instead of dead-ending on an empty bill.
- `finops doctor` reports the license tier, so activating a key is verifiable.
- API-key entry strips wrapping quotes/whitespace and warns on a wrong-provider
  paste, instead of silently storing a broken key.

## 0.8.73

### The one-click connect key is now strictly read-only
The published CloudFormation template advertised "no create, modify, or delete
permissions of any kind" but its action list still carried `logs:PutRetentionPolicy`,
a write, left over from a never-built auto-remediation path. nable never calls it
(the log-retention feature only reads and then hands the user a CLI command to run
themselves), so it was dead permission that contradicted the read-only claim on the
exact artifact a security-minded user reads at connect time.

- Removed `logs:PutRetentionPolicy` from the connect credential. The one-click key
  and the role/Terraform templates are now 100% read (Get/Describe/List + STS auth),
  so "read-only, auditable" is defensible verbatim.
- Added `logs:Put/Create/Delete` to the over-privilege guard so a write can't creep
  back into the policy unnoticed, plus a test asserting every action in the connect
  key is a read verb.

## 0.8.72

### Onboarding: kill the no-creds connect wall
The activation funnel showed the problem plainly: ~99 machines start setup in 30
days, ~5 connect a real provider. The entire drop is at the connect step, and the
worst case is the user with no local AWS credentials, who was forced to hand-mint
an IAM key in the console.

- **One-click AWS connect is now live.** The read-only CloudFormation template is
  published, so `quick_create_available()` is true by default and `finops setup aws`
  surfaces a launch-stack link: the user clicks, creates a read-only stack, and
  pastes two outputs. No pre-existing credentials needed. This stays local-first:
  the template is a static public artifact, the keys are created in the user's own
  account, and nothing routes through nable's servers.
- **The welcome flow leads with it.** When the one-click link is available, the
  connect menu and the skip-path hint both surface "Fastest, one-click read-only
  AWS key" so a no-creds user sees the fast path immediately instead of a key
  prompt they can't satisfy. Gated on publish, so it never shows a dead link.
- **AWS CloudShell fast-path.** For a no-local-key user, the connect offer now
  points at CloudShell (already authenticated): `pip install finops-mcp && finops
  welcome` shows their real bill in seconds via ambient-credential detection, with
  nothing to mint.

## 0.8.71

### AI-native cost coverage
- **New gateway connectors: OpenRouter and LiteLLM.** OpenRouter is where a large
  share of early AI startups route token traffic (one key, 300+ models); the
  connector reads per-model cost, tokens, and requests from the activity endpoint,
  and falls back to a credits-only summary on a standard key. LiteLLM reads a
  self-hosted proxy's `/spend/logs` and aggregates spend by model and day, all on
  the user's own network. Both flow into `get_llm_costs`.
- **GPU/inference-infra connectors: Modal, Together, Replicate** (`get_gpu_infra_costs`).
  These hold the largest variable cost for model-builders. Each confirms the
  credential and reports the gate honestly (billing APIs are Team/Enterprise-only
  or omit per-range cost) rather than fabricate spend. Track these via invoice
  import until a usable usage endpoint exists.
- **`list_connected_providers` now has an `llm` category** so OpenAI, Anthropic,
  Vertex, OpenRouter, LiteLLM, Modal, Together, and Replicate are visible. They
  were previously absent from the provider list entirely.

### AI KPI engine correctness
- **OpenAI now feeds the AI KPIs, not just Anthropic.** `full_kpi_report` built its
  combined token map from `[anthropic_data]` only, and the OpenAI connector
  returned cost without tokens, so an OpenAI-heavy account (the common case) got
  empty cache, context-window, and prompt-efficiency analysis with a misleading
  "connect OpenAI with an admin key" note OpenAI could not satisfy. The OpenAI
  connector now emits `by_model_tokens` (fresh input, cache reads, request counts)
  matching the Anthropic shape, the aggregator surfaces merged per-model tokens
  across all providers, and the KPI engine consumes them. Cache analysis now works
  for OpenAI too. Guarded against double-counting Anthropic when both inputs are
  present.

### Credit cliff + AI-billing blind spots
- **AWS credit-to-cash flip detection** (`get_credit_status`). Reads Cost Explorer's
  RECORD_TYPE (Charge type) to separate gross usage, credits applied, and net cash
  per month, then detects the moment promotional credits stop covering the bill —
  the cliff where an early startup first feels cost pain, which AWS sends no native
  alert for. No CUR/Athena pipeline: works on a read-only key. Honest that AWS
  exposes no API for the remaining Activate balance, so the trend is inferred from
  observed consumption.
- **Cash-flip alarm**: a daily `credit_check` scheduler job fires a Slack alert once
  when the flip trips, deduped by month and status.
- **AI-billing blind spots** (`get_ai_billing_blind_spots`). Flags Bedrock,
  Marketplace, and SageMaker spend that bypasses AWS Cost Anomaly Detection, so a
  spike does not go unnoticed until the invoice lands.

### Setup
- Added setup-wizard entries and CLI subcommands for openrouter, litellm, modal,
  together, and replicate.

## 0.8.70

### Remediation
- **The rightsizing find -> fix -> prove loop now actually closes.** The PR pipeline
  already resolved a cloud resource ID to its Terraform address from state and
  opened a real PR with the fix, but the verification it promised in the PR body
  ("nable will auto-verify the change and record realized savings within 24h") was
  never scheduled, so it only ran if a human remembered to call `verify_savings`.
  Added a daily `auto_verify` scheduler job that re-reads the live resource and
  records the realized saving once a merged change is applied. The promise is now
  kept automatically.
- **Clearer skips.** When a recommendation can't be located in Terraform, the skip
  message now says whether no state was found (run from your IaC dir, or pass
  `resource_overrides`) or the resource isn't managed in this state, instead of a
  generic "cannot locate" line.
- Tests: locked in the auto-resolution-from-real-`tfstate` path (the defensible
  code), plus the auto-verify job wiring.

### Onboarding
- **The first-run "sample bill" no longer renders empty.** On the skip-for-now
  path, the value-moment ran `list_idle_resources` and `optimize_ai_spend`
  alongside the cost summary, but `list_idle_resources` had no demo guard, so in
  demo mode it reached for real AWS and blocked the whole scan, leaving "Here's
  nable on a sample bill" followed by nothing. Now the headline number is fetched
  first on its own wall-clock cap and always renders; the optional idle/AI scans
  run only for real accounts (no demo dataset exists for them) and each on its own
  cap, so a slow or blocking scan can never blank the number the user came for.

## 0.8.68

### Telemetry
- **`provider_connected` now fires on the ambient-credential path too.** When a
  user connects via an existing AWS profile, SSO, or the default credential chain
  (no manual key entry), the welcome flow confirms a real read and emits
  `provider_connected` with `auth_method="ambient"`. Previously only the manual
  access-key/role/profile path emitted it, so the activation metric was blind to
  everyone who connected the easy way and undercounted real connections.

## 0.8.67

### Onboarding
- **The first-run "show your bill" scan can no longer hang setup.** It was
  wrapped in a 35s asyncio timeout, but that timeout cannot fire when a blocking
  call (an SSO token refresh or a slow Cost Explorer request) pins the event
  loop, so for some credential setups the welcome flow hung forever at "Show your
  real AWS bill now?". The scan now runs in a daemon thread with a real
  wall-clock cap that returns on time regardless of blocking I/O, plus a "this
  can take up to ~30s" progress line so it never looks dead. On timeout it falls
  back gracefully; your editor config is already written by this point.

## 0.8.66

### Install reliability
- **Install and launch now pin a clean managed Python (`--python 3.12`).** On an
  Apple Silicon Mac with an x86_64 Anaconda base, uvx would source-build
  cryptography for the wrong architecture and fail ("incompatible architecture"),
  which also meant the MCP server could silently fail to start in Claude or Cursor
  for that cohort. Forcing a managed interpreter makes the build arch-native and
  isolated from any conda/system Python. Applied consistently across the install
  command, the configs the wizard writes (Claude Desktop, Cursor, Claude Code),
  the Cursor one-click deeplink, the Claude Code plugin, the README, and the docs,
  so the interpreter is cached at install time and the launch is a cache hit.

## 0.8.65

### Onboarding
- **The setup wizard now wires Cursor and Claude Code, not just Claude Desktop.**
  `finops welcome` writes `~/.cursor/mcp.json` and prints the exact
  `claude mcp add` command for Claude Code, and it reports which editors were
  actually configured instead of telling a Cursor user "you're set up" with
  nothing written. The shared config builder keeps all three clients in sync and
  never clobbers an unparseable config.
- **Restart guidance on the success screen.** MCP clients only load servers at
  startup, so the finish step now says to fully quit and reopen your editor, with
  a "you should see nable in your tool list" checkpoint.
- **Credential entry is no longer a dead end.** The auth-method menu validates
  your pick (a typo re-prompts instead of silently forcing manual key entry),
  temporary `ASIA` keys are accepted, and a no-key path exits cleanly with the
  steps to get one rather than blocking.
- **The one-click read-only key link is only shown once its template is
  published**, so the wizard never points you at a dead URL; until then it prints
  console steps. Adds the read-only-key CloudFormation template and a publish
  script.
- **Entry friction.** README lists `uv` as a prerequisite and sets the first-run
  download expectation. The `setup_wizard_started` ping is now off the critical
  path so a slow network can't stall the terminal before output.

### Telemetry
- `first_cost_query_success` no longer fires in demo mode, so the activation
  metric counts only people who saw their own real cost number.

## 0.8.64

### Security
- **The published least-privilege IAM policy is now complete.** Three
  free-tier tools (idle load balancer detection, ECR cleanup, ECS
  rightsizing) call AWS describe APIs whose actions were missing from the
  generated policy, so a credential scoped to it hit AccessDenied on those
  tools. Added the read-only actions (ELB, ECR, ECS, S3 multipart, two org
  actions) to `finops setup aws --iam-template`/`--iam-terraform` and
  `--check-scope`. Still write-free except the one documented
  `logs:PutRetentionPolicy`. Full policy published at getnable.com/iam.
- **Air-gap now covers the setup-wizard email capture.** It POSTed to
  getnable.com without checking `FINOPS_AIRGAP`; it is now gated, so air-gap
  mode truly sends nothing to any non-provider endpoint.

## 0.8.63

### Fixed
- **Demo mode now answers the headline questions.** A cold install
  (`finops welcome --demo`, no credentials) is the first thing a cautious
  trialist runs. `optimize_ai_spend` returned "No AI spend detected" there,
  hiding the AI-cost differentiator; it now runs the real optimizer over
  sample data and headlines the signature finding (input-heavy uncached
  Bedrock spend) with honestly confidence-labelled levers.
  `explain_recent_cost_drivers` returned "No providers connected"; it now
  answers with a coherent cost-change story.
- `finops --version` now works (it errored with "unrecognized arguments").
- CLI help no longer says "plain English."

## 0.8.62

### Performance
- **Cost queries drop from ~20s to the slowest single provider, repeats are
  free.** Azure and GCP connectors ran their sync SDK calls on the event
  loop, blocking every other connector; the AI-spend path fetched four
  providers serially with blocking HTTP at 10 call sites; six server loops
  queried providers one at a time; and only AWS had a cache. All connectors
  now run concurrently off the event loop with a shared 12h read-through
  cache. Measured 4x3s providers: 3.0s cold, 0ms warm.
- Hard per-provider timeout (`FINOPS_PROVIDER_TIMEOUT_S`, default 90s) so one
  hung provider API can no longer freeze a query. The Azure SDK ships with no
  timeout at all.
- AWS Cost Explorer / STS clients now set botocore connect/read timeouts;
  the defaults leaked worker threads for minutes under throttling.

### Fixed
- **Teams report delivery was silently broken.** reports.py called
  `teams.send_to_webhook`, which never existed, so every Teams report
  subscription threw and was swallowed. Implemented it (refuses non-Office
  webhook hosts) with regression tests.
- Setup wizard told buyers their license key starts with `FINOPS-1-`; real
  keys are `FINOPS-2-`. The in-product upsell branded the seven Pro features
  as "Team" and linked the $1,000 Team checkout for a $100 Pro gate; both now
  correct.
- Dashboard fetches run in parallel under the same provider timeout and reject
  requests with an unrecognized Host header (DNS-rebinding hardening,
  `FINOPS_DASHBOARD_ALLOWED_HOSTS` extends the allowlist).
- SQLite WAL/SHM sidecar files clamped to 0600 like the main db.
- Slack approval cards strip `<!channel>`/`<@user>` tokens from user-supplied
  ticket previews.

## 0.8.61

### Security
- **v1 license keys are retired.** The legacy HMAC signing secret was exposed
  in public git history, making every v1 key forgeable. v1 keys are no longer
  generated or accepted; v2 (Ed25519) keys are unaffected.

### Fixed
- **All telemetry now honors opt-out, air-gap and CI suppression.** The setup
  wizard and server sent events through a path that skipped the guards, so
  CI runs, air-gapped machines and opted-out users still pinged PostHog, and
  offline machines stalled up to 9 seconds per CLI command. The check now
  lives in the sender itself.
- `NABLE_NO_TELEMETRY=0` no longer opts out; falsy values ("0", "false",
  "no") are treated as off, matching `FINOPS_AIRGAP` parsing.
- A fast-exiting first run could mark the welcome sentinel and exit before
  the `install_completed` event was delivered, permanently uncounting that
  install. The sender now gets a short window to land.

## 0.8.60

### Fixed
- **`install_completed` telemetry now counts real installs, not automation.** It
  fired on any first CLI run, so cache-warm subprocesses, piped invocations, CI
  runners, and fresh uvx environments each logged a phantom install with a
  throwaway id, badly inflating install counts. It now only fires on an
  interactive, non-CI first run (stdin/stdout are a TTY). CI and build runners
  send no telemetry at all. A non-interactive first run is a no-op and leaves
  the first-run sentinel unset, so the first genuine human run still counts once.

## 0.8.59

### Security
- **Rotated the license signing key.** The previous Ed25519 public key shipped
  in the package paired with a private seed that had been committed to the
  public repo (in a test file), so anyone could mint valid license keys. The
  key is rotated; the leaked seed no longer validates against the bundled key,
  and a regression test fails the build if it ever does again. The test suite
  now uses its own throwaway keypair, genuinely separate from production.

## 0.8.58

### Added
- **Team plan ($1,000/mo flat, unlimited seats).** The conversational layer is
  now a paid tier: the Slack bot (questions, thread memory, RCA), chat
  remediation behind the human approval gate, and managed AI. Hard gate: the
  bot checks the license at startup and on every question; free and solo Pro
  keys get a clear upgrade message, trial keys get the full product. New
  "team" license plan with require_team gating; enterprise keys now correctly
  pass pro gates too (they previously failed the is_pro check). Pricing page
  updated: $1,000/mo or $10,000/yr, unlimited seats.

## 0.8.57

### Changed
- **Releases can no longer slow or break existing installs.** Configs written
  by the wizard now pin the exact version (`uvx finops-mcp==X`) instead of
  resolving "latest" at client startup, which could exceed Claude Desktop's
  startup timeout on the first launch after a release ("Server disconnected").
  Upgrades are now explicit: `finops upgrade` resolves the latest version,
  downloads it into the uvx cache up front, then moves the config pin, so the
  next Claude Desktop restart is instant. The Claude Code plugin pins the
  server version the same way, and the test suite fails a release that bumps
  the package without the plugin pin.
- **`finops welcome` never dead-ends, and shows value before asking for keys.**
  Onboarding analytics showed most installers skipped the credential step and
  saw nothing, then left. The first run now (1) detects an existing AWS
  credential chain and offers a one-keystroke read-only scan of your real bill,
  no setup menu; (2) if you skip or decline, still shows nable on a sample bill
  so the value lands before you leave the terminal; (3) labels demo output as
  sample data instead of claiming it scanned your account.

### Fixed
- **Onboarding can no longer hang on the ambient AWS check.** The first-run
  credential probe is capped at 3 seconds, so a firewalled IMDS endpoint or a
  stale SSO profile times out cleanly instead of freezing setup.
- **Slack thread memory no longer loses turns under concurrency.** Two quick
  @nable mentions in the same thread used to race and drop one exchange; the
  read-modify-write is now serialized per thread.
- **`finops-slack --help` works** and prints real usage instead of failing with
  a token error. The bot also prints a clear ready line on start, and warns at
  startup when no cloud provider is connected (cost questions would otherwise
  come back empty with no explanation).
- **Friendlier in-Slack errors.** A misconfigured bot tells end users "nable
  isn't fully set up yet, ask whoever installed me" instead of leaking env-var
  names, with the technical detail logged server-side.
- **Demo mode no longer leaks.** `FINOPS_DEMO` is set only for the duration of a
  sample-data scan and restored after, so it can't switch a later real scan to
  demo data in the same process.

## 0.8.56

### Added
- **The Slack bot now sees the whole platform.** A new tool bridge exposes the
  MCP server's registry to the conversational loop: 57+ tools instead of 6.
  Ask about AI spend, Kubernetes waste, commitments, team attribution, audits,
  forecasts, anything the server can answer. One source of truth, no schema
  drift, role-gated (viewer/analyst/admin) both before the model sees a tool
  and again at call time. Destructive tools and credential management are
  never bridged.
- **Real conversations.** Threads now have memory: follow-ups like "what's
  driving that?" work. Rolling window per thread, 48h TTL, DMs keep a running
  context per channel.
- **Root cause analysis on tap.** The Investigate button and "why did costs
  spike" questions route to a deeper investigation pass built on
  explain_recent_cost_drivers, reporting dollar impact, likely cause with
  evidence, alternatives, and the next step.
- **Remediation with an approval gate.** From a Slack conversation, nable can
  draft a ticket (Jira/Linear/GitHub) or a Terraform rightsizing PR. Drafts
  post a preview card with dry-run details (files, estimated $/mo). Nothing is
  filed or opened until a human with the analyst role or above clicks Approve.
  Approvals expire after 24h.
- **Tiered model routing.** Quick lookups run on Haiku, free-text questions on
  Sonnet, RCA investigations on Opus. Override with FINOPS_SLACK_MODEL or
  per-tier FINOPS_SLACK_MODEL_{SIMPLE,CHAT,RCA}. A cost tool should not burn
  Opus tokens asking what yesterday cost.
- **finops setup slack option 3: conversational bot.** Prints a paste-ready
  Slack app manifest, validates the token against auth.test, stores
  credentials in the OS-keyring vault, and the bot loads them from the vault
  at startup. No .env file required.

### Security
- **Remediation drafting requires real authentication.** With
  FINOPS_REQUIRE_AUTH off, every Slack user resolves to admin, which would
  have let anyone draft and approve their own PR or ticket. Drafting is now
  disabled unless auth is on, or the operator opts in with
  FINOPS_SLACK_ALLOW_REMEDIATION=1. Enforced both when tool schemas are
  exposed to the model and again at execution time.
- **Self-approval blocked.** The requester of a pending action cannot click
  Approve on it. A different person must review. Solo operators can opt out
  with FINOPS_ALLOW_SELF_APPROVE=1.

### Fixed
- **Slack RBAC identity now reaches the tools.** Identity was stored in a
  ContextVar set in the handler thread, but tools ran in a worker thread where
  ContextVars do not propagate, so role enforcement silently saw no identity
  when FINOPS_REQUIRE_AUTH=1. Identity is now passed into the loop and set in
  the worker thread.

## 0.8.55

### Changed
- **`optimize_ai_spend` separates realizable savings from routing ceilings.** The
  headline `addressable_savings` counts only levers we can stand behind (prompt
  caching, measured error spend). Model-routing downgrades (Sonnet to Haiku and
  the like) are reported as `potential_upside`, clearly labeled as a ceiling that
  assumes eligible calls move, with a pointer to the per-function analyzer. No
  more inflated headline number.

### Added
- **Bedrock input/output/cache cost split from Cost Explorer.** `optimize_ai_spend`
  now spots the most common AI waste with no CloudWatch needed: an input-heavy
  Bedrock bill running with no prompt caching. It quantifies the caching
  opportunity and flips the spend-shape driver to caching when input dominates.
- **Bedrock SKU display names fire model-switch recommendations.** Cost Explorer
  reports Bedrock spend as names like "Claude Sonnet 4.5"; these now normalize to
  canonical model ids so Sonnet to Haiku recs work for Bedrock-only users.

## 0.8.54

### Added
- **`optimize_ai_spend`: a ranked, dollar-quantified plan to cut your AI bill.**
  Fuses cross-provider LLM costs (OpenAI, Anthropic, Bedrock, Azure OpenAI,
  Vertex) with the AI KPI report into one ranked set of levers: model routing,
  prompt caching, output reduction, error reduction, and model consolidation.
  Only levers with a grounded basis carry a dollar figure, governance levers are
  listed without inflating the headline, and output-trim savings are skipped for
  any model that already has a routing rec so nothing double-counts. It also
  decomposes spend into its real driver: model choice, token size, or request
  volume. Read-only intelligence, never a runtime proxy.
- **nable is now a Claude Code plugin.** Run `/plugin marketplace add getnable/finopsmcp`
  then `/plugin install nable@nable` to register the MCP server with no
  hand-edited config. Ships a `/nable:connect` command that connects a cloud
  account and shows your first cost number inside the editor.

## 0.8.53

### Changed
- **One-command onboarding: `uvx --from finops-mcp finops welcome`.** This fetches
  a matching Python, installs nable, and runs the setup wizard in a single step
  with no PATH setup. Replaces `uv tool install finops-mcp && finops welcome`,
  which silently failed on any machine where `~/.local/bin` was not on PATH (the
  `finops` command was "not found" right after a successful install). Site, docs,
  and install widgets updated.

### Added
- **The welcome wizard now pays off in the terminal.** After connecting a cloud
  account it scans and prints a real number right there: total spend, the top
  driver, your AI/ML share of the bill, and any idle waste, before you ever open
  your editor. Onboarding used to hand you a config wizard and send you off with
  nothing to show; now it finds money first. Fully guarded, so a slow or failing
  scan never blocks setup.
- **`finops welcome --demo`** runs the entire flow on realistic sample data with
  no account or credentials, so anyone evaluating nable sees the value moment first.
- The wizard now auto-configures Claude/Cursor (prefers `uvx finops-mcp`, no PATH
  dependency) instead of asking you to run a second command and press Enter.

## 0.8.52

### Fixed
- **Sync tools no longer error under MCP dispatch.** `whoami`, `create_api_key`,
  `list_api_keys`, and `revoke_api_key` are synchronous, but the instrumentation
  wrapper awaited every tool result unconditionally, so they failed with "object
  dict can't be used in 'await' expression" when called through the server. The
  wrapper now only awaits coroutines.
- **`explain_recent_cost_drivers` works again.** It unpacked the float grand
  total from `_gather_costs` and called `.keys()` on it ("'float' object has no
  attribute 'keys'"). It now diffs the per-service breakdown as intended.
- **`get_llm_costs` now sees Bedrock spend.** Cost Explorer labels model spend
  under SKU service names like "Claude Sonnet 4.5 (Amazon Bedrock Edition)", which
  the hardcoded `SERVICE == "Amazon Bedrock"` filter missed, reporting $0. nable
  now discovers the actual Bedrock service names via `GetCostAndUsage` (the same
  permission cost queries already use, no extra IAM grant) and attributes spend
  by model.
- Added dispatch-level regression tests so sync-tool breakage and these data
  bugs cannot ship silently again.

## 0.8.51

### Changed
- **Team pricing is now $100/seat/mo ($1,000/seat/yr).** The in-tool upgrade
  nudges, feature-gate messages, onboarding email, and checkout link all
  reflect the new price, so the product matches the site.

### Added
- **Contextual Team upsells.** Free users now get a one-time, topic-specific
  nudge keyed to what they just asked: anomalies surface auto-ticketing and
  Slack/Teams alerts, rightsizing surfaces the auto-PR, attribution surfaces
  scheduled digests, commitments surface coverage-gap modeling, and so on.
  Shown at most once per topic per session, helpful, not spammy, and never to
  paying users.
- **Board-ready export upgrades.** `export_board_summary` now includes AI spend
  as a share of MRR and AI cost per customer, pulling MRR and paying customers
  from Stripe when connected (the cost-per-customer bridge), with a precise
  "built on your machine, no nable backend holds it" note.

## 0.8.50

### Added
- **Unit economics populate themselves from Stripe.** Cost per customer and
  AI-as-percent-of-MRR used to require manually entering MRR and paying customers
  with `set_business_metrics`. If Stripe is connected (`STRIPE_SECRET_KEY`), nable
  now pulls MRR and active paying-customer count from your live subscriptions and
  fills those in automatically, so `get_llm_unit_economics_full`,
  `get_unit_economics`, and `get_business_metrics` answer on the first question
  with no data entry. Manual entry always wins; the Stripe pull only fills gaps,
  and the snapshot is persisted once a day so it trends over time. MRR normalizes
  every billing interval (month, year, week, day, and `interval_count`) to a
  monthly figure and skips metered/usage-based items, so it is a conservative
  floor, never an overstatement. Mixed-currency and truncated-line-item cases are
  surfaced as caveats rather than hidden.

## 0.8.49

Bug-fix pass from a multi-agent debug + security audit (adversarially verified).

### Fixed
- **Cost queries and waste scans no longer freeze the server.** The AWS cost
  connector and the rightsizing / deep-audit / idle scanners ran blocking SDK
  calls directly on the MCP event loop, so every query stalled the editor for
  seconds to minutes. They now run off the loop via `asyncio.to_thread`.
- **The Team tier works on Postgres.** Three queries used SQLite-only
  `date('now', ...)` / `datetime('now')` syntax that raises on Postgres, the
  shared-team mode the Team tier sells (waste-pattern scan, the Slack budget
  command, forecast-model persistence). Dates are now computed in Python and bound.
- **No more duplicate anomaly alerts or tickets.** Anomaly detection now dedups on
  (provider, service, account, date, direction), so a cron retry or the
  `run_anomaly_check_now` tool cannot re-alert or re-create a ticket for the same
  spend event. Also fixed the anomaly id returned wrong on Postgres.

### Security
- **CSV formula injection neutralized** (CWE-1236). Exported reports prefix a
  leading `=`, `+`, `-`, `@`, tab, or CR with an apostrophe, so a resource named
  `=HYPERLINK(...)` can't run as a formula when finance opens the file in Excel.
- **`start_dashboard_server` defaults to localhost** instead of all interfaces, and
  now surfaces the auto-generated password in the result so you can actually log in.
  Pass `expose=true` to bind the network, with a cleartext-HTTP warning.
- **Air-gap mode honors its promise.** Benchmarking egress (to bench.nable.dev) and
  external report delivery (Slack/Teams/email) are now suppressed when
  `FINOPS_AIRGAP` is set, instead of egressing anyway.
- The README data-handling claim is now precise (matches the rest of the docs).

## 0.8.48

Dogfooding fixes: precise errors, cleaner prompts, honest security wording.

### Fixed
- **Rightsizing now names the exact missing permission.** When the IAM identity
  lacks an action like `rds:DescribeDBInstances`, the tool used to return an empty
  result and the model would guess ("maybe CloudWatch, maybe a region"). It now
  reports the precise missing IAM action and how to add it.
- **The role prompt accepts the role name.** Typing `finops` at the persona prompt
  used to silently fall back to the default (Engineer). It now matches the role by
  number, name, or keyword, and warns on an unrecognized answer instead of guessing.
- **No more doubled yes/no markers.** Prompts read `Write config? [Y/n]:` instead
  of `Write config? [Y/n] [y]:`.

### Changed
- **Security wording is precise.** The old "your data never leaves your machine"
  overstated it. Credentials never leave your machine and nable has no backend that
  holds your data, but the figures you ask about go to your editor's own AI to
  answer the question, the same as any prompt. The docs, site, and emails now say
  this plainly, and note the local dashboard / CLI path for zero AI exposure.

## 0.8.47

Onboarding and activation pass. The goal: get a new user from install to a real,
dollar-quantified insight with the fewest possible steps.

### Changed
- **`finops setup aws` is now detect-then-confirm.** It probes the machine for
  credentials you already have (SSO login, AWS CLI profile, or default chain),
  shows the account it found, and connects it on one keystroke. If you use `aws`
  already, you type nothing. The old flow asked for an account name, a region,
  and an auth method up front. Manual entry is now the fallback, and it lists
  your actual profiles instead of asking you to type one blind.
- **No more region prompt.** Cost Explorer is global and the scanners already
  auto-discover regions, so the prompt was asking for something that changed
  nothing. Defaults silently to us-east-1.
- **The editor is wired in the same flow.** Connecting an account now registers
  the MCP server too, so there is no separate `finops setup claude` step.
- **The MCP server standardizes on the name `nable`.** A legacy `finops`
  registration is migrated in place so you are never double-registered.
- **Team price is $40/mo everywhere.** The product had been quoting $19.99 in
  upgrade nudges and trial emails while the site said $40.

### Added
- **First cost answer surfaces real waste.** Your first query now proactively
  reports the idle resources nable found, in plain dollars, instead of only
  answering the literal question.
- **Upgrade prompts cite your actual ROI.** When nable has already found savings
  that dwarf the $40 plan, the nudge says so ("found $X/mo, Nx the Team plan").

### Fixed
- Setup never persists a broken account: credentials are verified before saving.
- Credential detection cannot hang (bounded connect/read timeouts).
- Removed dead `finops-infra` and `finops-license` console aliases.

## 0.8.46

Bug-fix pass from a multi-agent troubleshooting run (13 confirmed defects,
adversarially verified). Several were in the 0.8.45 Azure code.

### Fixed
- **VM rightsizing was broken on every real Azure subscription.** The CPU metrics
  query used `isoformat()` ("+00:00"), and Azure Resource Manager decodes the `+`
  to a space, returning HTTP 400. So every VM read as "no CPU data", rightsizing
  found nothing, and it falsely blamed a missing Monitoring Reader role. Now uses
  a `Z` suffix. The same fix was applied to the doctor probe.
- **Azure forecast** no longer crashes on a short/empty response row, no longer
  sums the wrong column when a `Cost` column is absent (it skips the subscription
  instead of reporting nonsense dollars), and splits actual vs forecast by date
  when the `CostStatus` column is missing instead of labeling everything forecast.
- **The 5 Azure tools** now run their blocking REST calls off the event loop
  (`asyncio.to_thread`), so a large VM scan no longer freezes other tool calls,
  the Slack bot, and the scheduler.
- **Dashboard session store** is now lock-guarded. Under the threaded server, two
  concurrent logins could race the prune and 500 with "dictionary changed size
  during iteration".
- **Scheduled reports no longer blast on subscribe.** A new subscription was
  treated as "never sent" and sent a full report within ~5 minutes. It now waits
  for the first scheduled time after creation.
- **Scheduler shutdown** releases its cross-process single-owner lock, so another
  host can take over (Postgres mode) and the connection/file handle is not leaked.
- A malformed `FINOPS_SNAPSHOT_CRON` no longer aborts MCP server startup (removed
  a dead parse line).

## 0.8.45

Azure gets the same depth nable already had for AWS. Built clean-room from the
Azure REST APIs (no heavy SDKs), so teams on Azure can ask the same questions AWS
teams ask and get real answers.

### Added
- **`get_azure_vm_rightsizing`**: finds idle and oversized VMs from Azure Monitor
  CPU, with real per-VM cost joined from Cost Management. Idle VMs are
  deallocate/delete candidates, underutilized VMs are downsize candidates, and
  bursty VMs are left alone, the Azure parallel of nable's idle-EC2 and
  rightsizing engines. Just ask "vm rightsizing".
- **`get_azure_advisor_recommendations`**: Azure Advisor cost recommendations with
  Microsoft-computed annual savings (the Azure parallel of Compute Optimizer).
- **`get_azure_budgets`**: reads the budgets you already set in the Azure Portal
  (Consumption Budgets API) and reports consumption and warning/exceeded status.
- **`forecast_azure_costs`**: uses Azure Cost Management's own forecast model,
  blending actual billed days with Microsoft's forecast for the rest of the month.
- **`get_azure_cost_by_dimension`**: break spend down by service, resource group,
  location, or meter.

All five are free (matching the AWS optimization tools) and degrade to a clean
error when Azure is not configured.

### Ready-to-use hardening (from a pre-publish security + DX review)
- **RBAC is now surfaced, not silent.** The Azure tools span three roles per
  subscription (Cost Management Reader, Reader, Monitoring Reader). `finops doctor`
  now probes them and names any missing role with the exact `az role assignment`
  fix, `finops setup azure` prints the roles, and the README documents them. A
  missing role no longer shows up as a confusing empty result.
- **VM rightsizing scans the costliest VMs first and caps the scan**
  (`max_vms_scanned`, default 200), so a large estate cannot hang on hundreds of
  serial Azure Monitor calls.
- VM rightsizing and Advisor now return an actionable `permission_hint` when they
  list resources but get no data (the usual sign of a missing role).

## 0.8.44

Fix the usage signal. The telemetry was wired but three bugs were corrupting or
silently dropping it, so active-install counts were unreliable.

### Fixed
- The first-run `install_completed` event was sent with a constant
  `distinct_id="install"`, so every install collapsed into one analytics person
  and installs could not be counted. It now uses the per-install anonymous ID.
- Telemetry was delivered over `urllib`, which fails certificate verification on
  python.org macOS builds (empty trust store until the user runs Install
  Certificates), silently dropping every event for that segment. It now sends via
  httpx (bundled CA store), with a urllib fallback.
- `finops doctor` reported "No usage telemetry active" when telemetry is on by
  default. It now reports the real posture and how to opt out.

### Changed
- First-run output now discloses the anonymous usage ping next to the
  credentials-stay-local line, with the `NABLE_NO_TELEMETRY=1` opt-out. Telemetry
  still never includes cost data, account IDs, or credentials.

## 0.8.43

A multi-agent code review and debugging pass (10 reviewers, every finding
adversarially verified) plus a token-cost reduction for users. 18 confirmed
findings fixed, including three cost-correctness regressions from the 0.8.40
pass and two pre-auth holes in the team-host deploy.

### Fixed
- **S3 Intelligent-Tiering savings were silently dropped** from the three
  consolidated reports (full audit, CSV export, Notion publish). They filtered on
  a recommendation string the engine stopped emitting in 0.8.40, so S3 IT waste
  never reached the consolidated totals. Now matched correctly, with a contract
  test pinning the string.
- **Idle-EC2 network guard read ~12x too low.** It averaged the NetworkOut metric
  instead of summing it, so a busy instance still looked idle. Uses Sum now.
- **Idle-EC2 metal sizing** assumed 96 vCPU for every `*.metal`, over-estimating
  savings on smaller metal types. Falls back to a conservative default.
- **Textract non-prod detection** missed hyphenated `non-prod` names. Restored
  without re-introducing substring false positives.
- **Read-only dashboard share links could escalate to full access.** Read-only and
  full sessions shared one token store, so a share token replayed as a login
  cookie passed the full-access check. They now use separate stores.
- **Pre-auth path traversal** in the dashboard font route let an unauthenticated
  client on the network read arbitrary `.css`/`.woff` files. Paths are now
  confined to the fonts directory.
- **Slack scheduled reports never sent**: the job imported a function that did not
  exist, failing silently every five minutes. Implemented it (`_is_report_due`).
- **Double digests/alerts**: the MCP server and `finops serve` could both run the
  scheduler against one database. Added a single-owner lock (Postgres advisory
  lock, file lock locally).
- Database Savings Plan recommendations now report `data_incomplete` on a Cost
  Explorer failure instead of a confident $0, and size the commitment at the
  discounted rate rather than on-demand.
- Smaller hardening: `Secure` cookies behind TLS, a plaintext-bind warning,
  clean scheduler shutdown on Ctrl+C, HTML-escaped report titles, a guarded
  Slack request verifier, and a date-parse guard on `export_cost_report`.

### Changed
- **Dashboard serves concurrently.** Switched to a threaded HTTP server so one
  slow cost fetch no longer stalls every other finance user.
- **Lower token cost on large results.** `list_idle_resources` and
  `get_rightsizing_recommendations` capped their detail lists to a token budget
  (costliest first), with the omitted count surfaced. On an 800-resource account
  the idle response drops from ~44k to ~6k tokens, and the totals stay exact.

## 0.8.42

DX polish on the team-host deploy, found in review.

### Changed
- `finops serve --help` now discloses that the command also hosts the scheduler
  and the Slack bot, when each turns on, and how dashboard auth works. The help
  text used to describe only the dashboard, so an operator did not know `serve`
  was the finance host.

### Fixed
- The startup banner no longer reports `Slack bot: ON` when `slack_bolt` is not
  installed. `slack_bolt` imports lazily inside the bot thread, so a missing
  dependency failed in-thread after the banner already claimed ON. The banner
  now prechecks the dependency and reports `OFF` with the reason.

## 0.8.41

Give non-engineers access without an install. The engineer sets nable up; finance
consumes it through Slack, email, and the dashboard, and credentials stay inside
your own infrastructure.

### Added
- `finops serve` is now an always-on team host. It starts the scheduler (pushed
  snapshots, anomaly alerts, daily and weekly digests) when
  `FINOPS_ENABLE_SCHEDULER=1`, and the Slack bot (two-way cost Q&A) when
  `SLACK_BOT_TOKEN` and `SLACK_APP_TOKEN` are set. A startup banner shows which
  finance interfaces are live. A failed service degrades to OFF; the dashboard
  still serves.
- `DEPLOY.md`: a one-command team deploy guide (`docker compose up -d`).

### Changed
- `docker-compose.yml` and `.env.example` now pass the Slack, scheduler, and SMTP
  settings, so the existing compose file is the finance deploy.

## 0.8.40

False-positive correctness pass: nine optimization engines were flagging healthy
resources as waste. Each fix shipped with a regression test, and the full set was
adversarially re-verified (FP removed, no new bug, no over-suppression of real waste).

### Fixed
- **S3 Intelligent-Tiering**: read bucket size across the IntelligentTiering* storage
  classes, not StandardStorage alone. On a real IT bucket the bytes live under
  `IntelligentTieringFAStorage`, so the old query read ~0 and flagged every IT bucket
  as tiny-object waste.
- **S3 bucket keys**: stop fabricating a 100,000 KMS-calls fallback. When bucket
  metrics are absent, the bucket is still surfaced but savings are reported as
  unknown (0.0) instead of an invented number.
- **Textract environment**: match non-prod name signals (`qa`, `dev`, `test`, `uat`,
  `staging`) on token boundaries, not raw substrings, so `latest-invoice-handler` and
  `developer-portal` are no longer flagged. Acronym runs (`QA-doc-processor`,
  `UATPipeline`) are preserved so real non-prod callers still match.
- **Database Savings Plans**: size commitments off instance-hour usage only, excluding
  storage, IOPS, and backup line items that a Database SP does not discount.
- **NLB cross-zone**: single-AZ load balancers have no cross-AZ charge to remove;
  multi-AZ recommendations now carry an availability caveat instead of a blind
  "disable" action.
- **Spot diversification**: attribute-based instance selection and the
  `price-capacity-optimized` allocation strategy are no longer flagged as
  under-diversified.
- **Idle EC2**: skip instances with sustained network egress, and size vCPU from a
  real instance-type map instead of a broken string parse.
- **Rightsizing dedup**: collapse a resource flagged by both the heuristic and Compute
  Optimizer into one recommendation so savings are not double-counted.
- **EBS snapshot replication**: mark cross-region snapshot costs as an upper bound
  (snapshots are incremental, so real storage is a fraction of the provisioned size).

### Changed
- **S3 Intelligent-Tiering** is now framed as an ROI decision: the recommendation
  reports the monitoring fee as a percentage of the storage savings it unlocks. Under
  8% it is worth keeping, 8-100% is marginal, at or above 100% it is waste, with the
  math surfaced in `roi_summary`.

## 0.8.38

Faster, clearer terminal experience and proactive trust checks.

### Added
- `finops doctor` now verifies the extended Cost Explorer permissions nable needs
  (`ce:GetSavingsPlansCoverage`, `ce:GetReservationUtilization`), not just
  `ce:GetCostAndUsage`. A credential that passes the core check but misses these
  used to fail only mid-query ("no identity-based policy allows the
  ce:GetSavingsPlansCoverage action"). Doctor now catches it up front and prints
  the exact fix.
- `finops doctor` ends a clean run with a "what to ask next" nudge.
- `finops tools`: a grouped cheat-sheet of example questions to ask nable in
  Claude (costs, waste/savings, network/traffic, Kubernetes, AI/LLM, anomalies).

### Changed
- `finops --help` leads with a quick-start (`finops welcome` / `setup` / `doctor`
  / `serve` / `tools`) instead of dumping every subcommand.

## 0.8.37

Trust and correctness pass, plus a cross-cloud traffic tool.

### Fixed
- Corrected wrong pricing constants used in savings estimates (all independently
  re-verified against AWS pricing):
  - CloudWatch Logs Infrequent Access ingestion ($0.50/$0.25 per GB, was 6.6x low)
  - Lambda provisioned-concurrency keep-warm rate ($0.0000041667/GB-s, was 2.3x high)
  - CloudWatch composite alarms ($0.50/alarm/mo)
  - Public IPv4, NAT Gateway, and EFS cross-AZ rates
- Two wiring bugs that could abort the full cost audit, export, and scorecard
  tools (commitment and database-savings-plans analysis were called incorrectly).
- `create_rightsizing_tickets` no longer errors on a missing import.

### Added
- `get_traffic_cost_breakdown`: cross-cloud network spend, split internal
  (cross-AZ, cross-region, NAT) vs external (internet egress, CDN), with a
  per-scope solve playbook (VPC endpoints, topology-aware routing, CDN).
- Business-context layer (Pro): cost-per-customer, runway (infra and company),
  and a board-ready markdown cost summary. New `set_business_metrics` inputs for
  cash, last raise, and monthly opex.
- Local dashboard headline showing cost-per-customer and runway.
