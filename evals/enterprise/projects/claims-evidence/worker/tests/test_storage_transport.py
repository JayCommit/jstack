"""Pinned SDK transport probe. CI runs this in the built image without networking."""
from __future__ import annotations

import base64
import os
import unittest
from unittest.mock import patch

from cea_worker import entrypoint

try:
    from azure.core.credentials import AzureNamedKeyCredential
    from azure.core.exceptions import ServiceResponseError
    from azure.core.pipeline.transport import HttpTransport
    from azure.storage.queue import QueueClient
except ModuleNotFoundError as exc:
    if os.environ.get("JSTACK_REQUIRE_STORAGE_SDK") == "1" or not exc.name or not exc.name.startswith("azure"):
        raise
    QueueClient = None
    HttpTransport = object


class FailAfterSend(HttpTransport):
    """Model a lost response after storage may have accepted a write."""

    def __init__(self):
        self.methods = []
        self.sleeps = []

    def open(self):
        pass

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def sleep(self, duration):
        self.sleeps.append(duration)

    def send(self, request, **_):
        self.methods.append(request.method)
        raise ServiceResponseError("synthetic response lost after send")


@unittest.skipIf(QueueClient is None, "pinned Azure Queue SDK not installed; run in the worker image")
class StorageRetryTransportTests(unittest.TestCase):
    def test_ambiguous_poison_send_is_not_retried_inside_sdk(self):
        transport = FailAfterSend()
        credential = AzureNamedKeyCredential("offline", base64.b64encode(bytes(32)).decode())

        def factory(**settings):
            return QueueClient(transport=transport, **settings)

        # Exercise the production constructor and real SDK retry pipeline. The
        # key is synthetic, reserved fake URL cannot be contacted, and the
        # injected transport makes no network call at all.
        with patch("azure.storage.queue.QueueClient", side_effect=factory):
            with entrypoint._queue_client("https://offline.invalid", "poison", credential) as queue:
                with self.assertRaises(ServiceResponseError):
                    queue.send_message("synthetic metadata")
        self.assertEqual(transport.methods, ["POST"])
        self.assertEqual(transport.sleeps, [])
