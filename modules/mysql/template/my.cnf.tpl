[mysqld]
basedir={{ mysql_home }}
datadir={{ mysql_data_dir }}
plugin_dir={{ mysql_home }}/lib/plugin
socket={{ mysql_socket }}
pid-file={{ mysql_pid_file }}
port={{ mysql_port }}
bind-address={{ mysql_bind_address }}
mysqlx=0
innodb_buffer_pool_size={{ mysql_buffer_pool_size }}
{{ mysql_extra }}
