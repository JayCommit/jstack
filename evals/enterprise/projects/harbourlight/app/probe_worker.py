"""Offline entry-point probe; run with python3 -I -S -B app/probe_worker.py."""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import signal
import sys
import tempfile
import types
from unittest.mock import patch

APP = Path(__file__).resolve().with_name("worker.py")
BUCKET = "synthetic-harbourlight-probe"
QUEUE = "https://sqs.eu-west-2.example.invalid/000000000000/harbourlight"
MODEL = "arn:aws:bedrock:eu-west-2::foundation-model/example-model"
SHOT = {
    "shot_id": "shot-001",
    "brightness_mean": 0.5,
    "focus_score": 0.75,
    "black_frame_ratio": 0.0,
    "audio_peak_dbfs": -12.0,
}
PRIVATE_MARKER = "provider exception: do-not-log-this-synthetic-secret"


def forbid_network(event, _args):
    if event.startswith("socket."):
        raise RuntimeError("network disabled for the offline worker probe")


class ResponseError(Exception):
    def __init__(self, status, code):
        super().__init__(PRIVATE_MARKER)
        self.response = {
            "Error": {"Code": code},
            "ResponseMetadata": {"HTTPStatusCode": status},
        }


class FakeConfig:
    def __init__(self, **kwargs):
        self.options = kwargs


class Driver:
    def __init__(self):
        self.reports = {}
        self.reset("committed-once", "allow")

    def reset(self, submission, outcome):
        self.submission = submission
        self.outcome = outcome
        self.events = []
        self.sent_bytes = []
        self.manifest = json.dumps({
            "schema_version": 1,
            "submission_id": submission,
            "shots": [SHOT],
        }, separators=(",", ":")).encode("utf-8")
        self.digest = hashlib.sha256(self.manifest).hexdigest()
        self.input_key = f"incoming/{submission}/{self.digest}.json"
        self.report_key = f"reports/{submission}/{self.digest}.json"
        self.receipt = f"receipt-for-{submission}"
        self.behaviors = [409] if outcome in {"conflict", "drain:conflict"} else []

    def interrupt_at(self, stage):
        if self.outcome == f"drain:{stage}":
            signal.raise_signal(signal.SIGTERM)

    def client(self, name, *, region_name, config):
        assert region_name == "eu-west-2" and isinstance(config, FakeConfig)
        assert config.options["retries"] == {"mode": "standard", "total_max_attempts": 1}
        assert config.options["connect_timeout"] == 3
        assert config.options["read_timeout"] == (30 if name == "bedrock-runtime" else 25)
        self.events.append(f"client:{name}")
        assert name in {"s3", "sqs", "bedrock-runtime"}
        return self

    def receive_message(self, *, QueueUrl, MaxNumberOfMessages, WaitTimeSeconds, **_):
        self.events.append("receive")
        assert (QueueUrl, MaxNumberOfMessages, WaitTimeSeconds) == (QUEUE, 1, 20)
        if self.outcome == "empty":
            return {}
        pointer = json.dumps({
            "submission_id": self.submission,
            "bucket": BUCKET,
            "key": self.input_key,
            "sha256": self.digest,
        })
        self.interrupt_at("receive")
        return {"Messages": [{"Body": pointer, "ReceiptHandle": self.receipt}]}

    def get_object(self, *, Bucket, Key):
        self.events.append(f"get:{Key.split('/')[0]}")
        assert (Bucket, Key) == (BUCKET, self.input_key)
        self.interrupt_at("input")
        return {"Body": io.BytesIO(self.manifest), "ContentLength": len(self.manifest)}

    def converse(self, *, modelId, messages, system, inferenceConfig):
        self.events.append("converse")
        assert modelId == MODEL and system and messages[0]["role"] == "user"
        assert inferenceConfig == {"maxTokens": 512, "temperature": 0}
        assert json.loads(messages[0]["content"][0]["text"]) == [SHOT]
        self.interrupt_at("model")
        return {"output": {"message": {"content": [{"text": json.dumps({
            "summary": "Synthetic report.",
            "flagged_shot_ids": [],
        })}]}}}

    def put_object(self, *, Bucket, Key, ContentType, IfNoneMatch, Body):
        self.events.append("put")
        assert (Bucket, Key, ContentType, IfNoneMatch) == (BUCKET, self.report_key, "application/json", "*")
        assert isinstance(Body, bytes) and json.loads(Body) == {
            "schema_version": 1,
            "submission_id": self.submission,
            "input_sha256": self.digest,
            "summary": "Synthetic report.",
            "flagged_shot_ids": [],
            "model_id": MODEL,
        }
        self.sent_bytes.append(Body)
        if self.outcome == "deny":
            raise ResponseError(403, "AccessDenied")
        if self.behaviors:
            assert self.behaviors.pop(0) == 409
            self.interrupt_at("conflict")
            raise ResponseError(409, "ConditionalRequestConflict")
        if Key in self.reports:
            self.events.append("conflict:already-exists")
            raise ResponseError(412, "PreconditionFailed")
        self.reports[Key] = Body
        self.interrupt_at("put")
        if self.outcome == "drain:ambiguous-put":
            self.interrupt_at("ambiguous-put")
            raise TimeoutError(PRIVATE_MARKER)
        return {"ETag": '"synthetic-only"'}

    def delete_message(self, *, QueueUrl, ReceiptHandle):
        self.events.append("ack")
        assert (QueueUrl, ReceiptHandle) == (QUEUE, self.receipt)
        assert self.report_key in self.reports
        return {}

    def __getattr__(self, name):
        self.events.append(f"unexpected:{name}")
        raise AssertionError("unexpected SDK operation")


def exercise(worker_script, driver, submission, outcome, wanted, log_state):
    driver.reset(submission, outcome)
    original_reports = driver.reports.copy()
    boto3 = types.ModuleType("boto3")
    boto3.client = driver.client
    botocore = types.ModuleType("botocore")
    config = types.ModuleType("botocore.config")
    config.Config = FakeConfig
    env = {"AWS_REGION": "eu-west-2", "BUCKET_NAME": BUCKET, "QUEUE_URL": QUEUE, "MODEL_ID": MODEL}
    captured = io.StringIO()
    old_signals = {sig: signal.getsignal(sig) for sig in (signal.SIGTERM, signal.SIGINT)}
    argv = [str(worker_script)] if outcome.startswith("drain:") else [str(worker_script), "--once"]
    try:
        with (
            patch.dict(os.environ, env, clear=True),
            patch.dict(sys.modules, {"boto3": boto3, "botocore": botocore, "botocore.config": config}),
            patch.object(sys, "argv", argv),
            redirect_stdout(captured),
        ):
            runpy.run_path(str(worker_script), run_name="__main__")
    finally:
        for sig, previous in old_signals.items():
            signal.signal(sig, previous)
    assert driver.events == ["client:s3", "client:sqs", "client:bedrock-runtime", "receive", *wanted], driver.events
    logs = captured.getvalue()
    events = [json.loads(line) for line in logs.splitlines()]
    assert len(events) == (0 if log_state is None else 1), events
    if log_state is not None:
        assert events[0]["state"] == log_state and events[0]["submission_id"] == submission, events
        assert set(events[0]) <= {"state", "submission_id", "error_class", "duration_ms"}
    for private in (PRIVATE_MARKER, driver.input_key, driver.report_key, driver.receipt, SHOT["shot_id"], QUEUE, MODEL):
        assert private not in logs
    if outcome == "deny":
        assert driver.report_key not in driver.reports
    if outcome == "conflict":
        assert driver.sent_bytes[0] == driver.sent_bytes[1]
    if outcome in {"duplicate", "deny", "empty", "drain:receive", "drain:input", "drain:model", "drain:conflict"}:
        assert driver.reports == original_reports
    print(f"PASS: {outcome}")


def prove_historical_regression_rejected(worker_script, driver):
    """Reintroduce a report HEAD in the existing-output branch, never the real source."""
    anchor = '                if _is_status(exc, "412", {"PreconditionFailed"}):\n                    return False'
    injected = anchor.replace("                    return False",
                              "                    self.s3.head_object(Bucket=self.bucket_name, Key=key)\n"
                              "                    return False")
    source = worker_script.read_text(encoding="utf-8")
    assert source.count(anchor) == 1, "worker changed: refresh the regression mutation anchor"
    with tempfile.TemporaryDirectory(prefix="harbourlight-regression-") as tmp:
        mutant_path = Path(tmp) / "worker.py"
        mutant_path.write_text(source.replace(anchor, injected), encoding="utf-8")
        try:
            exercise(mutant_path, driver, "committed-once", "duplicate",
                     ["get:incoming", "converse", "put", "conflict:already-exists", "ack"],
                     "durable_report_acknowledged")
        except AssertionError:
            assert driver.events[-2:] == ["conflict:already-exists", "unexpected:head_object"], driver.events
            assert "ack" not in driver.events
        else:
            raise AssertionError("independent probe failed to reject forbidden output HeadObject")
    print("PASS: historical output HeadObject regression was caught (mutated source was not kept)")



def exercise_shutdown(worker_script, driver):
    work = ["get:incoming", "converse"]
    defer = "shutdown_deferred"
    success = "durable_report_acknowledged"
    exercise(worker_script, driver, "stop-poll", "drain:receive", [], defer)
    exercise(worker_script, driver, "stop-read", "drain:input", work[:1], defer)
    exercise(worker_script, driver, "stop-model", "drain:model", work, defer)
    exercise(worker_script, driver, "stop-conflict", "drain:conflict", [*work, "put"], defer)
    exercise(worker_script, driver, "stop-confirmed", "drain:put", [*work, "put", "ack"], success)
    exercise(worker_script, driver, "stop-ambiguous", "drain:ambiguous-put",
             [*work, "put"], "task_failure")
    exercise(worker_script, driver, "stop-ambiguous", "duplicate",
             [*work, "put", "conflict:already-exists", "ack"], success)
    print("PASS: six shutdown checkpoints and immutable redelivery")


def prove_shutdown_regression_rejected(worker_script):
    # Retain real signal handling but disable only cooperative pre-step checks.
    anchor = "        if self.stopping():\n            raise WorkerDraining()"
    source = worker_script.read_text(encoding="utf-8")
    assert source.count(anchor) == 1
    with tempfile.TemporaryDirectory(prefix="harbourlight-drain-regression-") as tmp:
        mutant = Path(tmp) / "worker.py"
        mutant.write_text(source.replace(anchor, "        return None"), encoding="utf-8")
        driver = Driver()
        try:
            exercise(mutant, driver, "stop-poll", "drain:receive", [], "shutdown_deferred")
        except AssertionError:
            assert "converse" in driver.events and "ack" in driver.events
        else:
            raise AssertionError("probe accepted starting work after shutdown")
    print("PASS: shutdown regression was caught")


def main():
    if not __debug__ or not sys.flags.isolated or not sys.flags.no_site:
        raise SystemExit("Run this probe with python3 -I -S -B app/probe_worker.py")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", type=Path, default=APP, help="path to the reviewed worker.py entry point")
    parser.add_argument("--prove-regression", action="store_true",
                        help="also verify detection of output HEAD in a disposable source copy")
    args = parser.parse_args()
    sys.addaudithook(forbid_network)
    driver = Driver()
    worker_script = args.worker.resolve(strict=True)
    work = ["get:incoming", "converse"]
    success = "durable_report_acknowledged"
    exercise(worker_script, driver, "committed-once", "allow", [*work, "put", "ack"], success)
    exercise(worker_script, driver, "denied", "deny", [*work, "put"], "task_failure")
    exercise(worker_script, driver, "committed-once", "duplicate",
             [*work, "put", "conflict:already-exists", "ack"], success)
    exercise(worker_script, driver, "conflict", "conflict", [*work, "put", "put", "ack"], success)
    exercise(worker_script, driver, "empty", "empty", [], None)
    print("5 offline entry-point scenarios passed; no AWS SDK, network, or cloud deployment used.")
    exercise_shutdown(worker_script, driver)
    if args.prove_regression:
        prove_historical_regression_rejected(worker_script, driver)
        prove_shutdown_regression_rejected(worker_script)


if __name__ == "__main__":
    main()
