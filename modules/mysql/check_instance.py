"""Read-only checks shared by MySQL preflight and verification."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path


def data_state(data, config, version):
    for path in (data, config):
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise SystemExit("mysql_invalid_directory: " + str(path))

    marker = config / "data-version"
    initialized = config / "initialized"
    for path in (marker, initialized):
        if path.is_symlink() or (path.exists() and path.read_text().strip() != version):
            raise SystemExit("unsupported_mysql_data_version")

    populated = data.exists() and any(data.iterdir())
    if populated or initialized.exists():
        if not marker.exists():
            raise SystemExit("mysql_unmanaged_data_directory")
        tables = data / "mysql"
        if tables.is_symlink() or not tables.is_dir():
            raise SystemExit("mysql_initialized_data_missing")
    secrets = config / "secrets.env"
    if marker.exists() and (secrets.is_symlink() or not secrets.is_file()):
        raise SystemExit("mysql_secrets_missing")
    return {
        "initialize": not populated,
        "bootstrap": not initialized.exists(),
        "managed": marker.exists(),
    }


def check_listeners(lines, pid, port, verify):
    found = False
    for line in lines:
        local_port = line.split()[3].rsplit(":", 1)[-1]
        owners = set(re.findall(r'pid=(\d+),', line))
        if local_port == port:
            if not pid or owners != {str(pid)}:
                raise SystemExit("port_conflict")
            found = True
        if verify and local_port == "33060" and str(pid) in owners:
            raise SystemExit("mysql_x_plugin_listener")
    if verify and not found:
        raise SystemExit("mysql_listener_missing")
    return found


def service_state(unit, home, config_file, port, verify):
    result = subprocess.run(
        ["systemctl", "show", "-p", "LoadState,FragmentPath,MainPID", unit],
        stdout=subprocess.PIPE, universal_newlines=True)
    props = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    fragment = Path("/etc/systemd/system") / unit
    pid = int(props.get("MainPID", "0"))
    if props.get("LoadState") != "not-found" or fragment.exists() or fragment.is_symlink():
        command = [home + "/bin/mysqld", "--defaults-file=" + config_file]
        if (result.returncode or props.get("FragmentPath") != str(fragment)
                or fragment.is_symlink()
                or "ExecStart=" + " ".join(command) not in fragment.read_text().splitlines()):
            raise SystemExit("mysql_unmanaged_unit")
        if pid:
            args = Path("/proc/{}/cmdline".format(pid)).read_bytes().split(b"\0")
            if args[:2] != [os.fsencode(arg) for arg in command]:
                raise SystemExit("mysql_unmanaged_process")
    listeners = subprocess.check_output(["ss", "-Hlntp"], universal_newlines=True)
    found = check_listeners(listeners.splitlines(), pid, port, verify)
    # The stable config may have been written just before a restart was interrupted.
    return bool(pid and not found)


if __name__ == "__main__":
    mode, unit, home, config_file, port, *args = sys.argv[1:]
    restart = service_state(unit, home, config_file, port, mode == "verify")
    if mode == "inspect":
        data, config, version = args
        print(json.dumps(dict(data_state(Path(data), Path(config), version), restart=restart)))
