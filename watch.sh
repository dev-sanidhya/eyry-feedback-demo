#!/bin/zsh
# Starts the demo again if it stops. Usage: ./watch.sh [port]. Stop the watch before stopping the demo: pkill -f watch.sh
cd "${0:A:h}"; P=${1:-8090}; miss=0
while true; do
  if lsof -tnP -iTCP:$P -sTCP:LISTEN >/dev/null; then miss=0; else miss=$((miss+1)); fi
  if [ $miss -ge 2 ]; then echo "$(date '+%F %T') port $P was down, starting the demo again" >> cache/run/watch.log; PORT=$P nohup .venv/bin/python live.py >> cache/run/server.log 2>&1 < /dev/null & miss=-6; fi
  sleep 2
done
