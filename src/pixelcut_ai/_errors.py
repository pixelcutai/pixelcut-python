from __future__ import annotations


class PixelcutError(Exception):
    """Raised for every failed request. Check ``code`` to handle a specific failure.

    Attributes:
        code: The API's ``error_code``, or one of ``missing_api_key``, ``rate_limited``,
            ``timeout``, ``connection_error``, ``job_failed``, ``unexpected_response``.
        status: HTTP status, when the API responded.
        job_id: Video job ID, when a job had already started. Pass it to ``wait_for_video``
            to pick the job up again.
    """

    def __init__(
        self,
        message: str,
        code: str,
        *,
        status: int | None = None,
        job_id: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status = status
        self.job_id = job_id
