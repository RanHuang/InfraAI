#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import yaml
import json
import os
import shutil
import time


def parse_file(path):
    obj = None
    with open(path, "r", encoding="utf-8") as f:
        if path.endswith('.yml') or path.endswith('.yaml'):
            obj = yaml.load(f, Loader=yaml.UnsafeLoader)
        elif path.endswith('.json'):
            obj = json.loads(f.read())
        elif path.endswith('.dict'):
            obj = yaml.load(f, Loader=yaml.UnsafeLoader)
        elif '.' not in os.path.basename(path):
            obj = dict([(i.strip(), None) for i in f.readlines() if i.strip()])
    return obj


def scan_docs(path):
    docs = {}
    for filename in os.listdir(path):
        child = os.path.join(path, filename)
        name = filename.split('.')[0]
        if os.path.isdir(child):
            print("dir: {}".format(child))
            content_dir = scan_docs(child)
            docs.setdefault(name, {}).update(content_dir)
        else:
            content_file = parse_file(child)
            if name == 'global':
                docs.update(content_file)
            else:
                docs.setdefault(name, {}).update(content_file)
    return docs


if __name__ == '__main__':
    import sys

    if len(sys.argv) != 2:
        print('Usage: %s <inventroy-name>' % sys.argv[0])
        sys.exit(1)
    inventroy = sys.argv[1]
    inventory_dir = os.path.dirname(os.path.abspath(__file__))
    docs = scan_docs(os.path.join(inventory_dir, inventroy))
    output = {}

    for attr_name, attr in docs.items():
        if isinstance(attr, dict):
            for group_name, group in attr.items():
                if isinstance(group, dict):
                    output.setdefault(group_name, {}).setdefault(attr_name, {}).update(group)
    
    inventory_file_path = os.path.join(inventory_dir, inventroy + '.yaml')
    with open(inventory_file_path, 'w', encoding="utf-8") as f:
        yaml.dump(output, f, default_flow_style=False, encoding="utf-8", allow_unicode=True)
    
    # backup inventory file
    inventory_backup_dir = os.path.join(inventory_dir, 'backup')
    if not os.path.exists(inventory_backup_dir):
        os.mkdir(inventory_backup_dir)
    inventory_backup_file_path = os.path.join(inventory_backup_dir, inventroy + "-" + time.strftime("%Y%m%d%H%M%S") + ".yaml")
    shutil.copyfile(inventory_file_path, inventory_backup_file_path)
