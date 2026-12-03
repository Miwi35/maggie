"""Errors of the work domain; the HTTP layer translates them into status codes."""


class WorkError(Exception):
    pass


class WorkNotFound(WorkError):
    def __init__(self, message: str = "Work not found"):
        super().__init__(message)


class WorkFinished(WorkError):
    def __init__(self, message: str = "Work is already finished"):
        super().__init__(message)
