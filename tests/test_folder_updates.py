import sqlite3

import pytest

from befave.ingester import run_ingest

URL = "https://example.com/b"


def write_folder_export(path, folder):
    link = f'<DT><A HREF="{URL}">b</A>'
    body = f"<DT><H3>{folder}</H3>\n<DL><p>\n{link}\n</DL><p>" if folder else link
    path.write_text("<!DOCTYPE NETSCAPE-Bookmark-file-1>\n<DL><p>\n" + body + "\n</DL><p>\n")


@pytest.fixture
def db(tmp_path):
    return str(tmp_path / "f.db")


@pytest.fixture
def ingest(tmp_path, db):
    def run(profile, folder, **kwargs):
        path = tmp_path / f"{profile}.html"
        write_folder_export(path, folder)
        assert run_ingest([str(path)], db, profile, **kwargs) == 0

    return run


@pytest.fixture
def stored_folder(db):
    def read():
        conn = sqlite3.connect(db)
        try:
            return conn.execute("SELECT folder FROM bookmarks").fetchone()[0]
        finally:
            conn.close()

    return read


@pytest.mark.parametrize(
    "kwargs, expected",
    [
        ({}, "C"),
        ({"folders": True}, "C"),
        ({"folders": True, "assume_yes": True}, "D"),
        ({"folders": True, "decide_folders": lambda changes: []}, "C"),
        (
            {
                "folders": True,
                "decide_folders": lambda changes: [c["url_norm"] for c in changes],
            },
            "D",
        ),
    ],
    ids=["flag-off", "no-terminal", "yes", "declined", "accepted"],
)
def test_folder_change_is_offered_only_with_flag(ingest, stored_folder, kwargs, expected):
    ingest("a", "C")
    ingest("a", "D", **kwargs)
    assert stored_folder() == expected


def test_changes_describe_old_and_new_folder(ingest):
    ingest("a", "C")
    seen = []
    ingest("a", "D", folders=True, decide_folders=lambda c: seen.extend(c) or [])
    assert [(c["url"], c["old_folder"], c["new_folder"]) for c in seen] == [(URL, "C", "D")]


def test_first_ingest_has_nothing_to_compare(ingest):
    seen = []
    ingest("a", "C", folders=True, decide_folders=lambda c: seen.extend(c) or [])
    assert seen == []


def test_unchanged_folder_is_not_offered(ingest):
    ingest("a", "C")
    seen = []
    ingest("a", "C", folders=True, decide_folders=lambda c: seen.extend(c) or [])
    assert seen == []


def test_declined_move_is_not_asked_again(ingest):
    ingest("a", "C")
    ingest("a", "D", folders=True, decide_folders=lambda c: [])
    seen = []
    ingest("a", "D", folders=True, decide_folders=lambda c: seen.extend(c) or [])
    assert seen == []


def test_other_profiles_folder_is_not_a_change(ingest):
    ingest("a", "C")
    ingest("b", "D")
    seen = []
    ingest("b", "D", folders=True, decide_folders=lambda c: seen.extend(c) or [])
    assert seen == []


def test_change_left_alone_is_offered_again_later(ingest, stored_folder):
    ingest("a", "C")
    ingest("a", "D", folders=True)
    assert stored_folder() == "C"
    ingest("a", "D", folders=True, assume_yes=True)
    assert stored_folder() == "D"
