# SPDX-License-Identifier: Apache-2.0
"""The org model's file format as a JSON Schema, built from the model's own
constants so the two cannot drift.

`json_schema()` describes one file in a `nable.org/` directory: a YAML list of
facts. It is the canonical written form, the one nable writes. The loader
(model.validate_value) is the reference and is a little more forgiving on
read: a list field may be written as one string, and keys the schema does not
name are kept, never dropped.

The published copy is docs/org-model.schema.json; a test holds it equal to
what this returns. Nothing here reads a file, a clock or the network, and it
imports nothing beyond the model, so another tool can use it alone.
"""
from __future__ import annotations

from typing import Any

from . import model as m

SCHEMA_VERSION = 1
SCHEMA_ID = ("https://raw.githubusercontent.com/getnable/finopsmcp/main/"
             "docs/org-model.schema.json")

_STR = {"type": "string", "minLength": 1}
_STRS = {"type": "array", "items": _STR}
_DAY = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}


def _subject(kinds: tuple[str, ...]) -> dict[str, Any]:
    return {"properties": {"subject": {"properties": {"kind": {"enum": list(kinds)}}}}}


def _value(props: dict[str, Any], required: tuple[str, ...] = ()) -> dict[str, Any]:
    out: dict[str, Any] = {"properties": props}
    if required:
        out["required"] = list(required)
    return {"properties": {"value": out}}


def _both(*parts: dict[str, Any]) -> dict[str, Any]:
    return {"allOf": list(parts)}


def _rules() -> dict[str, dict[str, Any]]:
    """What each fact kind adds to the envelope: who it may be about, and
    what its value holds. One entry per model.FACT_KINDS."""
    usd = {"type": "number", "exclusiveMinimum": 0}
    return {
        "owner": _value({"team": _STR, "channel": _STR, "people": _STRS}, ("team",)),
        "team": _both(_subject(("team",)),
                      _value({"name": _STR, "channel": _STR, "parent": _STR,
                              "aliases": _STRS, "people": _STRS})),
        "environment": _value({"env": {"enum": list(m.ENVIRONMENTS)}}, ("env",)),
        "tag_key": _both(_subject(("org",)),
                         _value({"canonical": {"enum": list(m.CANONICAL_TAG_KEYS)},
                                 "keys": {**_STRS, "minItems": 1}}, ("canonical", "keys"))),
        "tag_alias": _both(_subject(("tag_value",)),
                           _value({"canonical_key": {"enum": list(m.CANONICAL_TAG_KEYS)},
                                   "canonical_value": _STR},
                                  ("canonical_key", "canonical_value"))),
        "account": _both(_subject(m.ACCOUNT_KINDS),
                         _value({"name": _STR, "business_unit": _STR, "cost_center": _STR})),
        "threshold": _both(
            _subject(("team", "environment", "org")),
            _value({"max_auto_monthly_usd": {"type": "number"},
                    "velocity_cap_usd": {"type": "number"}}),
            {"properties": {"value": {"anyOf": [{"required": ["max_auto_monthly_usd"]},
                                                {"required": ["velocity_cap_usd"]}]}}}),
        "freeze": _both(_subject(m.FREEZE_SUBJECTS),
                        _value({"start": _STR, "end": _STR, "reason": _STR,
                                "mode": {"enum": list(m.FREEZE_MODES)}},
                               ("start", "end", "reason"))),
        "approval": _both(_subject(m.APPROVAL_SUBJECTS),
                          _value({"action_classes": {**_STRS, "minItems": 1},
                                  "approvers": {**_STRS, "minItems": 1},
                                  "min": {"type": "integer", "minimum": 1},
                                  "change_ticket": {"type": "boolean"}},
                                 ("action_classes", "approvers"))),
        "ai_budget": _both(_subject(m.AI_BUDGET_SUBJECTS),
                           _value({"monthly_usd": usd, "per_person_usd": usd},
                                  ("monthly_usd",))),
        "authority": _both(
            {"properties": {"subject": {"properties": {
                "kind": {"const": "action_class"}, "id": {"enum": list(m.ACTION_CLASSES)}}}}},
            _value({"rung": {"enum": list(m.CLASS_RUNGS)}, "approvers": _STRS,
                    "expires": _DAY}, ("rung",))),
    }


def json_schema() -> dict[str, Any]:
    """The JSON Schema (draft 2020-12) for one org model file."""
    rules = _rules()
    fact: dict[str, Any] = {
        "type": "object",
        "required": ["fact", "subject", "value", "source"],
        "properties": {
            "fact": {"enum": list(m.FACT_KINDS),
                     "description": "What kind of statement this is."},
            "subject": {
                "type": "object", "required": ["kind", "id"],
                "description": "What the fact is about.",
                "properties": {"kind": {"enum": list(m.SUBJECT_KINDS)},
                               "id": {"type": ["string", "integer"]}}},
            "value": {"type": "object",
                      "description": "What is said about the subject. Its shape depends "
                                     "on `fact`."},
            "source": {**_STR, "description": "Where the evidence is, for example "
                                              "codeowners:infra/payments/ or human."},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.5,
                           "description": "How sure the proposer was."},
            "status": {"enum": list(m.STATUSES), "default": "proposed",
                       "description": "Only confirmed is the org's word. A proposal is a "
                                      "guess waiting for a person."},
            "proposed_at": _DAY,
            "confirmed_by": {"type": "string",
                             "description": "Who decided it, confirmed or rejected."},
            "confirmed_at": _DAY,
            "review_after": {**_DAY, "description": "A confirmed fact past this day is "
                                                    "stale: still used, and asked again."},
            "dollars_monthly": {"type": "number",
                                "description": "Monthly spend the fact governs, if known."},
        },
        "allOf": [{"if": {"properties": {"fact": {"const": kind}}, "required": ["fact"]},
                   "then": rules[kind]} for kind in m.FACT_KINDS],
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": SCHEMA_ID,
        "title": f"nable org model v{SCHEMA_VERSION}",
        "description": ("One file of a nable.org directory: a list of facts about who owns "
                        "what cloud and AI spend. One file per kind of fact: "
                        + ", ".join(f"{k} in {f}" for k, f in m.FILE_FOR_KIND.items())
                        + ". Keys this schema does not name are allowed and kept."),
        "x-header": m.HEADER,
        "x-files": dict(m.FILE_FOR_KIND),
        "type": "array",
        "items": {"$ref": "#/$defs/fact"},
        "$defs": {"fact": fact},
    }


def json_schema_text() -> str:
    """The schema as the published file holds it."""
    import json
    return json.dumps(json_schema(), indent=2, sort_keys=False) + "\n"
