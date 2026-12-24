# private Blood 0.0.22 environment: source this. HOME is a private home whose .blood holds 0.0.22 and whose
# .cache/blood and .cache/bloodstro are private; .npm, .local and .cache/bs-build link to the real ones.
export REAL_HOME=/home/ubuntu
export HOME=$REAL_HOME/.cache/bs-build/blood-next/home
export PATH=$HOME/.blood/bin:$(echo "$PATH" | sed "s#$REAL_HOME/.blood/bin:##g")
unset XDG_CACHE_HOME
