"""AWS ServiceCategory: a short keyword is a word, not a run of letters.

Reproduced from dogfooding. A slice filtered to ServiceCategory "AI and Machine
Learning" listed a container service and an email service beside the AI ones.
The category of a service outside the fixed table was guessed by substring, and
"ai" is in "Container" and in "Email".
"""
from __future__ import annotations

import pytest

from finops.focus.schema import SERVICE_CATEGORIES
from finops.focus.translators.aws import _service_category


@pytest.mark.parametrize("name", [
    "Amazon Simple Email Service",
    "Amazon Simple Notification Service",
    "AWS Key Management Service",
    "Amazon WorkMail",
    "Amazon Registrar",
    "AWS Amplify",
    "Amazon Chime Records",
    "AWS HTML Rendering",
    "AmazonCloudWatch",
    "Tax",
])
def test_a_name_that_only_contains_the_letters_is_not_categorised_by_them(name):
    assert _service_category(name) == "Other"


@pytest.mark.parametrize(("name", "category"), [
    # Cost Explorer's names.
    ("Amazon Elastic Container Service", "Compute"),
    ("Amazon Elastic Container Service for Kubernetes", "Compute"),
    ("Amazon Elastic Compute Cloud - Compute", "Compute"),
    ("EC2 - Other", "Compute"),
    ("Amazon Simple Storage Service", "Storage"),
    ("Amazon Elastic File System", "Storage"),
    ("Amazon Relational Database Service", "Database"),
    ("Amazon DocumentDB (with MongoDB compatibility)", "Database"),
    ("Amazon MemoryDB", "Database"),
    ("Amazon Virtual Private Cloud", "Networking"),
    ("Elastic Load Balancing", "Networking"),
    ("AWS Data Transfer", "Networking"),
    ("Claude Sonnet 4 (Amazon Bedrock Edition)", "AI and Machine Learning"),
    ("Amazon Kendra AI", "AI and Machine Learning"),
    ("Amazon ML", "AI and Machine Learning"),
    # Product codes, as the Cost and Usage Report writes them.
    ("AmazonEC2", "Compute"),
    ("AWSLambda", "Compute"),
    ("AmazonECS", "Compute"),
    ("AmazonEKS", "Compute"),
    ("AmazonS3", "Storage"),
    ("AmazonEFS", "Storage"),
    ("AmazonRDS", "Database"),
    ("AmazonDynamoDB", "Database"),
    ("AmazonVPC", "Networking"),
    ("AmazonSageMaker", "AI and Machine Learning"),
])
def test_names_and_product_codes_land_in_their_category(name, category):
    assert _service_category(name) == category


def test_the_fixed_table_still_answers_first():
    assert _service_category("Amazon Textract") == "AI and Machine Learning"
    assert _service_category("Amazon Route 53") == "Networking"


def test_every_answer_is_a_focus_category():
    for name in ("Amazon Simple Email Service", "AmazonRDS", "anything else"):
        assert _service_category(name) in SERVICE_CATEGORIES
