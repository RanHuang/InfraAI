import pytest

from modules.mysql.check_instance import check_listeners, data_state


def test_bootstrap_resume_never_reinitializes_populated_data(tmp_path):
    data, config = tmp_path / "data", tmp_path / "config"
    assert data_state(data, config, "8") == {
        "initialize": True, "bootstrap": True, "managed": False,
    }
    config.mkdir()
    (config / "data-version").write_text("8\n")
    (config / "secrets.env").touch()
    assert data_state(data, config, "8")["initialize"]
    (data / "mysql").mkdir(parents=True)
    assert data_state(data, config, "8") == {
        "initialize": False, "bootstrap": True, "managed": True,
    }
    (config / "initialized").write_text("8\n")
    assert not data_state(data, config, "8")["bootstrap"]
    with pytest.raises(SystemExit, match="unsupported_mysql_data_version"):
        data_state(data, config, "9")
    (config / "secrets.env").unlink()
    with pytest.raises(SystemExit, match="mysql_secrets_missing"):
        data_state(data, config, "8")


def test_refuse_unowned_or_incomplete_data(tmp_path):
    data, config = tmp_path / "data", tmp_path / "config"
    data.mkdir()
    (data / ".hidden").touch()
    with pytest.raises(SystemExit, match="mysql_unmanaged_data_directory"):
        data_state(data, config, "8")
    config.mkdir()
    (config / "data-version").write_text("8")
    with pytest.raises(SystemExit, match="mysql_initialized_data_missing"):
        data_state(data, config, "8")
    (data / ".hidden").unlink()
    (config / "initialized").write_text("8")
    with pytest.raises(SystemExit, match="mysql_initialized_data_missing"):
        data_state(data, config, "8")


def test_listeners_must_belong_to_the_expected_process():
    main = 'LISTEN 0 151 0.0.0.0:3406 0.0.0.0:* users:(("mysqld",pid=42,fd=16))'
    other = 'LISTEN 0 80 [::]:33060 [::]:* users:(("mysqld",pid=142,fd=3))'
    assert check_listeners([main, other], 42, "3406", verify=True)
    for line in (main, main.split(" users:")[0]):
        with pytest.raises(SystemExit, match="port_conflict"):
            check_listeners([line], 142, "3406", verify=False)
    with pytest.raises(SystemExit, match="mysql_x_plugin_listener"):
        check_listeners([main, other.replace("142", "42")], 42, "3406", verify=True)
    with pytest.raises(SystemExit, match="mysql_listener_missing"):
        check_listeners([other], 42, "3406", verify=True)
