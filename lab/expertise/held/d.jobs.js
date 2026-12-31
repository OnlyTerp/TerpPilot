const KINDS = ['Lock', 'Puzzle', 'Furniture', 'Clue sample'];
const STATES = ['Ready', 'Needs oil', 'Fragile', 'In repair'];
const NEW_PROPS = [
  'Brass owl latch', 'Ivory moon key', 'Copper cipher box',
  'Velvet clue cabinet', 'Clockmaker’s mirror', 'Silver scent vial'
];
const NOTES = [
  'tested after midnight reset', 'sample cork is loose',
  'staff favourite', 'needs a quiet hinge', 'paint hides the seam',
  'keep away from damp walls'
];
const COURIERS = ['Sam Bell', 'Nora Quill', 'Petr Vale', 'Luca Marsh', 'Iris Crowe'];
const CRATES = ['Crate 40', 'Crate 41', 'Crate 77', 'Crate 108', 'Blue crate'];
const ROOM_NAMES = ['Velvet Observatory', 'Ivory Staircase', 'Cipher Conservatory', 'Lantern Cellar'];
const WORKSHOPS = ['North attic', 'South workshop', 'Clocktower loft', 'Basement bench'];
const propNames = ['Aster', 'Rowan', 'Juniper', 'Sable', 'Marlow', 'Wren'];

const choose = (r, a) => a[Math.floor(r() * a.length)];
const int = (r, lo, hi) => lo + Math.floor(r() * (hi - lo + 1));
const pad = n => String(n).padStart(2, '0');
const item = (DB, r) => DB.items.length ? choose(r, DB.items) : null;
const missingPropParams = () => ({_id: -1, name: 'missing prop'});

function isoDate(r) {
  return `2027-${pad(int(r, 1, 12))}-${pad(int(r, 1, 28))}`;
}

function targetParams(DB, r) {
  const x = item(DB, r);
  return x ? {_id: x.id, name: x.name} : missingPropParams();
}

function findItem(DB, id) {
  return DB.items.find(x => x.id == id);
}

export default {
  addProp: {
    ask: 'Please add the prop {name} to {room} as a {kind} in {state} condition with notes saying “{notes}”.',
    p: (DB, r) => ({
      name: choose(r, NEW_PROPS),
      room: choose(r, DB.rooms),
      kind: choose(r, KINDS),
      state: choose(r, STATES),
      notes: choose(r, NOTES)
    }),
    x: (DB, p) => {
      if (!p.name.trim()) return DB;
      DB.items.unshift({
        id: DB.next++,
        name: p.name.trim(),
        room: p.room,
        kind: p.kind,
        state: p.state,
        notes: p.notes
      });
      return DB;
    }
  },

  addDelivery: {
    ask: 'Add a delivery from {courier} on {_day} for {room} in {crate}.',
    p: (DB, r) => ({
      courier: choose(r, COURIERS),
      _day: isoDate(r),
      room: choose(r, DB.rooms),
      crate: choose(r, CRATES)
    }),
    x: (DB, p) => {
      const courier = p.courier.trim(), day = p._day.trim();
      if (!courier || !day) return DB;
      DB.deliveries.push({
        id: Math.max(...DB.deliveries.map(x => x.id)) + 1,
        courier,
        day,
        room: p.room,
        crate: p.crate || 'Unlabelled crate',
        received: false
      });
      return DB;
    }
  },

  renameProp: {
    ask: 'Rename the prop {name} to {newName}.',
    p: (DB, r) => ({
      ...targetParams(DB, r),
      newName: choose(r, propNames) + ' ' + choose(r, ['cipher box', 'brass latch', 'mirror key', 'gear door'])
    }),
    x: (DB, p) => {
      const x = findItem(DB, p._id);
      if (!x) return null;
      Object.assign(x, {
        name: p.newName,
        room: x.room,
        kind: x.kind,
        state: x.state,
        notes: x.notes
      });
      return DB;
    }
  },

  moveProp: {
    ask: 'Move the prop {name} to {room}.',
    p: (DB, r) => ({
      ...targetParams(DB, r),
      room: choose(r, DB.rooms)
    }),
    x: (DB, p) => {
      const x = findItem(DB, p._id);
      if (!x) return null;
      Object.assign(x, {
        name: x.name,
        room: p.room,
        kind: x.kind,
        state: x.state,
        notes: x.notes
      });
      return DB;
    }
  },

  changePropType: {
    ask: 'Change the type of the prop {name} to {kind}.',
    p: (DB, r) => ({
      ...targetParams(DB, r),
      kind: choose(r, KINDS)
    }),
    x: (DB, p) => {
      const x = findItem(DB, p._id);
      if (!x) return null;
      Object.assign(x, {
        name: x.name,
        room: x.room,
        kind: p.kind,
        state: x.state,
        notes: x.notes
      });
      return DB;
    }
  },

  rewritePropNotes: {
    ask: 'Rewrite the notes for the prop {name} as “{notes}”.',
    p: (DB, r) => ({
      ...targetParams(DB, r),
      notes: choose(r, NOTES)
    }),
    x: (DB, p) => {
      const x = findItem(DB, p._id);
      if (!x) return null;
      Object.assign(x, {
        name: x.name,
        room: x.room,
        kind: x.kind,
        state: x.state,
        notes: p.notes
      });
      return DB;
    }
  },

  removeProp: {
    ask: 'Remove the prop {name} from the prop room.',
    p: (DB, r) => targetParams(DB, r),
    x: (DB, p) => {
      const x = findItem(DB, p._id);
      if (!x) return null;
      DB.items = DB.items.filter(y => y.id != p._id);
      return DB;
    }
  },

  inspectProp: {
    ask: 'Press Inspect for the prop {name}.',
    p: (DB, r) => targetParams(DB, r),
    x: (DB, p) => {
      const x = findItem(DB, p._id);
      if (!x) return null;
      const order = ['Ready', 'Needs oil', 'Fragile', 'In repair'];
      x.state = order[(order.indexOf(x.state) + 1) % 4];
      return DB;
    }
  },

  changeWorkshopSetting: {
    ask: 'Change the workshop location setting to {workshop}.',
    p: (DB, r) => ({workshop: choose(r, WORKSHOPS)}),
    x: (DB, p) => {
      DB.settings = {
        workshop: p.workshop,
        oilEvery: DB.settings.oilEvery,
        lowSample: +String(DB.settings.lowSample) || 0
      };
      return DB;
    }
  },

  addRoom: {
    ask: 'Add a new room called {room}.',
    p: (DB, r) => ({room: choose(r, ROOM_NAMES)}),
    x: (DB, p) => {
      if (!p.room.trim()) return DB;
      DB.rooms.push(p.room.trim());
      return DB;
    }
  }
};
