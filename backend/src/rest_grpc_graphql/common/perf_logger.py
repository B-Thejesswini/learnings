"""Shared performance logging helper.

Every protocol (REST, GraphQL, gRPC) reports through this single function so
log lines are directly comparable across the three implementations:

    [REST]    GET /products/get-product/{id} | latency_ms=4.12 | payload_bytes=118 | status=200
    [GRAPHQL] getProduct                      | latency_ms=3.87 | payload_bytes=142 | status=ok
    [GRPC]    GetProduct                      | latency_ms=1.95 | payload_bytes=54  | status=OK

Payload size is measured on the *serialized wire representation* (JSON bytes
for REST/GraphQL, protobuf bytes for gRPC) so the numbers are an
apples-to-apples comparison of what actually went over the network.
"""

import time
from contextlib import contextmanager

from loguru import logger

_LABEL_WIDTH = 9  # len("[GRAPHQL]") for aligned log columns


def log_perf(protocol: str, operation: str, latency_ms: float, payload_bytes: int, status: str) -> None:
    label = f"[{protocol.upper()}]".ljust(_LABEL_WIDTH)
    logger.info(
        f"{label} {operation} | latency_ms={latency_ms:.2f} | "
        f"payload_bytes={payload_bytes} | status={status}"
    )


@contextmanager
def perf_timer():
    """Context manager that yields a dict you can fill in (payload_bytes,
    status) and which auto-computes elapsed latency_ms on exit.

    Usage:
        with perf_timer() as t:
            result = do_work()
            t["payload_bytes"] = len(serialize(result))
            t["status"] = "OK"
        # t["latency_ms"] now populated
    """
    state: dict = {"payload_bytes": 0, "status": "unknown"}
    start = time.perf_counter()
    try:
        yield state
    finally:
        state["latency_ms"] = (time.perf_counter() - start) * 1000
