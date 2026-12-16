from unittest.mock import Mock, patch

import pytest

import db_backend


class ConnectionError(Exception):
    pass


@pytest.fixture
def remote_connection():
    first, replacement = Mock(closed=False), Mock(closed=False)
    for raw in (first, replacement):
        raw.info.transaction_status = 0
        raw.cursor.return_value.description = None
    driver = Mock(
        OperationalError=ConnectionError,
        InterfaceError=ConnectionError,
        IntegrityError=ValueError,
    )
    driver.connect.side_effect = [first, replacement]
    with patch.object(db_backend.importlib, "import_module", return_value=driver):
        conn = db_backend.connect("postgresql://test/db")
    return conn, driver, first, replacement


def test_closed_connection_is_replaced_before_new_query(remote_connection):
    conn, driver, first, replacement = remote_connection
    first.closed = True
    conn.execute("SELECT 1")
    assert driver.connect.call_count == 2
    replacement.cursor.return_value.execute.assert_called_once_with("SELECT 1", ())
    replacement.commit.assert_called_once()


def test_interrupted_transaction_is_never_replayed(remote_connection):
    conn, driver, first, replacement = remote_connection

    def disconnect(*args):
        first.closed = True
        raise ConnectionError("connection closed")

    first.cursor.return_value.execute.side_effect = disconnect
    with pytest.raises(db_backend.DatabaseUnavailable):
        with conn:
            conn.execute("UPDATE personaggi SET pe = pe + 1")

    assert driver.connect.call_count == 1
    first.rollback.assert_not_called()
    replacement.cursor.assert_not_called()
    conn.execute("SELECT 1")
    replacement.cursor.return_value.execute.assert_called_once_with("SELECT 1", ())


def test_connection_is_kept_for_all_statements_in_a_transaction(remote_connection):
    conn, driver, first, replacement = remote_connection
    with pytest.raises(db_backend.DatabaseUnavailable):
        with conn:
            conn.execute("SELECT 1")
            first.commit.assert_not_called()
            first.closed = True
            conn.execute("SELECT 2")
    assert driver.connect.call_count == 1
    replacement.cursor.assert_not_called()


def test_failed_commit_is_not_replayed(remote_connection):
    conn, driver, first, replacement = remote_connection

    def disconnect():
        first.closed = True
        raise ConnectionError("connection closed")

    first.commit.side_effect = disconnect
    with pytest.raises(db_backend.DatabaseUnavailable):
        with conn:
            conn.execute("UPDATE personaggi SET pe = pe + 1")
    assert driver.connect.call_count == 1
    replacement.cursor.assert_not_called()
