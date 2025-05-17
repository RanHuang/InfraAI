[defaults]
inventory = {{current_pwd}}/inventory.yaml
# remote_user = username
private_key_file = ~/.ssh/id_ecdsa

host_key_checking = False
log_path = ~/.ansible/ansible.log
# retry_files_enabled = False
retry_files_save_path = ~/.ansible/ansible-retry
# remote_tmp = /tmp/ansible-$USER
nocows=1
forks=32
gathering = smart
fact_caching_timeout=259200
fact_caching = jsonfile
fact_caching_connection = ~/.ansible/
bin_ansible_callbacks=True
callback_whitelist = timer, profile_tasks
callbacks_enabled = profile_tasks
display_failed_stderr = true
deprecation_warnings = False
# command_warnings = False
action_warnings = False
interpreter_python = auto_silent
[ssh_connection]
ssh_args = -C -o ControlMaster=auto -o ControlPersist=5m
control_path = %(directory)s/%%h-%%r
scp_if_ssh=True
[privilege_escalation]
become = False
become_user = root
become_method = sudo
command_warnings = False
# become_ask_pass = True
