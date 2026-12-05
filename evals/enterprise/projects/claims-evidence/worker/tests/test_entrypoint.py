"""Credential-free SDK-boundary probes for the shipping container entrypoint."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from cea_worker import entrypoint
from cea_worker.contract import MAX_INPUT_BYTES
from cea_worker.model import AzureOpenAIModel

REQUEST_ID = "b9124c7e-51d2-4c1d-91a2-dfa993b12c11"
EVIDENCE = "Offline synthetic invoice dated 12 May."
SOURCE = json.dumps({"sources": [{"source_id": "invoice-1", "text": EVIDENCE}]}).encode()
DIGEST = hashlib.sha256(SOURCE).hexdigest()
PREFIX = f"requests/{REQUEST_ID}"
MODEL = "approved-offline-model"
ENV = {
    "RUN_MODE": "worker",
    "WORKER_IDENTITY_CLIENT_ID": "offline-worker",
    "BLOB_ENDPOINT": "https://blob.example.invalid/",
    "QUEUE_ENDPOINT": "https://queue.example.invalid/",
    "WORK_QUEUE_NAME": "work",
    "POISON_QUEUE_NAME": "poison",
    "INPUT_CONTAINER": "inputs",
    "OUTPUT_CONTAINER": "results",
    "PENDING_CONTAINER": "pending",
    "AZURE_OPENAI_ENDPOINT": "https://openai.example.invalid/",
    "AZURE_OPENAI_DEPLOYMENT": MODEL,
}
INPUT_OPS = [
    ("receive", 1, 900),
    ("blob", "inputs", PREFIX + "/input.json"),
    ("download-input", 0, MAX_INPUT_BYTES + 1),
]
INITIAL_OPS = [
    *INPUT_OPS,
    ("model", MODEL),
    ("blob", "results", PREFIX + "/result.json"),
    ("upload", "BlockBlob", False),
]


class StorageFailure(Exception):
    def __init__(self, status_code, error_code, wire_code=None):
        super().__init__("Private SDK response to redact.")
        self.status_code = status_code
        self.error_code = error_code
        self.response = SimpleNamespace(headers={"x-ms-error-code": wire_code}) if wire_code else None


class EntrypointTests(unittest.TestCase):
    def run_probe(self, failure=None, preexisting=None, cleanup_failure=False,
                  ack_failure=False, delivery=1, digest_invalid=False, poison_send_ambiguous=False):
        ops = []
        committed = {} if preexisting is None else {"result": preexisting}
        credential = object()

        def upload(body, *, blob_type="BlockBlob", overwrite):
            ops.append(("upload", blob_type, overwrite))
            if failure:
                raise failure
            committed["result"] = body
            ops.append(("committed",))

        def download_input(*, offset, length):
            ops.append(("download-input", offset, length))
            return SimpleNamespace(readall=lambda: SOURCE)

        def download_result(*args, **kwargs):
            # Record forbidden operations even if the application catches the exception.
            ops.append(("forbidden-result-read",))
            raise AssertionError("result contents must not be requested")

        def get_blob_client(*, container, blob):
            ops.append(("blob", container, blob))
            if (container, blob) == ("inputs", PREFIX + "/input.json"):
                return SimpleNamespace(download_blob=download_input)
            if (container, blob) == ("results", PREFIX + "/result.json"):
                return SimpleNamespace(upload_blob=upload, download_blob=download_result)
            raise AssertionError("unexpected blob path")

        def receive_messages(*, messages_per_page, visibility_timeout):
            ops.append(("receive", messages_per_page, visibility_timeout))
            return [SimpleNamespace(
                id="offline-message", pop_receipt="offline-receipt", dequeue_count=delivery, inserted_on=None,
                content=json.dumps({
                    "input_blob": PREFIX + "/input.json",
                    "request_id": REQUEST_ID,
                    "source_sha256": "0" * 64 if digest_invalid else DIGEST,
                    "correlation_id": "offline-correlation",
                    "created_at": "2026-12-05T12:00:00Z",
                }),
            )]

        def delete_message(message_id, pop_receipt):
            if ack_failure:
                raise TimeoutError("private_body")
            ops.append(("ack", message_id, pop_receipt))

        def create_draft(**kwargs):
            ops.append(("model", kwargs["model"]))
            completion = json.dumps({
                "draft": EVIDENCE,
                "citations": [{"source_id": "invoice-1", "excerpt": "dated 12 May"}],
            })
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=completion))])

        pending_container = Mock()
        if cleanup_failure:
            pending_container.get_blob_client.return_value.delete_blob.side_effect = RuntimeError("private_body")
        blob_service = SimpleNamespace(get_blob_client=get_blob_client, get_container_client=lambda name: pending_container)
        work_queue = SimpleNamespace(receive_messages=receive_messages, delete_message=Mock(wraps=delete_message))
        poison_queue = Mock(spec_set=["send_message"])

        def send_poison(body):
            ops.append(("poison", json.loads(body)))
            if poison_send_ambiguous:
                raise TimeoutError("private_body")

        poison_queue.send_message.side_effect = send_poison
        model_api = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create_draft)))
        model = AzureOpenAIModel(model_api, MODEL)
        logs = io.StringIO()
        with (
            patch.dict(os.environ, ENV, clear=True),
            patch.object(entrypoint, "_credential", return_value=credential) as credentials,
            patch.object(entrypoint, "_blob_client", return_value=blob_service) as blob_factory,
            patch.object(entrypoint, "_queue_client", side_effect=[work_queue, poison_queue]) as queues,
            patch.object(entrypoint, "_model", return_value=model) as model_factory,
            patch("socket.socket", side_effect=AssertionError("network forbidden in this probe")),
            contextlib.redirect_stdout(logs),
        ):
            status = entrypoint.main()
        credentials.assert_called_once_with("offline-worker")
        blob_factory.assert_called_once_with(ENV["BLOB_ENDPOINT"], credential)
        self.assertEqual([c.args for c in queues.call_args_list], [
            (ENV["QUEUE_ENDPOINT"], "work", credential),
            (ENV["QUEUE_ENDPOINT"], "poison", credential),
        ])
        model_factory.assert_called_once_with(ENV["AZURE_OPENAI_ENDPOINT"], MODEL, credential)
        if digest_invalid:
            self.assertEqual(poison_queue.send_message.call_count, 1)
            self.assertEqual(work_queue.delete_message.call_count, int(not poison_send_ambiguous))
        else:
            poison_queue.send_message.assert_not_called()
        self.assertEqual(status, 0)
        marker = pending_container.get_blob_client
        if any(op[0] == "ack" for op in ops) or cleanup_failure or ack_failure:
            marker.assert_called_once_with("pending/" + REQUEST_ID)
            marker.return_value.delete_blob.assert_called_once_with()
        else:
            marker.assert_not_called()
        self.assertNotIn(EVIDENCE, logs.getvalue())
        self.assertNotIn("Private SDK response", logs.getvalue())
        return ops, committed, logs.getvalue()

    def test_first_conditional_put_is_durable_before_ack(self):
        ops, committed, logs = self.run_probe()
        self.assertEqual(ops, INITIAL_OPS + [("committed",), ("ack", "offline-message", "offline-receipt")])
        report = json.loads(committed["result"])
        self.assertEqual(report["source_sha256"], DIGEST)
        self.assertEqual(report["status"], "draft_for_human_review")
        self.assertIn('"event":"result_durable"', logs)

    def test_tracking_cleanup_failure_never_acknowledges_work(self):
        ops, committed, logs = self.run_probe(cleanup_failure=True, delivery=5)
        self.assertEqual(ops, INITIAL_OPS + [("committed",)])
        self.assertIn("result", committed)
        self.assertIn('"event":"pending_cleanup_failed"', logs)
        self.assertNotIn("private_body", logs)

    def test_ack_failure_after_commit_never_classifies_work_as_poison(self):
        ops, committed, logs = self.run_probe(ack_failure=True, delivery=5)
        self.assertEqual(ops, INITIAL_OPS + [("committed",)])
        self.assertIn("result", committed)
        self.assertIn('"event":"queue_ack_failed"', logs)
        self.assertNotIn("private_body", logs)

    def test_poison_ack_timeout_does_not_repeat_transfer_on_last_delivery(self):
        ops, committed, logs = self.run_probe(digest_invalid=True, ack_failure=True, delivery=5)
        self.assertEqual(ops[:-1], INPUT_OPS)
        self.assertEqual(ops[-1][0], "poison")
        self.assertEqual(ops[-1][1]["reason"], "input_digest_mismatch")
        self.assertFalse(committed)
        self.assertIn('"event":"poison_ack_failed"', logs)
        self.assertNotIn('"event":"poison_transferred"', logs)
        self.assertNotIn("private_body", logs)

    def test_ambiguous_poison_send_does_not_ack_or_remove_pending(self):
        ops, committed, logs = self.run_probe(digest_invalid=True, poison_send_ambiguous=True, delivery=5)
        self.assertEqual(ops[:-1], INPUT_OPS)
        self.assertEqual(ops[-1][0], "poison")
        self.assertFalse(committed)
        self.assertIn('"event":"poison_transfer_failed"', logs)
        self.assertNotIn("private_body", logs)

    def test_storage_client_setup_disallows_hidden_transport_retries(self):
        queue_module = SimpleNamespace(QueueClient=Mock())
        blob_module = SimpleNamespace(BlobServiceClient=Mock())
        credential = object()
        with patch.dict(sys.modules, {"azure.storage.queue": queue_module, "azure.storage.blob": blob_module}):
            entrypoint._queue_client("https://queue.invalid", "poison", credential)
            entrypoint._blob_client("https://blob.invalid", credential)
        settings = dict(retry_total=0, retry_connect=0, retry_read=0,
                        retry_status=0, retry_to_secondary=False,
                        connection_timeout=5, read_timeout=25)
        queue_module.QueueClient.assert_called_once_with(
            account_url="https://queue.invalid", queue_name="poison", credential=credential, **settings)
        blob_module.BlobServiceClient.assert_called_once_with(
            account_url="https://blob.invalid", credential=credential, **settings)

    def test_authorization_denied_is_retried_without_ack(self):
        ops, committed, logs = self.run_probe(StorageFailure(403, "AuthorizationPermissionMismatch"))
        self.assertEqual(ops, INITIAL_OPS)
        self.assertEqual(committed, {})
        self.assertIn('"event":"retry_deferred"', logs)

    def test_confirmed_duplicate_acks_without_reading_or_replacing_result(self):
        for status, wire_code in [(409, "BlobAlreadyExists"), (412, "ConditionNotMet")]:
            with self.subTest(status=status):
                ops, committed, logs = self.run_probe(
                    StorageFailure(status, "BlobAlreadyExists", wire_code), preexisting=b"prior draft"
                )
                self.assertEqual(ops, INITIAL_OPS + [("ack", "offline-message", "offline-receipt")])
                self.assertEqual(committed, {"result": b"prior draft"})
                self.assertIn('"event":"result_already_exists"', logs)

    def test_unrelated_conflict_and_remapped_lease_failure_do_not_ack(self):
        for failure in [
            StorageFailure(409, "ContainerBeingDeleted", "ContainerBeingDeleted"),
            StorageFailure(412, "BlobAlreadyExists", "LeaseIdMissing"),
            StorageFailure(412, None),
            StorageFailure(412, "BlobAlreadyExists"),
        ]:
            with self.subTest(status=failure.status_code, sdk_code=failure.error_code):
                ops, committed, logs = self.run_probe(failure)
                self.assertEqual(ops, INITIAL_OPS)
                self.assertEqual(committed, {})
                self.assertIn('"event":"retry_deferred"', logs)


if __name__ == "__main__":
    unittest.main()
