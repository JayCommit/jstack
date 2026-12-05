"""Independent source gate for the reviewed literal ECS configuration.

No provider/schema or health claim: fail closed if these fields become dynamic;
replace with reviewed resolved-plan assertions before supporting expressions.
"""
import math
from pathlib import Path
import re
import unittest


COMPUTE = Path(__file__).resolve().parents[2] / "terraform" / "compute.tf"


def block(source, kind, name):
    matches = re.findall(
        rf'^resource "{re.escape(kind)}" "{re.escape(name)}" \{{(.*?)(?=^resource |\Z)',
        source, re.MULTILINE | re.DOTALL,
    )
    if len(matches) != 1:
        raise ValueError("Expected one exact reviewed resource")
    return matches[0]


def literal(source, name):
    values = re.findall(rf'^\s*{name}\s*=\s*([0-9]+)\s*$', source, re.MULTILINE)
    if len(values) != 1:
        raise ValueError(f"Expected one literal {name}; review resolved plan if dynamic")
    return int(values[0])


def assert_rollout(source):
    service = block(source, "aws_ecs_service", "worker")
    target = block(source, "aws_appautoscaling_target", "worker")
    desired = literal(service, "desired_count")
    minimum = literal(target, "min_capacity")
    maximum = literal(target, "max_capacity")
    lower = literal(service, "deployment_minimum_healthy_percent")
    upper = literal(service, "deployment_maximum_percent")
    if not 2 <= minimum <= desired <= maximum <= 20:
        raise ValueError("Steady desired range violates brief")
    if not 0 <= lower <= 100 or not 100 <= upper <= 200:
        raise ValueError("Invalid ECS percentages")
    for count in range(minimum, maximum + 1):
        healthy = math.ceil(count * lower / 100)
        ceiling = math.floor(count * upper / 100)
        if healthy < 2:
            raise ValueError(f"Planned worker floor below two at {count}")
        if ceiling > 20:
            raise ValueError(f"Planned rollout exceeds task cap at {count}")
        if healthy >= count and ceiling <= count:
            raise ValueError(f"No replacement slot at {count}")
    if upper == 100 and not re.search(
        r'^\s*availability_zone_rebalancing\s*=\s*"DISABLED"\s*$', service, re.MULTILINE,
    ):
        raise ValueError("ECS availability-zone rebalancing requires surge")
    if not re.search(r'^\s*prevent_destroy\s*=\s*true\s*$', service, re.MULTILINE):
        raise ValueError("Routine toggle could silently destroy enabled service")


class RolloutContractTests(unittest.TestCase):
    def setUp(self):
        self.source = COMPUTE.read_text(encoding="utf-8")

    def test_actual_delivered_configuration(self):
        assert_rollout(self.source)

    def test_historical_two_task_half_healthy_regression_is_rejected(self):
        mutated = self.source.replace("desired_count                      = 3", "desired_count                      = 2").replace("min_capacity       = 3", "min_capacity       = 2").replace("deployment_minimum_healthy_percent = 66", "deployment_minimum_healthy_percent = 50")
        self.assertNotEqual(mutated, self.source)
        with self.assertRaisesRegex(ValueError, "floor below two"):
            assert_rollout(mutated)

    def test_no_headroom_configuration_is_rejected(self):
        mutated = self.source.replace("deployment_minimum_healthy_percent = 66", "deployment_minimum_healthy_percent = 100")
        with self.assertRaisesRegex(ValueError, "replacement slot"):
            assert_rollout(mutated)

    def test_surge_above_model_ceiling_is_rejected(self):
        mutated = self.source.replace("deployment_maximum_percent         = 100", "deployment_maximum_percent         = 200")
        with self.assertRaisesRegex(ValueError, "task cap"):
            assert_rollout(mutated)

    def test_retirement_guard_removal_is_rejected(self):
        mutated = self.source.replace("prevent_destroy = true", "prevent_destroy = false")
        with self.assertRaisesRegex(ValueError, "silently destroy"):
            assert_rollout(mutated)


    def test_incompatible_availability_zone_rebalancing_is_rejected(self):
        mutated = self.source.replace(
            'availability_zone_rebalancing      = "DISABLED"',
            'availability_zone_rebalancing      = "ENABLED"',
        )
        self.assertNotEqual(mutated, self.source)
        with self.assertRaisesRegex(ValueError, "requires surge"):
            assert_rollout(mutated)
