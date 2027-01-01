[Unit]
Description=MySQL single-node native service (user unit)

[Service]
Type=simple
ExecStart={{ mysql_home }}/bin/mysqld --defaults-file={{ mysql_config_file }}
Restart=on-failure
RestartSec=10
TimeoutStartSec=300
TimeoutStopSec=300
LimitNOFILE=65535
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=default.target
