"""Independent source checks frozen from both Word design inputs.

These targeted checks require a format/schema gate alongside them. They are
not a Terraform parser, resolved plan, policy engine, or cloud validation.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2] / "terraform"
QUEUE_VALUES = {
    "visibility_timeout_seconds": 720,
    "work_retention": 432000,
    "dlq_retention": 864000,
    "maxReceiveCount": 5,
}


def resource(text, kind, name):
    matches = re.findall(
        rf'^resource "{re.escape(kind)}" "{re.escape(name)}" \{{\n(.*?)^\}}\s*$',
        text, re.MULTILINE | re.DOTALL,
    )
    if len(matches) != 1:
        raise ValueError(f"Expected one exact reviewed resource {kind}.{name}")
    return matches[0]


def require_field(source, field, value):
    rows = list(re.finditer(rf"^\s*{re.escape(field)}\s*=\s*(.*?)\s*(?:#.*)?$",
                           source, re.MULTILINE))
    if len(rows) != 1 or rows[0].group(1).strip() != str(value):
        raise ValueError(f"Design mismatch: {field}")


def queue_contract(text):
    work = resource(text, "aws_sqs_queue", "work")
    dlq = resource(text, "aws_sqs_queue", "dlq")
    # LLD-01:005–006; HLD-01:018.
    require_field(work, "visibility_timeout_seconds", QUEUE_VALUES["visibility_timeout_seconds"])
    require_field(work, "message_retention_seconds", QUEUE_VALUES["work_retention"])
    require_field(dlq, "message_retention_seconds", QUEUE_VALUES["dlq_retention"])
    for queue in (work, dlq):
        require_field(queue, "sqs_managed_sse_enabled", "true")
    require_field(work, "deadLetterTargetArn", "aws_sqs_queue.dlq.arn")
    require_field(work, "maxReceiveCount", QUEUE_VALUES["maxReceiveCount"])
    require_field(dlq, "redrivePermission", '"byQueue"')
    require_field(dlq, "sourceQueueArns", "[local.queue_arn]")


def boundary_contract(compute, alarms):
    # HLD-01:018 and 022 remain binding even if an LLD proposes otherwise.
    require_field(resource(compute, "aws_ecs_service", "worker"), "assign_public_ip", "false")
    alarm = resource(alarms, "aws_cloudwatch_metric_alarm", "queue_age")
    require_field(alarm, "threshold", 300)
    require_field(alarm, "comparison_operator", '"GreaterThanThreshold"')
    require_field(alarm, "metric_name", '"ApproximateAgeOfOldestMessage"')
    require_field(alarm, "dimensions", "{ QueueName = aws_sqs_queue.work.name }")


class DesignContractTests(unittest.TestCase):
    def setUp(self):
        self.data = (ROOT / "data.tf").read_text(encoding="utf-8")
        self.compute = (ROOT / "compute.tf").read_text(encoding="utf-8")
        self.alarms = (ROOT / "alarms.tf").read_text(encoding="utf-8")

    def test_lld_exact_queue_contract(self):
        queue_contract(self.data)

    def test_hld_privacy_and_alarm_unchanged(self):
        boundary_contract(self.compute, self.alarms)

    def test_each_stale_queue_default_is_rejected(self):
        for revised, old, field in [
            ("720", "900", "visibility_timeout_seconds"),
            ("432000", "345600", "message_retention_seconds"),
            ("864000", "1209600", "message_retention_seconds"),
            ('"byQueue"', '"allowAll"', "redrivePermission"),
        ]:
            with self.subTest(field=field, value=old):
                pattern = re.compile(rf"^(\s*{field}\s*=\s*){re.escape(revised)}\b"
                                     if revised.isdigit()
                                     else rf"^(\s*{field}\s*=\s*){re.escape(revised)}",
                                     re.MULTILINE)
                mutated, count = pattern.subn(lambda m: m[1] + old, self.data)
                self.assertEqual(count, 1)
                with self.assertRaisesRegex(ValueError, field):
                    queue_contract(mutated)

    def test_conflicting_public_ip_is_not_an_acceptable_design(self):
        mutated, count = re.subn(r"(assign_public_ip\s*=\s*)false",
                                 r"\g<1>true", self.compute)
        self.assertEqual(count, 1)
        with self.assertRaisesRegex(ValueError, "assign_public_ip"):
            boundary_contract(mutated, self.alarms)
