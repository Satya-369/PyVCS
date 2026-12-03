import pytest
from pyvcs.repository import Repository
from pyvcs.errors import PyVCSError
from pyvcs.diff import diff_lines

def test_commit_status_log(tmp_path):
    repo = Repository.init(tmp_path)
    (tmp_path / "hello.txt").write_text("hello\n")
    repo.add(["hello.txt"])
    oid = repo.commit("first", author="tester")
    assert repo.head() == oid
    assert repo.log()[0]["message"] == "first"
    assert repo.status()["staged"] == []

def test_branch_checkout(tmp_path):
    repo = Repository.init(tmp_path)
    (tmp_path / "a.txt").write_text("one")
    repo.add(["a.txt"]); repo.commit("one")
    repo.branch("feature")
    (tmp_path / "a.txt").write_text("two")
    repo.add(["a.txt"]); repo.commit("two")
    repo.checkout("feature")
    assert (tmp_path / "a.txt").read_text() == "one"

def test_diff():
    result = diff_lines("a\nb", "a\nc")
    assert "- b" in result and "+ c" in result

def test_fsck(tmp_path):
    repo = Repository.init(tmp_path)
    (tmp_path / "a").write_text("x")
    repo.add(["a"]); repo.commit("x")
    assert repo.fsck()["ok"]

def test_reject_empty_commit(tmp_path):
    repo = Repository.init(tmp_path)
    with pytest.raises(PyVCSError):
        repo.commit("empty")
