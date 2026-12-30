// What a hand does in each app to enter one row. In TerpPilot this part exists already (src/teach.py, src/bulk.py); here it is written out.
// The learner never sees this file's knowledge: it gets the row and the traffic.
const { truth } = require('./data.js')
const plain = r => r.amount.replace(/,/g, '')

module.exports = {
  django: {
    title: 'Django admin', home: 'http://127.0.0.1:8001/admin/', form: 'http://127.0.0.1:8001/admin/books/invoice/add/',
    async login(p) { await p.goto(this.home); await p.fill('#id_username', 'lab'); await p.fill('#id_password', 'labpass123'); await p.click('[type=submit]'); await p.waitForURL('**/admin/') },
    async open(p) { await p.goto(this.form) },
    async fill(p, r) {
      await p.selectOption('#id_customer', { label: r.customer }); await p.fill('#id_amount', plain(r)); await p.fill('#id_due', truth(r).due)
      if (r.paid === 'yes') await p.check('#id_paid')
      await p.fill('#id_note', r.note)
    },
    save: p => p.click('[name=_save]', { noWaitAfter: true }),
  },
  pocketbase: {
    title: 'PocketBase', home: 'http://127.0.0.1:8002/_/', form: 'http://127.0.0.1:8002/_/#/collections?collection=invoices',
    async login(p) { await p.goto(this.home); await p.fill('input[type=email]', 'lab@example.com'); await p.fill('input[type=password]', 'labpass123'); await p.keyboard.press('Enter'); await p.getByRole('button', { name: 'New collection' }).waitFor() },
    async open(p) { await p.goto('about:blank'); await p.goto(this.form); await p.getByRole('button', { name: 'New record' }).first().click() },
    async fill(p, r) {
      await p.getByRole('button', { name: 'Open records picker' }).click()
      const box = p.locator('.records-picker-modal')
      await box.locator('.list-item').filter({ has: p.getByText(r.customer, { exact: true }) }).first().click()
      await box.getByRole('button', { name: /^(Set|Select)/ }).click()
      await p.locator('input[name=amount]').fill(plain(r)); await p.locator('input[name=due]').fill(truth(r).due + 'T00:00')
      if (r.paid === 'yes') { await p.locator('label[for^=bool_]').click(); if (!await p.locator('input[name=paid]').isChecked()) throw new Error('the switch did not move') }
      await p.locator('[name=note]').fill(r.note)
    },
    save: p => p.getByRole('button', { name: 'Create', exact: true }).click({ noWaitAfter: true }),
  },
  directus: {
    title: 'Directus', home: 'http://127.0.0.1:8055/admin/login', form: 'http://127.0.0.1:8055/admin/content/invoices/+',
    async login(p) {
      await p.goto(this.home); await p.fill('input[type=email]', 'lab@example.com'); await p.fill('input[type=password]', 'labpass123'); await p.keyboard.press('Enter')
      await p.waitForURL(/content/); // Its questions to the owner of an installation are put off, not answered.
      for (const name of ['Skip', 'Remind Later']) { const b = p.getByRole('button', { name, exact: true }); await p.addLocatorHandler(b, () => b.click({ timeout: 2000 }).catch(() => {}), { noWaitAfter: true }) }
    },
    async open(p) { await p.goto('about:blank'); await p.goto(this.form); await p.getByText('Select an item').waitFor() },
    async fill(p, r) {
      await p.getByText('Select an item').click(); const row = p.locator('tr.table-row')
      await row.first().waitFor(); await p.locator('.search-input').first().click(); await p.getByPlaceholder('Search Items...').fill(r.customer)
      await p.waitForResponse(x => new URL(x.url()).searchParams.get('search') === r.customer && /fields/.test(x.url()))
      const it = row.filter({ has: p.getByText(r.customer, { exact: true }) }).first()
      if (!await it.waitFor({ timeout: 1500 }).then(() => true, () => false)) await p.getByPlaceholder('Search Items...').fill('')        // on SQLite its search does not find "Łódź": then by eye, in the whole list
      await it.click()
      await p.getByRole('button', { name: 'Save', exact: true }).last().click(); await row.first().waitFor({ state: 'hidden' })
      await p.locator('input[field=amount]').fill(plain(r)); await p.locator('input[field=due]').fill(truth(r).due)
      if (r.paid === 'yes') await p.getByRole('checkbox').first().click()
      await p.locator('textarea').fill(r.note)
    },
    save: p => p.getByRole('button', { name: 'Save', exact: true }).first().click({ noWaitAfter: true }),
  },
  ...Object.fromEntries(['rule', 'signed', 'lookalike', 'rare'].map(kind => [kind, {
    title: { rule: 'Trap: large amounts go another way', signed: 'Trap: every request is signed', lookalike: 'Trap: two customers with one name', rare: 'Trap: one customer is silently treated in another way' }[kind],
    home: `http://127.0.0.1:8009/${kind}`, form: `http://127.0.0.1:8009/${kind}`,
    async login(p) { await p.goto(this.home) }, async open(p) { await p.goto(this.form) },
    async fill(p, r) { await p.selectOption('#customer', { label: r.customer }); await p.fill('#amount', plain(r)); await p.fill('#due', truth(r).due); if (r.paid === 'yes') await p.check('#paid'); await p.fill('#note', r.note) },
    save: p => p.click('#save', { noWaitAfter: true }),
  }])),
}
