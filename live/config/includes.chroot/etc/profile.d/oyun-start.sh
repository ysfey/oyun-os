# Starts the console on the TV screen. Other terminals stay normal for repairs.
if [ "$(id -un)" = oyuncu ] && [ "$(tty)" = /dev/tty1 ] && [ -z "$DISPLAY" ]; then
    exec startx /usr/local/bin/oyun-session -- :0 vt1 -keeptty -nolisten tcp -nocursor > /dev/null 2>&1
fi
