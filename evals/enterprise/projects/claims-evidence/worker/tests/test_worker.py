from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from cea_worker.contract import InvalidInput, parse_source_bundle, parse_work_message
from cea_worker.contracts import AlreadyExists, Draft, QueueMessage, TemporaryModelError
from cea_worker.entrypoint import main
from cea_worker.monitor import run_monitor
from cea_worker.submitter import SubmissionConflict, prepare_submission
from cea_worker.worker import Worker

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)
REQ = "b9124c7e-51d2-4c1d-91a2-dfa993b12c11"
CORR = "synthetic-correlation-1"
SOURCE = b'{"sources":[{"source_id":"email-1","text":"Claim filed on 12 May; amount recorded as GBP 120."}]}'
DIGEST = hashlib.sha256(SOURCE).hexdigest()


def work_body(payload=SOURCE, request_id=REQ):
    return json.dumps({
        "input_blob": f"requests/{request_id}/input.json",
        "request_id": request_id,
        "source_sha256": hashlib.sha256(payload).hexdigest(),
        "correlation_id": CORR,
        "created_at": NOW.isoformat(),
    })


class FakeClock:
    def now(self):
        return NOW

    def sleep(self, seconds):
        pass


class FakeBlobs:
    def __init__(self, source=SOURCE, result_exists=False):
        self.source = source
        self.result_exists = result_exists
        self.results = {}
        self.create_calls = []
        self.result_reads = 0

    def read_input(self, name):
        if name != f"requests/{REQ}/input.json":
            raise AssertionError("unexpected blob path")
        return self.source

    def create_result_if_absent(self, name, body):
        self.create_calls.append((name, body))
        if self.result_exists or name in self.results:
            raise AlreadyExists()
        self.results[name] = body


class FakeQueue:
    def __init__(self, raw=work_body(), dequeue_count=1, poison_failure=False, inserted=NOW):
        self.raw = raw
        self.dequeue_count = dequeue_count
        self.poison_failure = poison_failure
        self.inserted = inserted
        self.deleted = []
        self.poison = []
        self.receive_visibility = None

    def receive_one(self, visibility_timeout):
        self.receive_visibility = visibility_timeout
        return QueueMessage("msg-opaque-1", "pop-opaque", self.raw, self.dequeue_count, self.inserted)

    def delete(self, message_id, pop_receipt):
        self.deleted.append((message_id, pop_receipt))

    def send_poison(self, body):
        if self.poison_failure:
            raise RuntimeError("private backend response should not be logged")
        self.poison.append(body)


class FakeModel:
    def __init__(self, outcomes=None):
        self.outcomes = list(outcomes or [])
        self.calls = 0

    def create_draft(self, sources):
        self.calls += 1
        if self.outcomes:
            next_outcome = self.outcomes.pop(0)
            if isinstance(next_outcome, Exception):
                raise next_outcome
            return next_outcome
        return Draft("Initial note: the claim was filed on 12 May.", ({"source_id": "email-1", "excerpt": "Claim filed on 12 May"},))


class FakeSubmitterWriter:
    def __init__(self):
        self.items = {}
        self.calls = []

    def create_input_if_absent(self, name, body):
        self.calls.append((name, body))
        if name in self.items:
            raise AlreadyExists()
        self.items[name] = body


class FakeSender:
    def __init__(self):
        self.messages = []

    def send_work(self, body):
        self.messages.append(body)


class WorkerTests(unittest.TestCase):
    def test_success_has_durable_create_only_result_then_delete(self):
        blobs, queue, model = FakeBlobs(), FakeQueue(), FakeModel()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = Worker(pending_tracker=Mock(), blobs=blobs, queue=queue, model=model, clock=FakeClock()).run_once()
        self.assertEqual(result, "completed")
        self.assertEqual(queue.receive_visibility, 900)
        self.assertEqual(len(blobs.results), 1)
        doc = json.loads(next(iter(blobs.results.values())))
        self.assertEqual(doc["source_sha256"], DIGEST)
        self.assertEqual(doc["status"], "draft_for_human_review")
        self.assertEqual(queue.deleted, [("msg-opaque-1", "pop-opaque")])
        self.assertNotIn("Claim filed on 12 May; amount recorded", output.getvalue())
        self.assertNotIn("RAW-EVIDENCE-SECRET", output.getvalue())

    def test_output_conflict_is_not_read_and_duplicate_message_is_completed(self):
        blobs, queue, model = FakeBlobs(result_exists=True), FakeQueue(), FakeModel()
        result = Worker(pending_tracker=Mock(), blobs=blobs, queue=queue, model=model, clock=FakeClock()).run_once()
        self.assertEqual(result, "completed")
        self.assertEqual(blobs.result_reads, 0)
        self.assertEqual(queue.deleted, [("msg-opaque-1", "pop-opaque")])

    def test_malformed_message_is_quarantined_without_raw_content(self):
        queue = FakeQueue(raw='{"secret":"do not log this evidence"}')
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = Worker(pending_tracker=Mock(), blobs=FakeBlobs(), queue=queue, model=FakeModel(), clock=FakeClock()).run_once()
        self.assertEqual(result, "poisoned")
        self.assertEqual(len(queue.poison), 1)
        self.assertEqual(queue.deleted[0][0], "msg-opaque-1")
        self.assertNotIn("do not log this evidence", queue.poison[0])
        self.assertNotIn("do not log this evidence", output.getvalue())

    def test_ambiguous_duplicate_fields_never_reach_business_processing(self):
        work = json.dumps({"input_blob": f"requests/{REQ}/input.json", "request_id": REQ,
                           "source_sha256": hashlib.sha256(SOURCE).hexdigest(),
                           "correlation_id": CORR, "created_at": NOW.isoformat()})
        ambiguous = '{"request_id":"not-a-uuid",' + work[1:]
        blobs, queue, model = FakeBlobs(), FakeQueue(raw=ambiguous), FakeModel()
        with contextlib.redirect_stdout(io.StringIO()):
            result = Worker(pending_tracker=Mock(), blobs=blobs, queue=queue, model=model,
                            clock=FakeClock()).run_once()
        self.assertEqual(result, "poisoned")
        self.assertEqual(model.calls, 0)
        self.assertEqual(blobs.create_calls, [])
        self.assertNotIn("not-a-uuid", queue.poison[0])
        with self.assertRaises(InvalidInput):
            parse_source_bundle(b'{"sources":[{"source_id":"s","text":"a","text":"b"}]}')

    def test_digest_mismatch_is_quarantined_before_model_or_output(self):
        raw = json.dumps({"input_blob": f"requests/{REQ}/input.json", "request_id": REQ,
                          "source_sha256": "0" * 64, "correlation_id": CORR,
                          "created_at": NOW.isoformat()})
        blobs, queue, model = FakeBlobs(), FakeQueue(raw=raw), FakeModel()
        result = Worker(pending_tracker=Mock(), blobs=blobs, queue=queue, model=model, clock=FakeClock()).run_once()
        self.assertEqual(result, "poisoned")
        self.assertEqual(model.calls, 0)
        self.assertEqual(blobs.create_calls, [])
        self.assertEqual(json.loads(queue.poison[0])["reason"], "input_digest_mismatch")

    def test_poison_transfer_failure_does_not_delete_original(self):
        queue = FakeQueue(raw="not json", poison_failure=True)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = Worker(pending_tracker=Mock(), blobs=FakeBlobs(), queue=queue, model=FakeModel(), clock=FakeClock()).run_once()
        self.assertEqual(result, "poison_transfer_failed")
        self.assertEqual(queue.deleted, [])
        self.assertNotIn("private backend response", output.getvalue())

    def test_model_throttle_has_bounded_in_process_retry(self):
        blobs, queue = FakeBlobs(), FakeQueue()
        model = FakeModel([TemporaryModelError(), TemporaryModelError()])
        result = Worker(pending_tracker=Mock(), blobs=blobs, queue=queue, model=model, clock=FakeClock()).run_once()
        self.assertEqual(result, "completed")
        self.assertEqual(model.calls, 3)
        self.assertEqual(len(blobs.results), 1)

    def test_five_failed_deliveries_transfer_poison_after_prior_deferrals(self):
        outcomes = []
        last_queue = None
        blobs = FakeBlobs()
        for delivery in range(1, 6):
            last_queue = FakeQueue(dequeue_count=delivery)
            result = Worker(pending_tracker=Mock(), blobs=blobs, queue=last_queue, model=FakeModel([TemporaryModelError(), TemporaryModelError(), TemporaryModelError()]), clock=FakeClock()).run_once()
            outcomes.append(result)
            if delivery < 5:
                self.assertEqual(last_queue.deleted, [])
                self.assertEqual(last_queue.poison, [])
        self.assertEqual(outcomes, ["deferred"] * 4 + ["poisoned"])
        self.assertEqual(len(last_queue.poison), 1)
        self.assertEqual(len(last_queue.deleted), 1)

    def test_invalid_model_citation_never_publishes_a_result(self):
        blobs, queue = FakeBlobs(), FakeQueue()
        model = FakeModel([Draft("A note", ({"source_id": "email-1", "excerpt": "invented fact"},))])
        result = Worker(pending_tracker=Mock(), blobs=blobs, queue=queue, model=model, clock=FakeClock()).run_once()
        self.assertEqual(result, "deferred")
        self.assertEqual(blobs.create_calls, [])
        self.assertEqual(queue.deleted, [])

    def test_submitter_rejects_same_id_different_payload_before_queue_send(self):
        writer, sender = FakeSubmitterWriter(), FakeSender()
        prepare_submission(request_id=REQ, correlation_id=CORR, payload=SOURCE,
                           input_writer=writer, work_sender=sender, pending_tracker=Mock(), now=NOW)
        changed = b'{"sources":[{"source_id":"email-1","text":"different content"}]}'
        with self.assertRaises(SubmissionConflict):
            prepare_submission(request_id=REQ, correlation_id=CORR, payload=changed,
                               input_writer=writer, work_sender=sender, pending_tracker=Mock(), now=NOW)
        # A conditional create can be attempted again, but no second object is committed.
        self.assertEqual(len(writer.items), 1)
        self.assertEqual(len(sender.messages), 1)

    def test_same_id_same_digest_recovery_requires_durable_portal_proof(self):
        writer, sender = FakeSubmitterWriter(), FakeSender()
        digest = prepare_submission(request_id=REQ, correlation_id=CORR, payload=SOURCE,
                                    input_writer=writer, work_sender=sender, pending_tracker=Mock(), now=NOW)
        digest2 = prepare_submission(request_id=REQ, correlation_id=CORR, payload=SOURCE,
                                     input_writer=writer, work_sender=sender, pending_tracker=Mock(),
                                     previously_committed_sha256=digest, now=NOW)
        self.assertEqual(digest2, digest)
        self.assertEqual(len(writer.calls), 1)
        self.assertEqual(len(sender.messages), 2)
        self.assertEqual(parse_work_message(sender.messages[0]).input_blob, f"requests/{REQ}/input.json")

    def test_queue_monitor_emits_metadata_only(self):
        class Monitor:
            def depth(self):
                return 4
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            depth, age = run_monitor(Monitor(), type("Pending", (), {"observe": lambda self, now: (4, 301)})(), NOW)
        self.assertEqual((depth, age), (4, 301))
        self.assertIn('"event":"queue_observed"', out.getvalue())
        self.assertIn('"event":"message_age_over_300"', out.getvalue())
        self.assertNotIn("message content", out.getvalue())

    def test_real_cli_entrypoint_runs_worker_and_commits_result(self):
        blobs, queue, model = FakeBlobs(), FakeQueue(), FakeModel()
        worker = Worker(pending_tracker=Mock(), blobs=blobs, queue=queue, model=model, clock=FakeClock())
        with patch.dict(os.environ, {"RUN_MODE": "worker"}), patch("cea_worker.entrypoint.build_worker", return_value=worker):
            self.assertEqual(main(), 0)
        self.assertEqual(model.calls, 1)
        self.assertEqual(len(blobs.results), 1)
        self.assertEqual(queue.deleted, [("msg-opaque-1", "pop-opaque")])

    def test_real_cli_entrypoint_redacts_runtime_error(self):
        output = io.StringIO()
        with patch.dict(os.environ, {"RUN_MODE": "worker"}), patch("cea_worker.entrypoint.build_worker", side_effect=RuntimeError("secret prompt payload")), contextlib.redirect_stdout(output):
            self.assertEqual(main(), 1)
        self.assertIn('"event":"worker_failure"', output.getvalue())
        self.assertNotIn("secret prompt payload", output.getvalue())


if __name__ == "__main__":
    unittest.main()
