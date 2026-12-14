#!/bin/zsh
# This browser version needs no Tkinter or special Python runtime.
cd "$(dirname "$0")" || exit 1
python3 main.py
app_exit=$?
if [ "$app_exit" -ne 0 ]; then
    read "reply?Press Enter to close."
fi
exit "$app_exit"
