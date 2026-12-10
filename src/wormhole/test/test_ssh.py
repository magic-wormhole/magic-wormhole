import io
import os

from unittest import mock

from twisted.internet import defer

from ..cli import cmd_ssh
import pytest

OTHERS = ["config", "config~", "known_hosts", "known_hosts~"]


def test_find_one():
    files = OTHERS + ["id_rsa.pub", "id_rsa"]
    pubkey_data = "ssh-rsa AAAAkeystuff email@host\n"
    pubkey_file = io.StringIO(pubkey_data)
    with mock.patch("wormhole.cli.cmd_ssh.exists", return_value=True):
        with mock.patch("os.listdir", return_value=files) as ld:
            with mock.patch(
                    "wormhole.cli.cmd_ssh.open", return_value=pubkey_file):
                res = cmd_ssh.find_public_key()
    assert ld.mock_calls == \
                     [mock.call(os.path.expanduser("~/.ssh/"))]
    assert len(res) == 3, res
    kind, keyid, pubkey = res
    assert kind == "ssh-rsa"
    assert keyid == "email@host"
    assert pubkey == pubkey_data

def test_find_none():
    files = OTHERS  # no pubkey
    with mock.patch("wormhole.cli.cmd_ssh.exists", return_value=True):
        with mock.patch("os.listdir", return_value=files):
            with pytest.raises(cmd_ssh.PubkeyError) as f:
                cmd_ssh.find_public_key()
    dot_ssh = os.path.expanduser("~/.ssh/")
    assert str(f.value) == f"No public keys in '{dot_ssh}'"

def test_bad_hint():
    with mock.patch("wormhole.cli.cmd_ssh.exists", return_value=False):
        with pytest.raises(cmd_ssh.PubkeyError) as f:
            cmd_ssh.find_public_key(hint="bogus/path")
    assert str(f.value) == "Can't find 'bogus/path'"

def test_find_multiple():
    files = OTHERS + ["id_rsa.pub", "id_rsa", "id_dsa.pub", "id_dsa"]
    pubkey_data = "ssh-rsa AAAAkeystuff email@host\n"
    pubkey_file = io.StringIO(pubkey_data)
    with mock.patch("wormhole.cli.cmd_ssh.exists", return_value=True):
        with mock.patch("os.listdir", return_value=files):
            responses = iter(["frog", "NaN", "-1", "0"])
            with mock.patch(
                    "click.prompt", side_effect=lambda p: next(responses)):
                with mock.patch(
                        "wormhole.cli.cmd_ssh.open",
                        return_value=pubkey_file):
                    res = cmd_ssh.find_public_key()
    assert len(res) == 3, res
    kind, keyid, pubkey = res
    assert kind == "ssh-rsa"
    assert keyid == "email@host"
    assert pubkey == pubkey_data

def test_comment_with_spaces():
    files = OTHERS + ["id_ed25519.pub", "id_ed25519"]
    pubkey_data = "ssh-ed25519 AAAAkeystuff comment with spaces"
    pubkey_file = io.StringIO(pubkey_data)

    with mock.patch("wormhole.cli.cmd_ssh.exists", return_value=True):
        with mock.patch("os.listdir", return_value=files) as ld:
            with mock.patch(
                    "wormhole.cli.cmd_ssh.open", return_value=pubkey_file):
                res = cmd_ssh.find_public_key()
    assert ld.mock_calls == \
                     [mock.call(os.path.expanduser("~/.ssh/"))]
    assert len(res) == 3, res
    kind, keyid, pubkey = res
    assert kind == "ssh-ed25519"
    assert keyid == "comment with spaces"
    assert pubkey == pubkey_data


def _invite_cfg(ssh_user=None):
    return mock.Mock(
        ssh_user=ssh_user,
        appid=None,
        relay_url="ws://localhost:4000/v1",
        code_length=2,
        tor=False,
        launch_tor=False,
        tor_control_port=None,
    )


def _fake_home(tmp_path):
    def expanduser(path):
        assert path.startswith("~/")
        return os.path.join(str(tmp_path), path[2:])
    return mock.patch("wormhole.cli.cmd_ssh.expanduser", expanduser)


def test_invite_creates_missing_ssh_dir(tmp_path, capsys):
    # "wormhole ssh invite" says it will create ~/.ssh/authorized_keys
    # when ~/.ssh/ does not exist yet, so it must not bail out early
    pubkey = "ssh-ed25519 AAAAkeystuff email@host"
    with _fake_home(tmp_path):
        with mock.patch("wormhole.cli.cmd_ssh.xfer_util.receive",
                        return_value=defer.succeed(pubkey)) as receive:
            d = cmd_ssh.invite(_invite_cfg())
    results = []
    d.addBoth(results.append)
    assert results == [None]
    assert len(receive.mock_calls) == 1

    ssh_dir = tmp_path / ".ssh"
    assert ssh_dir.is_dir()
    if os.name == "posix":
        assert ssh_dir.stat().st_mode & 0o777 == 0o700
    auth_keys = ssh_dir / "authorized_keys"
    assert auth_keys.read_text() == pubkey + "\n"
    out = capsys.readouterr().out
    assert "Can't read" not in out
    assert "Appended key type='ssh-ed25519'" in out


def test_invite_unreadable_ssh_dir(tmp_path, capsys):
    (tmp_path / ".ssh").mkdir()
    with _fake_home(tmp_path):
        with mock.patch("wormhole.cli.cmd_ssh.os.listdir",
                        side_effect=PermissionError("denied")):
            with mock.patch("wormhole.cli.cmd_ssh.xfer_util.receive") as rx:
                d = cmd_ssh.invite(_invite_cfg())
    results = []
    d.addBoth(results.append)
    assert results == [None]
    assert rx.mock_calls == []
    assert "Can't read" in capsys.readouterr().out


def test_invite_ssh_dir_cannot_be_created(tmp_path, monkeypatch, capsys):
    # an unknown --user leaves "~nosuchuser/.ssh/" unexpanded; we should
    # stop before allocating a code rather than fail after the key arrives
    monkeypatch.chdir(tmp_path)
    with mock.patch("wormhole.cli.cmd_ssh.xfer_util.receive") as rx:
        d = cmd_ssh.invite(_invite_cfg(ssh_user="nosuchuser-wormhole-test"))
    results = []
    d.addBoth(results.append)
    assert results == [None]
    assert rx.mock_calls == []
    assert "Can't create" in capsys.readouterr().out
