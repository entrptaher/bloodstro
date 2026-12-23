#!/bin/bash
/home/ubuntu/dev/_work/content/t.sh check 2>&1 | head -${1:-40}
