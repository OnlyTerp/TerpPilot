// control.js ready | task: wait until TerpPilot takes tasks, or give it the task, answer what it asks, and
// wait for its end.
// control.js hears | silence | attend, for spoken sentences: wait until it listens, or until it has said its
// answer, or answer whatever it asks from now on.
//
// Its MCP server takes tasks, too, but does less for a program than for its user: no commands, no files,
// no games, no timers, and more questions. So the sentence goes into the text field of its window, which
// stands behind the others, through the accessibility interface: no mouse, no clipboard, and the keyboard
// stays with the application in front. What became of a task stands in its history.
ObjC.import("AppKit");
ObjC.import("ApplicationServices");
ObjC.import("stdlib");
for (const [name, type] of Object.entries({
  AXUIElementCreateApplication: ["id", ["int"]],
  AXUIElementCopyAttributeValue: ["int", ["id", "id", "id *"]],
  AXUIElementSetAttributeValue: ["int", ["id", "id", "id"]],
  AXUIElementPerformAction: ["int", ["id", "id"]],
})) ObjC.bindFunction(name, type);
const here = Application.currentApplication();
here.includeStandardAdditions = true;

const STOP = "Stop", YES = "Yes, do it", NO = "No, leave it"; // its buttons

function get(element, name) {
  const value = Ref();
  return $.AXUIElementCopyAttributeValue(element, $(name), value) === 0 ? value[0] : undefined;
}

function text(element, name) {
  const value = get(element, name);
  const words = value === undefined ? "" : ObjC.unwrap(value);
  return typeof words === "string" ? words : "";
}

function elements(element, name) {
  const all = get(element, name);
  return all === undefined ? [] : Array.from({ length: all.count }, (_, i) => all.objectAtIndex(i));
}

const running = () =>
  $.NSRunningApplication.runningApplicationsWithBundleIdentifier("com.onlyterp.TerpPilot");

// The list has only what is on the present Space, and a window in full screen has a Space of its own. The main
// window is named wherever it is.
function windows() {
  const all = running();
  if (!all.count) throw new Error("TerpPilot has quit");
  const app = $.AXUIElementCreateApplication(all.objectAtIndex(0).processIdentifier);
  const main = get(app, "AXMainWindow");
  return [...elements(app, "AXWindows"), ...(main ? [main] : [])];
}

// The first element that `fits`, of its window and of the bar that it shows while it works.
function find(fits, among = windows()) {
  for (const element of among) {
    const found = fits(element) ? element : find(fits, elements(element, "AXChildren"));
    if (found) return found;
  }
}

const label = (element) => text(element, "AXTitle") || text(element, "AXDescription");
const button = (...starts) =>
  find((one) => text(one, "AXRole") === "AXButton" && starts.some((start) => label(one).startsWith(start)));
const field = () => find((one) => text(one, "AXPlaceholderValue") === "Tell Terp what to do");

// What `look` returns, once that is something, or undefined after `seconds`.
function wait(seconds, look) {
  for (const end = Date.now() + seconds * 1000; Date.now() < end; delay(0.1)) {
    const found = look();
    if (found) return found;
  }
}

// Its finished tasks, the newest first.
function history() {
  const file = $.NSString.stringWithContentsOfFileEncodingError(
    "/logs/agent/terppilot/history.json", $.NSUTF8StringEncoding, null);
  return file.isNil() ? [] : JSON.parse(file.js);
}

function answer() {
  // Two sentences can be waited for at the same time; one of the two answers.
  const files = $.NSFileManager.defaultManager, lock = "/tmp/terppilot-answer";
  if (!files.createDirectoryAtPathWithIntermediateDirectoriesAttributesError(lock, false, $(), null)) return;
  try {
    const area = find((one) => text(one, "AXRole") === "AXScrollArea");
    if (!area || !button(YES)) return; // taken back meanwhile
    const question = text(find((one) => text(one, "AXValue"), elements(area, "AXChildren")), "AXValue");
    const quoted = "'" + question.replace(/'/g, "'\\''") + "'";
    const yes = here.doShellScript(`"$TIDE_USER" asks ${quoted}`) === "yes";
    const pressed = button(yes ? YES : NO);
    if (pressed) $.AXUIElementPerformAction(pressed, $("AXPress"));
    delay(0.7); // until the question is gone
  } finally {
    files.removeItemAtPathError(lock, null);
  }
}

function ready() {
  if (!wait(30, () => running().count) || !wait(60, field)) throw new Error("TerpPilot shows no text field");
  // Such as "Terp can't see your windows yet", when it lacks a permission.
  const lack = find((one) => text(one, "AXValue").startsWith("Terp can't"));
  if (lack) throw new Error(text(lack, "AXValue"));
  return "ready";
}

// What `send` returns. When the sentence does not arrive, this ends with 75, by which tide knows that it says
// nothing of the product; one that has quit failed by itself.
function handOver(send) {
  try { return send(); } catch (error) {
    if (!running().count) throw error;
    console.log(error.message);
    $.exit(75);
  }
}

function send(words) {
  // While it asks something, the question stands in the field's place.
  const box = wait(30, () => (button(YES) ? answer() : field()));
  if (!box) throw new Error("TerpPilot shows no text field");
  $.AXUIElementSetAttributeValue(box, $("AXFocused"), $.NSNumber.numberWithBool(true));
  // Inserted, as typing does it: a new AXValue would be shown and never reach the application.
  $.AXUIElementSetAttributeValue(box, $("AXSelectedText"), $(words));
  $.AXUIElementPerformAction(box, $("AXConfirm"));
  const taken = () => { const now = field(); return !now || !text(now, "AXValue"); };
  if (!wait(5, taken)) throw new Error("TerpPilot did not take the sentence");
}

function task(words) {
  const before = history().length;
  handOver(() => send(words));
  // It has a button "Stop" while it works and while it says aloud what it did, and "Stop waiting for ..."
  // while it watches for something to happen. Some sentences, such as "stop", are no task and never come
  // into its history.
  let quiet = 0;
  while (quiet < 1 || (quiet < 5 && history().length === before)) {
    delay(0.5);
    const now = button(STOP, YES);
    quiet = now ? 0 : quiet + 0.5;
    if (now && label(now) === YES) answer();
  }
  const all = history();
  return all.slice(0, all.length - before).map((one) => JSON.stringify(one)).join("\n") || "no task";
}

function hears() {
  if (!wait(30, () => button("Stop listening"))) throw new Error("TerpPilot does not listen");
  return "listens";
}

function silence() {
  // While it works its examples are gone from the window; while it only speaks they stand below "Stop".
  const speaks = () =>
    find((one) => text(one, "AXRole") === "AXButton" && label(one) === STOP) && button("More examples");
  if (!speaks()) return;
  wait(10, () => !speaks());
  delay(0.5); // it does not listen sooner
}

function attend() {
  for (;;) {
    if (button(YES)) answer();
    delay(1);
  }
}

function run([what]) {
  if (what !== "task") return { ready, hears, silence, attend }[what]();
  return task(ObjC.unwrap($.NSProcessInfo.processInfo.environment.objectForKey("TIDE_INSTRUCTION")));
}
