# The nable org model: an open format for who owns what spend

A billing export says what was spent. It does not say whose it was, what it
was for, or who may change it. FOCUS standardises the billing rows. The org
model is the layer beside them: a small set of reviewed facts, in plain YAML,
in git, that any tool or agent can read.

This page is the format. nable reads and writes it, and nothing here needs
nable: the JSON Schema is [`org-model.schema.json`](org-model.schema.json),
and `nable org schema` prints the same document.

Format version: **1** (every file starts with the line `# nable org model v1`).

## Where it lives

A directory named `nable.org/`, usually at the root of the repository that
holds your infrastructure code, so a change to who owns what is a pull
request. One file per kind of fact, so a diff reads as one thing:

| File | Facts in it |
|---|---|
| `owners.yaml` | `owner`: which team owns an account, a repo path, a namespace, a service |
| `teams.yaml` | `team`: a team's name, aliases, channel, people, parent |
| `environments.yaml` | `environment`: prod, nonprod, dr, sandbox, shared, unknown |
| `tags.yaml` | `tag_key`: which tag keys mean team, environment, service, cost center, owner. `tag_alias`: which tag values mean the same thing |
| `accounts.yaml` | `account`: an account's name, business unit, cost center |
| `policy.yaml` | `threshold`: what may run without asking |
| `freezes.yaml` | `freeze`: change freeze windows |
| `approvals.yaml` | `approval`: who reviews a class of change |
| `budgets.yaml` | `ai_budget`: monthly ceilings on coding-agent spend |
| `authority.yaml` | `authority`: what a paid workspace may do per action class (see [AUTHORITY-CLASSES.md](AUTHORITY-CLASSES.md)) |

Each file is a YAML list of facts.

## A fact

```yaml
# nable org model v1
- fact: owner
  subject: {kind: aws_account, id: "123456789012"}
  value: {team: payments, channel: "#payments-eng"}
  source: aws_org:ou/payments
  confidence: 0.8
  status: confirmed
  proposed_at: "2026-11-02"
  confirmed_by: "@ana"
  confirmed_at: "2026-11-03"
```

| Field | Required | Meaning |
|---|---|---|
| `fact` | yes | The kind of statement. |
| `subject` | yes | What it is about: `{kind, id}`. |
| `value` | yes | What is said. Its shape depends on `fact`. |
| `source` | yes | Where the evidence is: `codeowners:infra/payments/`, `tags:team`, `human`, `agent:...`. |
| `confidence` | no | 0 to 1, how sure the proposer was. Default 0.5. |
| `status` | no | `proposed`, `confirmed`, `rejected` or `expired`. Default `proposed`. |
| `proposed_at`, `confirmed_at` | no | Days, `YYYY-MM-DD`. |
| `confirmed_by` | no | Who decided it, whether they said yes or no. |
| `review_after` | no | A confirmed fact past this day is stale: still used, and asked again. |
| `dollars_monthly` | no | Monthly spend the fact governs, if known. Ranks the question. |

Keys the format does not name are allowed and must be kept by any tool that
rewrites a file. A person or a newer version may know something yours does not.

### Subjects

`aws_account`, `gcp_project`, `azure_subscription`, `k8s_namespace`,
`repo_path`, `service`, `tag_value`, `resource`, `team`, `org`, `environment`,
`person` (AI budgets only), `action_class` (authority only).

A `repo_path` id is a path inside one repository. In a `nable.org/` at that
repository's root it may be bare (`infra/payments`). Anywhere else it names
its repository: `github.com/acme/payments//infra`.

### Values by kind

| `fact` | `subject.kind` | `value` |
|---|---|---|
| `owner` | an account, `repo_path`, `k8s_namespace`, `service`, `resource` | `team` (required), `channel`, `people` |
| `team` | `team` | `name`, `aliases`, `channel`, `people`, `parent` |
| `environment` | an account, namespace, path or service | `env`: one of prod, nonprod, dr, sandbox, shared, unknown |
| `tag_key` | `org` | `canonical`: team, environment, service, cost_center or owner. `keys`: the tag keys that mean it |
| `tag_alias` | `tag_value` | `canonical_key`, `canonical_value` |
| `account` | an account | `name`, `business_unit`, `cost_center` |
| `threshold` | `team`, `environment`, `org` | `max_auto_monthly_usd` and/or `velocity_cap_usd` |
| `freeze` | `org`, `team`, `environment`, an account | `start`, `end` (timestamps with a UTC offset), `reason`, `mode`: ask or deny |
| `approval` | `team`, `environment` | `action_classes`, `approvers` (`github:`, `team:`, `jira:`, `linear:`, `email:`), `min`, `change_ticket` |
| `ai_budget` | `team`, `person`, `org` | `monthly_usd`, and for a team `per_person_usd` |
| `authority` | `action_class` | `rung`, and bounds per class |

## The rules a reader must follow

These are what make the model safe to act on. A tool that reads the files and
ignores them is reading a different format.

1. **Only `confirmed` is the org's word.** A proposal is a guess waiting for a
   person. Show it as "likely", never as fact.
2. **Only a person confirms.** Adapters, agents and tools write
   `status: proposed`. A fact becomes confirmed when a person runs
   `nable org confirm`, or merges a pull request that adds it. There is no
   API that turns a proposal into a confirmed fact.
3. **Precedence for one question** (a fact kind about one subject): confirmed
   beats proposed. Among confirmed, the newest `confirmed_at`. Among proposed,
   the highest `confidence`, then the newest. Rejected and expired facts are
   ignored, and a rejected fact is never proposed again.
4. **A confirmed answer is never redirected by a proposal.** A confirmed
   owner's team is resolved through confirmed team and alias facts only.
5. **Restrictions count even as proposals.** A freeze, an AI budget or an
   authority entry can only narrow what is allowed, so a live proposal of one
   already makes a tool ask.
6. **A directory that came with a cloned repository is not trusted** until a
   person says it is theirs. Until then its confirmed facts are treated as
   proposals wherever the answer picks a team or a limit.
7. **Unknown is not zero.** With no cost history, coverage is "not read", not
   0% and not 100%.

## Coverage: the number the model is judged by

Coverage is the share of the last 30 days of spend that resolves to a
confirmed owner. `nable org status` and the `get_org_coverage` MCP tool report
it, with the path to the 80% target: the fewest open questions, most dollars
first, whose answers get there, each with the command a person runs.

```
coverage: 55.0% of the 30 days to 2026-08-15 spend ($660 of $1,200) has a confirmed owner; 25.0% a proposed one
target: 55.0% of spend has a confirmed owner. 1 answer takes it to 80.0%, past the 80% target.
  1. nable org confirm 3fa9c1  (to 80.0%)
```

## Reading it without nable

```python
import json, yaml, jsonschema, pathlib

schema = json.load(open("org-model.schema.json"))
for path in pathlib.Path("nable.org").glob("*.yaml"):
    facts = yaml.safe_load(path.read_text()) or []
    jsonschema.validate(facts, schema)
    for f in facts:
        if f["fact"] == "owner" and f.get("status") == "confirmed":
            print(f["subject"]["kind"], f["subject"]["id"], "->", f["value"]["team"])
```

Always load with a safe YAML loader. The files are data.

The schema describes the canonical written form. nable's loader is a little
more forgiving on read: a list field may be written as a single string, and an
unquoted YAML date is accepted where a day is expected.

## Versioning

The header line carries the format version. Within version 1, new fact kinds,
subject kinds and optional fields may be added; nothing is removed or changes
meaning. A reader should ignore a fact kind it does not know and keep it when
rewriting a file.
