class AppError(Exception):
    """An expected, user-facing error. `code` is translated by the frontend."""

    def __init__(self, code, status=400, **data):
        super().__init__(code)
        self.code = code
        self.status = status
        self.data = data
