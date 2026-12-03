class PyVCSError(Exception):
    """Base exception for expected PyVCS errors."""

class RepositoryNotFound(PyVCSError):
    pass

class ObjectCorrupt(PyVCSError):
    pass

class MergeConflict(PyVCSError):
    pass
