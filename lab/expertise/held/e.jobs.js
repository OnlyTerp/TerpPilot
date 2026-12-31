const pick = (a, r) => a[Math.floor(r() * a.length)];
const dates = ["2024-03-14", "2024-04-22", "2024-05-09", "2024-06-18", "2024-07-27", "2024-08-31"];
const notes = ["smooth air", "strong thermals", "crosswind practice", "checkride preparation", "quiet circuit"];
const fields = ["Alpha", "Bravo", "Crosswind", "Home", "Meadow East"];
const minutes = [25, 35, 45, 60, 75, 90, 120];
const fees = [7, 8, 9, 10, 12, 15];

function flight(DB, r) {
  return DB.flights.length ? pick(DB.flights, r) : null;
}

export default {
  logFlight: {
    ask: "Log a {minutes}-minute flight on {date} with {pilot} flying {glider}.",
    p: (DB, r) => ({
      date: pick(dates, r),
      pilot: pick(DB.members, r).name,
      glider: pick(DB.fleet, r).reg,
      minutes: pick(minutes, r)
    }),
    x: (DB, p) => {
      DB.flights.push({
        id: DB.nextF++,
        date: p.date,
        glider: p.glider,
        pilot: p.pilot,
        launch: "winch",
        off: "10:00",
        minutes: p.minutes,
        field: "Home",
        note: ""
      });
      return DB;
    }
  },

  enterFlight: {
    ask: "Enter a flight for {pilot} in {glider} on {date}, lasting {minutes} minutes.",
    p: (DB, r) => ({
      pilot: pick(DB.members, r).name,
      glider: pick(DB.fleet, r).reg,
      date: pick(dates, r),
      minutes: pick(minutes, r)
    }),
    x: (DB, p) => {
      DB.flights.push({
        id: DB.nextF++,
        date: p.date,
        glider: p.glider,
        pilot: p.pilot,
        launch: "winch",
        off: "10:00",
        minutes: p.minutes,
        field: "Home",
        note: ""
      });
      return DB;
    }
  },

  changeFlightDate: {
    ask: "Change the date of flight #{id} to {date}.",
    p: (DB, r) => {
      const f = flight(DB, r);
      return { id: f && f.id, date: pick(dates, r) };
    },
    x: (DB, p) => {
      const f = DB.flights.find(x => x.id === p.id);
      if (!f) return null;
      f.date = p.date;
      return DB;
    }
  },

  changeFlightMinutes: {
    ask: "Change the duration of flight #{id} to {minutes} minutes.",
    p: (DB, r) => {
      const f = flight(DB, r);
      return { id: f && f.id, minutes: pick(minutes, r) };
    },
    x: (DB, p) => {
      const f = DB.flights.find(x => x.id === p.id);
      if (!f) return null;
      f.minutes = p.minutes;
      return DB;
    }
  },

  changeFlightField: {
    ask: "Change the landing field of flight #{id} to {field}.",
    p: (DB, r) => {
      const f = flight(DB, r);
      return { id: f && f.id, field: pick(fields, r) };
    },
    x: (DB, p) => {
      const f = DB.flights.find(x => x.id === p.id);
      if (!f) return null;
      f.field = p.field;
      return DB;
    }
  },

  changeFlightNote: {
    ask: "Change the note on flight #{id} to “{note}”.",
    p: (DB, r) => {
      const f = flight(DB, r);
      return { id: f && f.id, note: pick(notes, r) };
    },
    x: (DB, p) => {
      const f = DB.flights.find(x => x.id === p.id);
      if (!f) return null;
      f.note = p.note;
      return DB;
    }
  },

  deleteFlight: {
    ask: "Delete flight #{id}.",
    p: (DB, r) => {
      const f = flight(DB, r);
      return { id: f && f.id };
    },
    x: (DB, p) => {
      if (!DB.flights.some(x => x.id === p.id)) return null;
      DB.flights = DB.flights.filter(x => x.id !== p.id);
      return DB;
    }
  },

  syncFlightLog: {
    ask: "Press Sync log on flight #{id}.",
    p: (DB, r) => {
      const f = flight(DB, r);
      return { id: f && f.id };
    },
    x: (DB, p) => {
      const f = DB.flights.find(x => x.id === p.id);
      if (!f) return null;
      f.minutes += 5;
      return DB;
    }
  },

  setWinchFee: {
    ask: "Set the winch launch fee to {feeWinch} euros.",
    p: (DB, r) => ({ feeWinch: pick(fees, r) }),
    x: (DB, p) => {
      DB.settings.feeWinch = p.feeWinch;
      return DB;
    }
  },

  correctFlightDetails: {
    ask: "Correct flight #{id} so its date is {date} and its duration is {minutes} minutes.",
    p: (DB, r) => {
      const f = flight(DB, r);
      return { id: f && f.id, date: pick(dates, r), minutes: pick(minutes, r) };
    },
    x: (DB, p) => {
      const f = DB.flights.find(x => x.id === p.id);
      if (!f) return null;
      f.date = p.date;
      f.minutes = p.minutes;
      return DB;
    }
  }
};
