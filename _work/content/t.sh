#!/bin/bash
export PATH=$HOME/.blood/bin:$PATH
rsync -a --delete /home/ubuntu/dev/bloodstro/content/src/ /home/ubuntu/dev/_work/content/src/
cd /home/ubuntu/dev/_work/content && blood "$@"
