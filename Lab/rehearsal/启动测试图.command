#!/bin/bash
cd "$(dirname "$0")" || exit 1
exec /usr/local/bin/python3 -u ndi.py
