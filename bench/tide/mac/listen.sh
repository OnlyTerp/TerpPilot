# A tap on its talk key opens a call, which stays open while TerpPilot works. It closes when nobody has said a
# word for three minutes, or with another tap.
# What is said over its spoken answer is lost, so this lets it finish, as a person does.
osascript -l JavaScript control.js silence
pmset -g assertions | grep -q audio-in || exec osascript -l JavaScript talk.js
