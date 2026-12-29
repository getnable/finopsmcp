"""The published org model schema says what the loader says.

docs/org-model.schema.json is what another tool reads to use a nable.org
directory without nable. It is generated from the model's constants
(finops.org.schema), and these tests hold three things: the published file is
the generated one, every fact nable writes passes it, and what the loader
refuses it refuses too.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from finops import org
from finops.org import model, schema

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED = ROOT / "docs" / "org-model.schema.json"

# One valid fact of every kind, as loose parts for org.make_fact.
VALID = [
    ("owner", "aws_account:111111111111", {"team": "payments", "channel": "#pay",
                                           "people": ["ana", "bo"]}),
    ("owner", "repo_path:infra/payments", {"team": "payments"}),
    ("team", "team:payments", {"name": "Payments", "aliases": ["pay"], "parent": "commerce"}),
    ("environment", "aws_account:111111111111", {"env": "prod"}),
    ("tag_key", "org:org", {"canonical": "team", "keys": ["team", "squad"]}),
    ("tag_alias", "tag_value:pay", {"canonical_key": "team", "canonical_value": "payments"}),
    ("account", "gcp_project:proj-x", {"name": "X", "business_unit": "core",
                                       "cost_center": "cc-1"}),
    ("threshold", "team:payments", {"max_auto_monthly_usd": 500}),
    ("freeze", "org:org", {"start": "2026-12-20T00:00:00+00:00",
                           "end": "2027-01-02T00:00:00+00:00", "reason": "holidays",
                           "mode": "deny"}),
    ("approval", "team:payments", {"action_classes": ["rightsizing"],
                                   "approvers": ["github:alice", "email:bo@example.com"],
                                   "min": 1}),
    ("ai_budget", "team:payments", {"monthly_usd": 2000, "per_person_usd": 150}),
    ("ai_budget", "person:ana@example.com", {"monthly_usd": 100}),
    ("authority", "action_class:rds_ri", {"rung": "recommend"}),
    ("authority", "action_class:tag", {"rung": "recommend"}),
]

# What the loader refuses, and the schema must refuse as well.
INVALID = [
    ("owner", "aws_account:111111111111", {}),                                  # no team
    ("environment", "aws_account:111111111111", {"env": "production"}),         # not one of ours
    ("tag_key", "org:org", {"canonical": "team", "keys": []}),                  # empty keys
    ("tag_key", "team:x", {"canonical": "team", "keys": ["team"]}),             # wrong subject
    ("tag_alias", "tag_value:pay", {"canonical_key": "squad", "canonical_value": "p"}),
    ("team", "aws_account:111111111111", {"name": "x"}),                        # wrong subject
    ("threshold", "team:payments", {}),                                         # neither bound
    ("ai_budget", "team:payments", {"monthly_usd": 0}),                         # not above zero
    ("approval", "team:payments", {"action_classes": [], "approvers": ["github:a"]}),
]


def test_the_published_schema_is_the_generated_one():
    """Regenerate with: nable org schema > docs/org-model.schema.json"""
    assert PUBLISHED.read_text(encoding="utf-8") == schema.json_schema_text()


def test_every_fact_kind_has_a_rule_and_a_file():
    doc = schema.json_schema()
    fact = doc["$defs"]["fact"]
    assert fact["properties"]["fact"]["enum"] == list(model.FACT_KINDS)
    assert fact["properties"]["subject"]["properties"]["kind"]["enum"] == list(model.SUBJECT_KINDS)
    assert fact["properties"]["status"]["enum"] == list(model.STATUSES)
    ruled = [branch["if"]["properties"]["fact"]["const"] for branch in fact["allOf"]]
    assert ruled == list(model.FACT_KINDS)
    assert doc["x-files"] == model.FILE_FOR_KIND and doc["x-header"] == model.HEADER
    assert {kind for kind, *_ in VALID} == set(model.FACT_KINDS), "an example of every kind"


def test_the_schema_module_needs_only_the_model():
    """Another tool reads the format with this module and the model alone."""
    tree = ast.parse(Path(schema.__file__).read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            mods.add(("." * node.level) + (node.module or ""))
        elif isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
    assert mods <= {"__future__", "typing", ".", "json"}, mods


@pytest.mark.parametrize("kind,subject,value", VALID, ids=lambda x: x if isinstance(x, str) else "")
def test_what_nable_writes_passes_the_schema(kind, subject, value):
    jsonschema = pytest.importorskip("jsonschema")
    f = org.make_fact(kind, subject, value, source="test")
    entry = json.loads(json.dumps(f.to_dict()))      # as a file would hold it
    jsonschema.Draft202012Validator(schema.json_schema()).validate([entry])


@pytest.mark.parametrize("kind,subject,value", INVALID,
                         ids=lambda x: x if isinstance(x, str) else "")
def test_what_the_loader_refuses_the_schema_refuses(kind, subject, value):
    jsonschema = pytest.importorskip("jsonschema")
    with pytest.raises(org.FactError):
        org.make_fact(kind, subject, value, source="test")
    k, _, ident = subject.partition(":")
    entry = {"fact": kind, "subject": {"kind": k, "id": ident}, "value": value, "source": "test"}
    errors = list(jsonschema.Draft202012Validator(schema.json_schema()).iter_errors([entry]))
    assert errors, "the schema let through an entry the loader refuses"


def test_the_schema_is_itself_a_valid_schema():
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator.check_schema(schema.json_schema())


def test_an_unknown_kind_and_a_missing_field_are_refused():
    jsonschema = pytest.importorskip("jsonschema")
    v = jsonschema.Draft202012Validator(schema.json_schema())
    assert list(v.iter_errors([{"fact": "colour", "subject": {"kind": "org", "id": "org"},
                                "value": {}, "source": "s"}]))
    assert list(v.iter_errors([{"fact": "owner", "subject": {"kind": "org", "id": "org"},
                                "value": {"team": "a"}}]))                     # no source
    # A key the schema does not name is kept, never refused.
    assert not list(v.iter_errors([{"fact": "owner", "subject": {"kind": "service", "id": "api"},
                                    "value": {"team": "a", "pager": "x"}, "source": "s",
                                    "note": "added by another tool"}]))


def test_the_cli_prints_the_schema(capsys):
    import argparse

    from finops.org import cli
    parser = argparse.ArgumentParser()
    cli.add_parser(parser.add_subparsers(dest="cmd"))
    parsed = parser.parse_args(["org", "schema"])
    assert cli.run(parsed) == 0
    assert capsys.readouterr().out == schema.json_schema_text()
