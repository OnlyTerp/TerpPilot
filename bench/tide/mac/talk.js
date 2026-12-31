// Taps TerpPilot's talk key, Control-Option-L.
ObjC.import("CoreGraphics");

const CONTROL = 59, OPTION = 58, L = 37;

function key(code, down, flags) {
  const event = $.CGEventCreateKeyboardEvent($(), code, down);
  $.CGEventSetFlags(event, flags);
  $.CGEventPost($.kCGHIDEventTap, event);
}

function run() {
  const control = $.kCGEventFlagMaskControl, both = control | $.kCGEventFlagMaskAlternate;
  key(CONTROL, true, control);
  key(OPTION, true, both);
  key(L, true, both);
  delay(0.1); // held for more than 0.4 seconds, it would listen only until it is let go
  key(L, false, both);
  key(OPTION, false, control);
  key(CONTROL, false, 0);
}
