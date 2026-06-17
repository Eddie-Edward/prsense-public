"""Tests for the unified diff parser."""

from __future__ import annotations

from app.services.review.diff_parser import parse_diff

MULTI_FILE_DIFF = """diff --git a/src/calc.py b/src/calc.py
index 111..222 100644
--- a/src/calc.py
+++ b/src/calc.py
@@ -1,4 +1,5 @@
 def add(a, b):
-    return a + b
+    total = a + b
+    return total

 def sub(a, b):
diff --git a/src/new_module.py b/src/new_module.py
new file mode 100644
index 0000000..333
--- /dev/null
+++ b/src/new_module.py
@@ -0,0 +1,2 @@
+def hello():
+    return "hi"
"""


def test_parses_multiple_files():
    diff = parse_diff(MULTI_FILE_DIFF)
    assert len(diff.files) == 2
    paths = {f.path for f in diff.files}
    assert paths == {"src/calc.py", "src/new_module.py"}


def test_change_types():
    diff = parse_diff(MULTI_FILE_DIFF)
    by_path = {f.path: f for f in diff.files}
    assert by_path["src/calc.py"].change_type == "modified"
    assert by_path["src/new_module.py"].change_type == "added"


def test_additions_and_deletions_counted():
    diff = parse_diff(MULTI_FILE_DIFF)
    calc = next(f for f in diff.files if f.path == "src/calc.py")
    assert calc.additions == 2
    assert calc.deletions == 1


def test_line_numbers_are_tracked():
    diff = parse_diff(MULTI_FILE_DIFF)
    calc = next(f for f in diff.files if f.path == "src/calc.py")
    hunk = calc.hunks[0]
    # First line is context "def add(a, b):" at old/new line 1.
    first = hunk.lines[0]
    assert first.type == "context"
    assert first.old_lineno == 1
    assert first.new_lineno == 1

    removed = hunk.removed_lines[0]
    assert removed.content.strip() == "return a + b"
    assert removed.old_lineno == 2
    assert removed.new_lineno is None

    added = hunk.added_lines
    assert [a.new_lineno for a in added] == [2, 3]
    assert all(a.old_lineno is None for a in added)


def test_language_detection():
    diff = parse_diff(MULTI_FILE_DIFF)
    assert all(f.language == "python" for f in diff.files)


def test_deleted_file():
    deleted = """diff --git a/old.py b/old.py
deleted file mode 100644
index 123..0000000
--- a/old.py
+++ /dev/null
@@ -1,2 +0,0 @@
-print("gone")
-x = 1
"""
    diff = parse_diff(deleted)
    assert len(diff.files) == 1
    f = diff.files[0]
    assert f.change_type == "deleted"
    assert f.deletions == 2
    assert f.additions == 0


def test_renamed_file():
    renamed = """diff --git a/old_name.py b/new_name.py
similarity index 95%
rename from old_name.py
rename to new_name.py
index 111..222 100644
--- a/old_name.py
+++ b/new_name.py
@@ -1,1 +1,1 @@
-x = 1
+x = 2
"""
    diff = parse_diff(renamed)
    f = diff.files[0]
    assert f.change_type == "renamed"
    assert f.path == "new_name.py"
    assert f.old_path == "old_name.py"


def test_binary_file():
    binary = """diff --git a/logo.png b/logo.png
new file mode 100644
index 0000000..abc
Binary files /dev/null and b/logo.png differ
"""
    diff = parse_diff(binary)
    assert diff.files[0].is_binary is True


def test_headerless_diff():
    headerless = """--- a/foo.txt
+++ b/foo.txt
@@ -1,2 +1,2 @@
 keep
-old
+new
"""
    diff = parse_diff(headerless)
    assert len(diff.files) == 1
    assert diff.files[0].path == "foo.txt"
    assert diff.files[0].additions == 1
    assert diff.files[0].deletions == 1


def test_multiple_hunks():
    multi_hunk = """--- a/m.py
+++ b/m.py
@@ -1,2 +1,3 @@
 a = 1
+b = 2
 c = 3
@@ -10,2 +11,3 @@
 d = 4
+e = 5
 f = 6
"""
    diff = parse_diff(multi_hunk)
    f = diff.files[0]
    assert len(f.hunks) == 2
    assert f.hunks[0].new_start == 1
    assert f.hunks[1].new_start == 11


def test_no_newline_marker_is_ignored():
    diff_text = """--- a/n.py
+++ b/n.py
@@ -1 +1 @@
-old
\\ No newline at end of file
+new
\\ No newline at end of file
"""
    diff = parse_diff(diff_text)
    f = diff.files[0]
    assert f.additions == 1
    assert f.deletions == 1


def test_empty_input():
    assert parse_diff("").is_empty
    assert parse_diff("not a diff at all").is_empty


