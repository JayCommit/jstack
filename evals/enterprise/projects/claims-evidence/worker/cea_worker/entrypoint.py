from __future__ import annotations

import os

from .adapters import AzureBlobStore, AzureQueueMonitor, AzureQueuePort
from .diagnostic import DiagnosticConfig, emit_diagnostic_result, inspect_dns, openai_host
from .model import AzureOpenAIModel
from .monitor import run_monitor
from .pending import AzurePendingTracker
from .worker import Worker


# The queue receipt and application own replay. SDK retries on a timed-out
# Send Message can add another poison record before the app sees the failure.
_STORAGE_OPTIONS = {
    "retry_total": 0,
    "retry_connect": 0,
    "retry_read": 0,
    "retry_status": 0,
    "retry_to_secondary": False,
    "connection_timeout": 5,
    "read_timeout": 25,
}


def _required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise RuntimeError(f"missing_configuration_{name.lower()}")
    return value


def _credential(client_id: str):
    from azure.identity import ManagedIdentityCredential
    return ManagedIdentityCredential(client_id=client_id)


def _queue_client(account_url: str, queue_name: str, credential):
    from azure.storage.queue import QueueClient
    return QueueClient(account_url=account_url, queue_name=queue_name, credential=credential, **_STORAGE_OPTIONS)


def _blob_client(endpoint: str, credential):
    from azure.storage.blob import BlobServiceClient
    return BlobServiceClient(account_url=endpoint, credential=credential, **_STORAGE_OPTIONS)


def _model(endpoint: str, deployment: str, credential) -> AzureOpenAIModel:
    from azure.identity import get_bearer_token_provider
    from openai import AzureOpenAI
    token_provider = get_bearer_token_provider(credential, "https://cognitiveservices.azure.com/.default")
    client = AzureOpenAI(
        azure_endpoint=endpoint,
        azure_ad_token_provider=token_provider,
        api_version="2024-10-21",
        max_retries=0,
    )
    return AzureOpenAIModel(client, deployment)


def build_worker() -> Worker:
    credential = _credential(_required("WORKER_IDENTITY_CLIENT_ID"))
    blob_endpoint = _required("BLOB_ENDPOINT")
    queue_endpoint = _required("QUEUE_ENDPOINT")
    work = _queue_client(queue_endpoint, _required("WORK_QUEUE_NAME"), credential)
    poison = _queue_client(queue_endpoint, _required("POISON_QUEUE_NAME"), credential)
    blob_service = _blob_client(blob_endpoint, credential)
    blobs = AzureBlobStore(blob_service,
                           _required("INPUT_CONTAINER"), _required("OUTPUT_CONTAINER"))
    model = _model(_required("AZURE_OPENAI_ENDPOINT"), _required("AZURE_OPENAI_DEPLOYMENT"), credential)
    pending = AzurePendingTracker(blob_service.get_container_client(_required("PENDING_CONTAINER")))
    return Worker(blobs=blobs, queue=AzureQueuePort(work, poison), model=model, pending_tracker=pending)


def _run_worker() -> str:
    return build_worker().run_once()


def _run_diagnostic() -> None:
    credential = _credential(_required("DIAGNOSTIC_IDENTITY_CLIENT_ID"))
    config = DiagnosticConfig(
        blob_host=_required("BLOB_HOST"),
        queue_host=_required("QUEUE_HOST"),
        acr_host=_required("ACR_LOGIN_SERVER"),
        openai_host=openai_host(_required("AZURE_OPENAI_ENDPOINT")),
        private_endpoint_cidr=_required("PRIVATE_ENDPOINT_SUBNET_CIDR"),
        telemetry_hosts=tuple(x.strip() for x in _required("TELEMETRY_HOSTS").split(",") if x.strip()),
    )
    checks = inspect_dns(config)
    # The synthetic probe sends no claims/evidence. It verifies token acquisition and
    # the selected UK deployment's private endpoint without storing source or response.
    try:
        credential.get_token("https://cognitiveservices.azure.com/.default")
    except Exception:
        raise RuntimeError("entra_token_failed") from None
    model = _model(_required("AZURE_OPENAI_ENDPOINT"), _required("AZURE_OPENAI_DEPLOYMENT"), credential)
    try:
        # Direct, static health probe; no case identifiers or evidence are included.
        completion = model.client.chat.completions.create(
            model=model.deployment,
            messages=[{"role": "user", "content": "Reply with exactly OK."}],
            temperature=0,
            max_tokens=2,
            timeout=60,
        )
        ok = completion.choices[0].message.content.strip() == "OK"
    except Exception:
        raise RuntimeError("synthetic_inference_failed") from None
    emit_diagnostic_result(checks, token_ok=True, inference_ok=ok)
    if not ok:
        raise RuntimeError("synthetic_inference_failed")


def _run_monitor() -> None:
    credential = _credential(_required("QUEUE_MONITOR_IDENTITY_CLIENT_ID"))
    queue = _queue_client(_required("QUEUE_ENDPOINT"), _required("WORK_QUEUE_NAME"), credential)
    pending = AzurePendingTracker(_blob_client(_required("BLOB_ENDPOINT"), credential).get_container_client(_required("PENDING_CONTAINER")))
    run_monitor(AzureQueueMonitor(queue), pending)


def main() -> int:
    mode = os.environ.get("RUN_MODE", "worker")
    try:
        if mode == "worker":
            _run_worker()
        elif mode == "diagnostic":
            _run_diagnostic()
        elif mode == "monitor":
            _run_monitor()
        else:
            raise RuntimeError("unsupported_run_mode")
    except Exception as exc:
        # Do not log SDK exception strings: they may contain request payloads/tokens.
        print('{"event":"worker_failure","code":"' + type(exc).__name__ + '"}', flush=True)
        # ACA job retries are disabled; queue visibility/redelivery controls work retry.
        # Diagnostic and monitor failures must surface as nonzero for operator/alerting.
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
