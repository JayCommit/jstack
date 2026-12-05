"""Independent fake-clock watchdog probes: queue visibility is not proof of age."""
import contextlib
import io
import json
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

from cea_worker import entrypoint
from cea_worker.pending import AzurePendingTracker, PendingEvidenceUnknown
from cea_worker.monitor import run_monitor
from cea_worker.submitter import prepare_submission

NOW = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)
REQ = "b9124c7e-51d2-4c1d-91a2-dfa993b12c11"


class PendingTests(unittest.TestCase):
    def observe(self, age, depth=1):
        item = SimpleNamespace(metadata={"accepted_at": (NOW - timedelta(seconds=age)).isoformat()})
        container = Mock()
        container.list_blobs.return_value = [item]
        queue = Mock()
        queue.depth.return_value = depth  # No visible messages, even when a worker is stuck.
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = run_monitor(queue, AzurePendingTracker(container), NOW)
        container.list_blobs.assert_called_once_with(name_starts_with="pending/", include=["metadata"])
        return result, output.getvalue()

    def test_actual_monitor_entrypoint_wires_private_blob_pending_container(self):
        import os
        from unittest.mock import patch
        container = Mock()
        container.list_blobs.return_value = [SimpleNamespace(metadata={"accepted_at": (NOW - timedelta(seconds=301)).isoformat()})]
        blob_service = Mock()
        blob_service.get_container_client.return_value = container
        queue = Mock()
        queue.get_queue_properties.return_value = SimpleNamespace(approximate_message_count=1)
        queue.peek_messages.side_effect = AssertionError("monitor must not peek messages")
        env = {"RUN_MODE": "monitor", "QUEUE_MONITOR_IDENTITY_CLIENT_ID": "offline-id", "QUEUE_ENDPOINT": "https://queue.invalid/", "WORK_QUEUE_NAME": "work", "BLOB_ENDPOINT": "https://blob.invalid/", "PENDING_CONTAINER": "pending"}
        output = io.StringIO()
        with patch.dict(os.environ, env, clear=True), patch("cea_worker.monitor.datetime") as clock, patch.object(entrypoint, "_credential", return_value=object()), patch.object(entrypoint, "_queue_client", return_value=queue), patch.object(entrypoint, "_blob_client", return_value=blob_service), contextlib.redirect_stdout(output):
            clock.now.return_value = NOW
            self.assertEqual(entrypoint.main(), 0)
        queue.peek_messages.assert_not_called()
        blob_service.get_container_client.assert_called_once_with("pending")
        self.assertIn("message_age_over_300", output.getvalue())

    def test_invisible_stalled_message_ages_and_alerts(self):
        result, output = self.observe(301)
        self.assertEqual(result, (1, 301))
        self.assertIn('"event":"message_age_over_300"', output)

    def test_fresh_inflight_work_is_not_age_breach(self):
        _, output = self.observe(60)
        self.assertNotIn('message_age_over_300', output)

    def test_empty_queue_and_no_markers_is_healthy(self):
        queue, pending = Mock(), Mock()
        queue.depth.return_value = 0
        pending.observe.return_value = (0, None)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(run_monitor(queue, pending, NOW), (0, None))

    def test_nonempty_queue_without_markers_fails_closed(self):
        queue, pending = Mock(), Mock()
        queue.depth.return_value = 1
        pending.observe.return_value = (0, None)
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(RuntimeError):
            run_monitor(queue, pending, NOW)
        self.assertIn('pending_evidence_unknown', output.getvalue())

    def test_unknown_marker_age_and_scan_limit_are_not_success(self):
        for items in ([SimpleNamespace(metadata={})], [SimpleNamespace(metadata={"accepted_at": NOW.isoformat()})] * 5001):
            with self.subTest(size=len(items)):
                container = Mock()
                container.list_blobs.return_value = iter(items)
                with self.assertRaises(PendingEvidenceUnknown):
                    AzurePendingTracker(container).observe(NOW)

    def test_enumeration_error_is_visible_and_logs_no_sdk_text(self):
        queue, pending = Mock(), Mock()
        queue.depth.return_value = 0
        pending.observe.side_effect = RuntimeError("sensitive_sdk_body")
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(RuntimeError):
            run_monitor(queue, pending, NOW)
        self.assertIn('pending_evidence_unknown', output.getvalue())
        self.assertNotIn('sensitive_sdk_body', output.getvalue())

    def test_ambiguous_enqueue_keeps_marker_and_never_reports_acceptance(self):
        order = []
        writer = Mock()
        writer.create_input_if_absent.side_effect = lambda *a: order.append("input")
        pending = Mock()
        pending.begin.side_effect = lambda *a: order.append("pending")
        sender = Mock()
        def send(_):
            order.append("enqueue")
            raise TimeoutError("may have accepted")
        sender.send_work.side_effect = send
        source = json.dumps({"sources": [{"source_id": "s1", "text": "synthetic"}]}).encode()
        with self.assertRaises(TimeoutError):
            prepare_submission(request_id=REQ, correlation_id="c1", payload=source,
                               input_writer=writer, work_sender=sender, pending_tracker=pending, now=NOW)
        self.assertEqual(order, ["input", "pending", "enqueue"])
        pending.complete.assert_not_called()

    def test_begin_is_immutable_create_and_complete_only_deletes_marker(self):
        blob = Mock()
        container = Mock()
        container.get_blob_client.return_value = blob
        tracker = AzurePendingTracker(container)
        tracker.begin(REQ, NOW)
        blob.upload_blob.assert_called_once_with(b"", blob_type="BlockBlob", overwrite=False,
                                                 metadata={"accepted_at": NOW.isoformat()})
        tracker.complete(REQ)
        blob.delete_blob.assert_called_once_with()
        self.assertEqual(container.get_blob_client.call_args.args, ("pending/" + REQ,))


if __name__ == "__main__":
    unittest.main()
