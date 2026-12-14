#!/usr/bin/env bash
cd "$(dirname "$0")"
curl -s -o /dev/null --trace-ascii trace_A_sem_redirect.txt --trace-time http://pypi.org/robots.txt
curl -s -L -o /dev/null --trace-ascii trace_B_com_redirect.txt --trace-time http://pypi.org/robots.txt
python3 analisa_trace.py pypi.org trace_A_sem_redirect.txt trace_B_com_redirect.txt
