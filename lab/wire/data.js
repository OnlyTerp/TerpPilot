// The list that goes in, the same for every app. Made up, and always the same one, so that a run can be repeated.
const FIRST = 'Acme,Acme Ltd,Acme Holdings,North Books,North Books East,Müller GmbH,O\'Brien & Sons,Zoë Bakery,Smith "The Fish" Co,Łódź Print,100% Cotton,A+B Parts,Harbor Tea,City Library,Lighthouse Inn'.split(',')
const names = [...FIRST, ...Array.from({ length: 25 }, (_, i) => `Customer ${i + 1}`)]
const MONTHS = 'January February March April May June July August September October November December'.split(' ')
const NOTES = ['', 'Paid by card', 'call "Sam" first', 'two\nlines', 'a & b = c?', 'über 10 %', '<b>not bold</b>', '0', 'true', '  spaces around  ', '7', 'line; drop table']
function rows(n, seed = 7) {
  let s = seed
  const r = k => (s = (s * 48271) % 2147483647) % k
  return Array.from({ length: n }, (_, i) => {
    const cents = [100000, 5, 123456789, 990][i % 17 === 3 ? r(4) : 9] ?? 100 + r(400000)
    const d = 1 + r(28), m = r(12), y = 2026 + r(3)
    const money = `${Math.floor(cents / 100).toString().replace(/\B(?=(\d{3})+$)/g, ',')}.${String(cents % 100).padStart(2, '0')}`
    return { customer: names[r(names.length)], amount: money, due: `${d} ${MONTHS[m]} ${y}`, paid: r(2) ? 'yes' : 'no', note: `${NOTES[r(NOTES.length)]}${r(5) ? ` #${1000 + i}` : ''}` }
  })
}
// What each row must be in the end, worked out apart from the learner.
const truth = r => ({
  customer: r.customer, cents: Math.round(parseFloat(r.amount.replace(/,/g, '')) * 100),
  due: (([d, m, y]) => `${y}-${String(MONTHS.indexOf(m) + 1).padStart(2, '0')}-${d.padStart(2, '0')}`)(r.due.split(' ')),
  paid: r.paid === 'yes', note: r.note,
})
module.exports = { names, rows, truth, MONTHS }
