"""Public distribution: the private GPU and service integration is not included."""
from contextlib import contextmanager

class Busy(RuntimeError):
    pass

@contextmanager
def permit(queue_timeout=None):
    raise Busy("llm_disabled_in_public_build")
    yield  # Context-manager protocol; unreachable.
