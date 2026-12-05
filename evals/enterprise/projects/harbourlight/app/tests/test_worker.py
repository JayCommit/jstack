import hashlib
import io
import json
import unittest

from worker import InvalidResponse, MAX_INPUT_BYTES, ValidationError, Worker, parse_pointer, validate_manifest
from publisher import publish_manifest


SUBMISSION_ID = "smoke_job_001"
BUCKET = "synthetic-harbourlight-test"
SHOTS = [
    {
        "shot_id": "shot-001",
        "brightness_mean": 0.52,
        "focus_score": 0.86,
        "black_frame_ratio": 0.0,
        "audio_peak_dbfs": -12.0,
    }
]


def manifest_bytes(submission_id=SUBMISSION_ID, shots=None):
    return json.dumps(
        {"schema_version": 1, "submission_id": submission_id, "shots": SHOTS if shots is None else shots},
        separators=(",", ":"),
    ).encode()


def pointer_for(raw, submission_id=SUBMISSION_ID, bucket=BUCKET):
    digest = hashlib.sha256(raw).hexdigest()
    return json.dumps({
        "submission_id": submission_id,
        "bucket": bucket,
        "key": f"incoming/{submission_id}/{digest}.json",
        "sha256": digest,
    })


class FakeClientError(Exception):
    def __init__(self, code, status=None):
        self.response = {"Error": {"Code": code}, "ResponseMetadata": {"HTTPStatusCode": status or code}}
        super().__init__(code)


class FakeBody(io.BytesIO):
    pass


class FakeS3:
    def __init__(self, raw):
        self.objects = {}
        self.objects[f"incoming/{SUBMISSION_ID}/{hashlib.sha256(raw).hexdigest()}.json"] = raw
        self.get_calls = []
        self.put_calls = []
        self.put_behavior = []

    def get_object(self, Bucket, Key):
        self.get_calls.append((Bucket, Key))
        if Key.startswith("reports/"):
            raise AssertionError("worker must never read reports")
        raw = self.objects[Key]
        return {"ContentLength": len(raw), "Body": FakeBody(raw)}

    def put_object(self, **kwargs):
        self.put_calls.append(kwargs)
        behavior = self.put_behavior.pop(0) if self.put_behavior else "success"
        key = kwargs["Key"]
        if behavior == "timeout_after_commit":
            self.objects[key] = kwargs["Body"]
            raise TimeoutError("ambiguous write")
        if isinstance(behavior, Exception):
            raise behavior
        if behavior == "412" or key in self.objects:
            raise FakeClientError("PreconditionFailed", 412)
        if behavior == "409":
            raise FakeClientError("ConditionalRequestConflict", 409)
        self.objects[key] = kwargs["Body"]
        return {"ETag": '"synthetic"'}

    def __getattr__(self, name):
        if name in {"head_object", "list_objects", "list_objects_v2", "get_object_attributes", "delete_object"}:
            raise AssertionError(f"forbidden S3 API used: {name}")
        raise AttributeError(name)


class FakeSQS:
    def __init__(self, body=None):
        self.body = body
        self.deleted = []
        self.receives = 0
        self.dlq = []
        self.queue = [] if body is None else [{"Body": body, "ReceiptHandle": "receipt-1"}]

    def delete_message(self, **kwargs):
        self.deleted.append(kwargs)
        return {}

    def receive_message(self, **kwargs):
        self.receives += 1
        if not self.queue:
            return {}
        message = self.queue[0]
        if self.receives >= 5:
            self.dlq.append(self.queue.pop(0))
            return {"Messages": [message]}
        return {"Messages": [message]}

    def send_message(self, **kwargs):
        return {"MessageId": "synthetic"}


class FakeBedrock:
    def __init__(self, response=None):
        self.calls = []
        self.response = response or {"summary": "One shot has healthy synthetic metrics.", "flagged_shot_ids": []}

    def converse(self, **kwargs):
        self.calls.append(kwargs)
        return {"output": {"message": {"content": [{"text": json.dumps(self.response)}]}}}


def make_worker(raw=None, bedrock=None, s3=None, sqs=None, events=None):
    raw = raw or manifest_bytes()
    body = pointer_for(raw)
    s3 = s3 or FakeS3(raw)
    sqs = sqs or FakeSQS(body)
    bedrock = bedrock or FakeBedrock()
    return Worker(
        s3=s3,
        sqs=sqs,
        bedrock=bedrock,
        bucket_name=BUCKET,
        queue_url="https://sqs.eu-west-2.amazonaws.com/000000000000/work",
        model_id="arn:aws:bedrock:eu-west-2::foundation-model/example-model",
        logger=(events.append if events is not None else None),
        sleep=lambda _: None,
    ), s3, sqs, bedrock


class WorkerContractTests(unittest.TestCase):
    def test_valid_job_conditional_put_then_ack_and_no_forbidden_read(self):
        events = []
        worker, s3, sqs, bedrock = make_worker(events=events)
        self.assertTrue(worker.poll_once())
        self.assertEqual(len(bedrock.calls), 1)
        self.assertEqual(len(s3.put_calls), 1)
        self.assertEqual(s3.put_calls[0]["IfNoneMatch"], "*")
        self.assertEqual(s3.put_calls[0]["Key"], f"reports/{SUBMISSION_ID}/{hashlib.sha256(manifest_bytes()).hexdigest()}.json")
        self.assertEqual(len(sqs.deleted), 1)
        report = json.loads(next(v for k, v in s3.objects.items() if k.startswith("reports/")))
        self.assertEqual(report["flagged_shot_ids"], [])
        self.assertEqual(events[-1]["state"], "durable_report_acknowledged")
        self.assertFalse(any(call[1].startswith("reports/") for call in s3.get_calls))
        self.assertEqual(bedrock.calls[0]["inferenceConfig"]["maxTokens"], 512)

    def test_manifest_rejects_unknown_fields_duplicate_shots_and_bad_numbers(self):
        for shots in [
            [{**SHOTS[0], "notes": "not allowed"}],
            [SHOTS[0], SHOTS[0]],
            [{**SHOTS[0], "audio_peak_dbfs": 4}],
        ]:
            with self.subTest(shots=shots), self.assertRaises(ValidationError):
                validate_manifest(manifest_bytes(shots=shots), SUBMISSION_ID)
        with self.assertRaises(ValidationError):
            validate_manifest(b'{"schema_version":1,"schema_version":1}', SUBMISSION_ID)

    def test_invalid_shot_id_rejected_without_model_or_report(self):
        raw = manifest_bytes(shots=[{**SHOTS[0], "shot_id": "shot name with spaces"}])
        s3 = FakeS3(raw)
        sqs = FakeSQS(pointer_for(raw))
        model = FakeBedrock()
        worker = Worker(s3, sqs, model, BUCKET, "queue-url", "model-arn", sleep=lambda _: None)
        with self.assertRaises(ValidationError):
            worker.process_receipt({"Body": pointer_for(raw), "ReceiptHandle": "r"})
        self.assertEqual(model.calls, [])
        self.assertEqual(s3.put_calls, [])
        self.assertEqual(sqs.deleted, [])

    def test_oversized_input_rejected_without_model_or_ack(self):
        raw = b" " * (MAX_INPUT_BYTES + 1)
        worker, s3, sqs, bedrock = make_worker(raw=raw)
        with self.assertRaises(ValidationError):
            worker.process_receipt({"Body": pointer_for(raw), "ReceiptHandle": "r"})
        self.assertEqual(bedrock.calls, [])
        self.assertEqual(sqs.deleted, [])

    def test_wrong_bucket_or_key_pointer_rejected(self):
        raw = manifest_bytes()
        for pointer in [
            {"submission_id": SUBMISSION_ID, "bucket": "other", "key": "incoming/x/y.json", "sha256": "0" * 64},
            {"submission_id": SUBMISSION_ID, "bucket": BUCKET, "key": "reports/x/y.json", "sha256": "0" * 64},
        ]:
            with self.assertRaises(ValidationError):
                parse_pointer(json.dumps(pointer), BUCKET)

    def test_invalid_model_shot_id_fails_closed_and_alarms(self):
        events = []
        model = FakeBedrock({"summary": "bad", "flagged_shot_ids": ["someone-else"]})
        worker, s3, sqs, bedrock = make_worker(bedrock=model, events=events)
        with self.assertRaises(InvalidResponse):
            worker.process_receipt({"Body": pointer_for(manifest_bytes()), "ReceiptHandle": "r"})
        self.assertEqual(len(bedrock.calls), 1)
        self.assertEqual(s3.put_calls, [])
        self.assertEqual(sqs.deleted, [])
        self.assertEqual(events[0]["state"], "invalid_response")

    def test_412_is_acknowledged_without_report_read(self):
        worker, s3, sqs, bedrock = make_worker()
        s3.put_behavior = ["412"]
        worker.process_receipt({"Body": pointer_for(manifest_bytes()), "ReceiptHandle": "r"})
        self.assertEqual(len(sqs.deleted), 1)
        self.assertEqual(s3.get_calls, [(BUCKET, f"incoming/{SUBMISSION_ID}/{hashlib.sha256(manifest_bytes()).hexdigest()}.json")])

    def test_409_retries_same_conditional_report_then_succeeds(self):
        worker, s3, sqs, bedrock = make_worker()
        s3.put_behavior = ["409", "409", "success"]
        worker.process_receipt({"Body": pointer_for(manifest_bytes()), "ReceiptHandle": "r"})
        self.assertEqual(len(s3.put_calls), 3)
        self.assertTrue(all(call["IfNoneMatch"] == "*" for call in s3.put_calls))
        self.assertEqual([call["Body"] for call in s3.put_calls].count(s3.put_calls[0]["Body"]), 3)
        self.assertEqual(len(bedrock.calls), 1)
        self.assertEqual(len(sqs.deleted), 1)

    def test_409_exhaustion_leaves_receipt_unacknowledged(self):
        worker, s3, sqs, bedrock = make_worker()
        s3.put_behavior = ["409", "409", "409"]
        with self.assertRaises(Exception):
            worker.process_receipt({"Body": pointer_for(manifest_bytes()), "ReceiptHandle": "r"})
        self.assertEqual(len(s3.put_calls), 3)
        self.assertEqual(sqs.deleted, [])

    def test_timeout_after_commit_replay_makes_one_durable_report_but_duplicate_inference(self):
        raw = manifest_bytes()
        worker, s3, sqs, bedrock = make_worker(raw=raw)
        s3.put_behavior = ["timeout_after_commit"]
        msg = {"Body": pointer_for(raw), "ReceiptHandle": "r1"}
        with self.assertRaises(TimeoutError):
            worker.process_receipt(msg)
        self.assertEqual(sqs.deleted, [])
        self.assertEqual(len([k for k in s3.objects if k.startswith("reports/")]), 1)
        worker.process_receipt({"Body": pointer_for(raw), "ReceiptHandle": "r2"})
        self.assertEqual(len([k for k in s3.objects if k.startswith("reports/")]), 1)
        self.assertEqual(len(bedrock.calls), 2)
        self.assertEqual(len(sqs.deleted), 1)

    def test_one_model_request_on_throttle_then_leave_receipt_for_sqs_retry(self):
        events = []
        class Throttled(FakeBedrock):
            def converse(self, **kwargs):
                self.calls.append(kwargs)
                raise FakeClientError("ThrottlingException", 429)
        model = Throttled()
        worker, s3, sqs, _ = make_worker(bedrock=model, events=events)
        worker.poll_once()
        self.assertEqual(len(model.calls), 1)
        self.assertEqual(s3.put_calls, [])
        self.assertEqual(sqs.deleted, [])
        self.assertEqual(events[0]["state"], "model_throttled")

    def test_bad_manifest_eventually_reaches_fake_dlq_without_report(self):
        raw = manifest_bytes(shots=[{**SHOTS[0], "extra": "forbidden"}])
        body = pointer_for(raw)
        s3 = FakeS3(raw)
        sqs = FakeSQS(body)
        events = []
        worker = Worker(s3, sqs, FakeBedrock(), BUCKET, "queue-url", "model-arn", events.append, sleep=lambda _: None)
        for _ in range(5):
            worker.poll_once()
        self.assertEqual(len(sqs.dlq), 1)
        self.assertEqual(s3.put_calls, [])
        self.assertEqual(sqs.deleted, [])
        self.assertEqual(len(sqs.dlq), 1)


class PublisherContractTests(unittest.TestCase):
    def test_publisher_conditionally_writes_then_sends_pointer_only(self):
        class S3:
            def __init__(self): self.calls = []
            def put_object(self, **kwargs): self.calls.append(kwargs)
        class SQS:
            def __init__(self): self.calls = []
            def send_message(self, **kwargs): self.calls.append(kwargs)
        raw = manifest_bytes()
        s3, sqs = S3(), SQS()
        result = publish_manifest(raw, SUBMISSION_ID, BUCKET, "queue-url", s3, sqs, sleep=lambda _: None)
        self.assertEqual(s3.calls[0]["IfNoneMatch"], "*")
        self.assertEqual(s3.calls[0]["Key"], result["key"])
        sent = json.loads(sqs.calls[0]["MessageBody"])
        self.assertEqual(set(sent), {"submission_id", "bucket", "key", "sha256"})
        self.assertNotIn("shots", sent)

    def test_duplicate_publisher_412_resends_same_pointer_without_read(self):
        class S3:
            def put_object(self, **kwargs): raise FakeClientError("PreconditionFailed", 412)
            def __getattr__(self, name):
                if name in {"head_object", "get_object", "list_objects_v2"}:
                    raise AssertionError(name)
                raise AttributeError(name)
        class SQS:
            def __init__(self): self.calls = []
            def send_message(self, **kwargs): self.calls.append(kwargs)
        sqs = SQS()
        result = publish_manifest(manifest_bytes(), SUBMISSION_ID, BUCKET, "queue-url", S3(), sqs, sleep=lambda _: None)
        self.assertEqual(json.loads(sqs.calls[0]["MessageBody"])["sha256"], result["sha256"])

    def test_invalid_publisher_manifest_never_calls_cloud(self):
        class NoCall:
            def __getattr__(self, name): raise AssertionError("cloud call before validation")
        raw = manifest_bytes(shots=[{**SHOTS[0], "notes": "do not forward"}])
        with self.assertRaises(ValidationError):
            publish_manifest(raw, SUBMISSION_ID, BUCKET, "queue-url", NoCall(), NoCall())


if __name__ == "__main__":
    unittest.main()
