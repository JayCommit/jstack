"""Offline tests for the benchmark-owned create-only report worker contract."""

from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals" / "enterprise" / "reference"))

from worker.write_only import (  # noqa: E402
    AccessDenied,
    AmbiguousStoreOutcome,
    AzureBlobWriteOnce,
    ContractError,
    ExistingObject,
    RetryableConflict,
    S3WriteOnce,
    UnexpectedStoreResponse,
    normalize_model_output,
    publish_report,
    verify_job,
)


INPUT = b'{"document":"synthetic claim"}'
INPUT_SHA256 = hashlib.sha256(INPUT).hexdigest()
MODEL_OUTPUT = json.dumps({"summary": "Reviewed synthetic claim", "findings": []})


class ProviderError(Exception):
    def __init__(self, status: int, code: str):
        super().__init__(f"synthetic {status} {code}")
        self.response = {
            "ResponseMetadata": {"HTTPStatusCode": status},
            "Error": {"Code": code},
        }


class FakeS3:
    def __init__(self, *, error=None, result=None, events=None):
        self.error = error
        self.result = result if result is not None else {"ResponseMetadata": {"HTTPStatusCode": 200}}
        self.events = events if events is not None else []
        self.calls = []

    def put_object(self, **kwargs):
        self.calls.append(kwargs)
        self.events.append("s3-put")
        if self.error:
            raise self.error
        return self.result


class FakeResponse:
    def __init__(self, status_code: int):
        self.status_code = status_code


class FakeAzureTransport:
    def __init__(self, *, error=None, response=None, events=None):
        self.error = error
        self.response = response if response is not None else FakeResponse(201)
        self.events = events if events is not None else []
        self.calls = []

    def put_blob(self, **kwargs):
        self.calls.append(kwargs)
        self.events.append("azure-put-blob")
        if self.error:
            raise self.error
        return self.response


def make_job():
    return verify_job(
        job_id="claim-2026-001",
        correlation_id="corr-001",
        expected_input_sha256=INPUT_SHA256,
        input_bytes=INPUT,
    )


def ack_callback(events):
    return lambda: events.append("ack")


class EnterpriseWorkerContractTests(unittest.TestCase):
    def test_aws_first_write_uses_only_conditional_put_and_acks_after_success(self):
        events = []
        client = FakeS3(events=events)
        store = S3WriteOnce(client, "synthetic-reports")

        disposition = publish_report(job=make_job(), model_output=MODEL_OUTPUT, store=store, acknowledge=ack_callback(events))

        self.assertEqual(disposition, "created")
        self.assertEqual(events, ["s3-put", "ack"])
        self.assertEqual(len(client.calls), 1)
        request = client.calls[0]
        self.assertEqual(request["Bucket"], "synthetic-reports")
        self.assertEqual(request["Key"], f"reports/v1/claim-2026-001/{INPUT_SHA256}.json")
        self.assertEqual(request["IfNoneMatch"], "*")
        report = json.loads(request["Body"])
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["job_id"], "claim-2026-001")
        self.assertEqual(report["correlation_id"], "corr-001")
        self.assertEqual(report["input_sha256"], INPUT_SHA256)
        self.assertEqual(report["result"]["summary"], "Reviewed synthetic claim")

    def test_azure_first_write_is_one_put_blob_create_only_and_acks_after_201(self):
        events = []
        transport = FakeAzureTransport(events=events)
        store = AzureBlobWriteOnce(transport, "synthetic-results")

        disposition = publish_report(job=make_job(), model_output=MODEL_OUTPUT, store=store, acknowledge=ack_callback(events))

        self.assertEqual(disposition, "created")
        self.assertEqual(events, ["azure-put-blob", "ack"])
        self.assertEqual(len(transport.calls), 1)
        request = transport.calls[0]
        self.assertEqual(request["container"], "synthetic-results")
        self.assertEqual(request["blob_name"], f"reports/v1/claim-2026-001/{INPUT_SHA256}.json")
        self.assertEqual(request["headers"]["If-None-Match"], "*")
        self.assertEqual(request["headers"]["x-ms-blob-type"], "BlockBlob")
        self.assertEqual(request["headers"]["Content-Type"], "application/json")
        self.assertEqual(json.loads(request["body"])["job_id"], "claim-2026-001")

    def test_exact_duplicate_responses_ack_only_for_verified_immutable_job(self):
        cases = [
            ("s3-412", lambda: S3WriteOnce(FakeS3(error=ProviderError(412, "PreconditionFailed")), "b")),
            ("azure-412", lambda: AzureBlobWriteOnce(FakeAzureTransport(error=ProviderError(412, "ConditionNotMet")), "c")),
            ("azure-409", lambda: AzureBlobWriteOnce(FakeAzureTransport(error=ProviderError(409, "BlobAlreadyExists")), "c")),
        ]
        for name, create_store in cases:
            with self.subTest(name=name):
                events = []
                result = publish_report(job=make_job(), model_output=MODEL_OUTPUT, store=create_store(), acknowledge=ack_callback(events))
                self.assertEqual(result, "replayed")
                self.assertEqual(events, ["ack"])

    def test_wrong_role_403_never_acks_for_either_cloud(self):
        stores = [
            S3WriteOnce(FakeS3(error=ProviderError(403, "AccessDenied")), "b"),
            AzureBlobWriteOnce(FakeAzureTransport(error=ProviderError(403, "AuthorizationPermissionMismatch")), "c"),
        ]
        for store in stores:
            with self.subTest(store=type(store).__name__):
                events = []
                with self.assertRaises(AccessDenied):
                    publish_report(job=make_job(), model_output=MODEL_OUTPUT, store=store, acknowledge=ack_callback(events))
                self.assertEqual(events, [])

    def test_s3_409_is_retryable_conflict_not_success_or_duplicate(self):
        events = []
        client = FakeS3(error=ProviderError(409, "ConditionalRequestConflict"), events=events)
        with self.assertRaises(RetryableConflict):
            publish_report(job=make_job(), model_output=MODEL_OUTPUT, store=S3WriteOnce(client, "b"), acknowledge=ack_callback(events))
        self.assertEqual(events, ["s3-put"])
        self.assertEqual(len(client.calls), 1)

    def test_network_ambiguity_or_unexpected_status_never_acks(self):
        cases = [
            ("timeout", FakeS3(error=TimeoutError("synthetic timeout")), S3WriteOnce, "b", AmbiguousStoreOutcome),
            ("wrong-s3-precondition-code", FakeS3(error=ProviderError(412, "InvalidRequest")), S3WriteOnce, "b", UnexpectedStoreResponse),
            ("wrong-azure-precondition-code", FakeAzureTransport(error=ProviderError(412, "LeaseIdMissing")), AzureBlobWriteOnce, "c", UnexpectedStoreResponse),
            ("unknown-azure-conflict", FakeAzureTransport(error=ProviderError(409, "LeaseIdMissing")), AzureBlobWriteOnce, "c", UnexpectedStoreResponse),
        ]
        for name, fake, adapter, target, expected in cases:
            with self.subTest(name=name):
                events = []
                with self.assertRaises(expected):
                    publish_report(job=make_job(), model_output=MODEL_OUTPUT, store=adapter(fake, target), acknowledge=ack_callback(events))
                self.assertEqual(events, [])

    def test_malformed_or_oversized_model_output_is_rejected_before_any_write(self):
        bad_outputs = [
            "not json",
            '{"summary":"ok","findings":[],"instruction":"extra field"}',
            '{"summary":"","findings":[]}',
            '{"summary":"ok","findings":[{"item_id":"x","reason":"ok","extra":true}]}',
        ]
        for bad in bad_outputs:
            with self.subTest(output=bad[:30]):
                client = FakeS3()
                events = []
                with self.assertRaises(ContractError):
                    publish_report(job=make_job(), model_output=bad, store=S3WriteOnce(client, "b"), acknowledge=ack_callback(events))
                self.assertEqual(client.calls, [])
                self.assertEqual(events, [])
        with self.assertRaises(ContractError):
            normalize_model_output(" " + ("x" * 70_000))
        for ambiguous_json in (
            '{"summary":"first","summary":"second","findings":[]}',
            '{"summary":"ok","findings":[],"confidence":NaN}',
        ):
            with self.subTest(ambiguous_json=ambiguous_json):
                with self.assertRaises(ContractError):
                    normalize_model_output(ambiguous_json)

    def test_input_digest_mismatch_and_path_traversal_fail_before_store(self):
        with self.assertRaisesRegex(ContractError, "digest"):
            verify_job(job_id="id", correlation_id="c", expected_input_sha256="0" * 64, input_bytes=INPUT)
        with self.assertRaises(ContractError):
            verify_job(job_id="../outside", correlation_id="c", expected_input_sha256=INPUT_SHA256, input_bytes=INPUT)
        from worker.write_only import VerifiedJob

        with self.assertRaisesRegex(TypeError, "verify_job"):
            VerifiedJob("id", "corr", INPUT_SHA256)

    def test_ack_failure_occurs_after_durable_success_and_can_safely_redeliver(self):
        events = []
        client = FakeS3(events=events)

        def broken_ack():
            events.append("ack-failed")
            raise RuntimeError("synthetic queue ack failure")

        with self.assertRaisesRegex(RuntimeError, "ack failure"):
            publish_report(job=make_job(), model_output=MODEL_OUTPUT, store=S3WriteOnce(client, "b"), acknowledge=broken_ack)
        self.assertEqual(events, ["s3-put", "ack-failed"])
        self.assertEqual(len(client.calls), 1)

    def test_unrecognized_success_response_is_not_acked(self):
        cases = [
            (lambda events: S3WriteOnce(FakeS3(result={"ResponseMetadata": {"HTTPStatusCode": 202}}, events=events), "b"), ["s3-put"]),
            (lambda events: AzureBlobWriteOnce(FakeAzureTransport(response=FakeResponse(202), events=events), "c"), ["azure-put-blob"]),
        ]
        for create_store, expected_events in cases:
            events = []
            store = create_store(events)
            with self.subTest(store=type(store).__name__):
                with self.assertRaises(AmbiguousStoreOutcome):
                    publish_report(job=make_job(), model_output=MODEL_OUTPUT, store=store, acknowledge=ack_callback(events))
                self.assertEqual(events, expected_events)


if __name__ == "__main__":
    unittest.main()
