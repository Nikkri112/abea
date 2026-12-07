class PipelineError(Exception):
    """Safe, structured error suitable for the CLI stderr contract."""

    def __init__(self, code: str, message: str, document_id: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.document_id = document_id

    def as_dict(self) -> dict:
        error = {"code": self.code, "message": self.message}
        if self.document_id is not None:
            error["document_id"] = self.document_id
        return {"error": error}
