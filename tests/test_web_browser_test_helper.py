import errno
import signal
from unittest.mock import Mock, patch

import pytest

import web_browser_test_helper as helper


def test_profile_cleanup_retries_directory_not_empty():
    with patch.object(helper.shutil, 'rmtree', side_effect=[
        OSError(errno.ENOTEMPTY, 'directory not empty'), None
    ]) as remove, patch.object(helper.time, 'sleep') as sleep:
        helper._remove_profile('profile')
    assert remove.call_count == 2
    sleep.assert_called_once_with(0.1)


def test_profile_cleanup_does_not_hide_persistent_errors():
    with patch.object(helper.shutil, 'rmtree',
                      side_effect=OSError(errno.ENOTEMPTY, 'directory not empty')):
        with pytest.raises(OSError, match='directory not empty'):
            helper._remove_profile('profile', timeout=0)


def test_profile_cleanup_does_not_retry_unexpected_errors():
    with patch.object(helper.shutil, 'rmtree',
                      side_effect=OSError(errno.EIO, 'I/O error')) as remove:
        with pytest.raises(OSError, match='I/O error'):
            helper._remove_profile('profile')
    remove.assert_called_once_with('profile')


def test_posix_stops_group_even_when_browser_has_exited():
    process = Mock(pid=1234)
    process.poll.return_value = 0
    with patch.object(helper.os, 'name', 'posix'), patch.object(
            helper.signal, 'SIGKILL', getattr(signal, 'SIGKILL', 9), create=True), patch.object(
            helper.os, 'killpg', create=True) as kill_group:
        helper._stop_browser(process)
    assert [call.args for call in kill_group.call_args_list] == [
        (1234, signal.SIGTERM), (1234, getattr(signal, 'SIGKILL', 9))
    ]
    process.wait.assert_called_once_with(timeout=5)


def test_windows_stops_process_tree():
    process = Mock(pid=1234)
    process.poll.return_value = None
    with patch.object(helper.os, 'name', 'nt'), patch.object(
            helper.subprocess, 'run') as run:
        helper._stop_browser(process)
    run.assert_called_once_with(
        ['taskkill', '/PID', '1234', '/T', '/F'],
        capture_output=True, timeout=10, check=False,
    )
    process.wait.assert_called_once_with(timeout=5)
