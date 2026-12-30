#!/bin/bash
# Installs the app on the virtual phone, opens it, uses both tabs and checks it is still running.
set -e
mkdir -p shots
adb install -r FriendsOnly.apk
adb logcat -c
adb shell am start -W -n com.nick.friendsonly/.MainActivity
sleep 40; adb exec-out screencap -p > shots/android-friends.png
adb shell uiautomator dump /sdcard/ui.xml >/dev/null || true
XY=$(adb shell cat /sdcard/ui.xml | python3 -c "
import re,sys
m=re.search(r'content-desc=\"Messages\"[^>]*bounds=\"\\[(\\d+),(\\d+)\\]\\[(\\d+),(\\d+)\\]', sys.stdin.read())
print((int(m[1])+int(m[3]))//2, (int(m[2])+int(m[4]))//2) if m else print('540 2250')")
adb shell input tap $XY
sleep 20; adb exec-out screencap -p > shots/android-messages.png
adb logcat -d -b crash > shots/android-crash.txt || true
adb shell pidof com.nick.friendsonly
! grep -q "com.nick.friendsonly" shots/android-crash.txt
