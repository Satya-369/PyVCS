"""Small reference helpers."""
from .repository import Repository

def current_branch(path="."):
    return Repository(path).current_branch()
