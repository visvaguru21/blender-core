"""Launcher prerequisites and startup failure handling."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts import launch


def test_exited_server_never_opens_unrelated_service(monkeypatch):
    urlopen = Mock()
    monkeypatch.setattr(launch.urllib.request, 'urlopen', urlopen)
    with pytest.raises(RuntimeError, match='stopped during startup'):
        launch.wait_until_ready(SimpleNamespace(poll=lambda: 1), 'http://127.0.0.1:8080', 'test')
    urlopen.assert_not_called()


def test_missing_environment_does_not_execute_python(tmp_path, monkeypatch):
    run = Mock()
    monkeypatch.setattr(launch.subprocess, 'run', run)
    assert 'not been created' in launch.dependency_problem(tmp_path / 'missing', tmp_path)
    run.assert_not_called()


def test_check_only_does_not_build_install_or_launch(tmp_path, monkeypatch):
    (tmp_path / 'frontend/node_modules/vite').mkdir(parents=True)
    monkeypatch.setattr(launch, 'ROOT', tmp_path)
    monkeypatch.setattr(launch.shutil, 'which', lambda name: '/bin/' + name)
    monkeypatch.setattr(launch.subprocess, 'check_output', lambda *args, **kwargs: 'v22.0.0')
    monkeypatch.setattr(launch, 'dependency_problem', lambda *args: None)
    run, popen = Mock(), Mock()
    monkeypatch.setattr(launch.subprocess, 'run', run)
    monkeypatch.setattr(launch.subprocess, 'Popen', popen)
    assert launch.main(['--check']) == 0
    run.assert_not_called()
    popen.assert_not_called()


def test_missing_node_has_actionable_message(monkeypatch, capsys):
    monkeypatch.setattr(launch.shutil, 'which', lambda name: None)
    with pytest.raises(SystemExit):
        launch.main(['--check'])
    assert 'Install Node.js with npm' in capsys.readouterr().err
