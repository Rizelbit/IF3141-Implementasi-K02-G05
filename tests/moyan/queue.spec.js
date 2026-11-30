// Run with Playwright Test against a disposable M5 DB only.
// The test account needs Cashier + combined Production groups; no fixed credentials.
const { test, expect } = require('@playwright/test');
test('production queue refreshes in a second authenticated session', async ({ browser }) => {
    const base = process.env.MOYAN_TEST_URL || 'http://localhost:8069';
    const db = process.env.MOYAN_TEST_DB || '';
    if (!db.startsWith('moyan_m5_')) throw new Error('Dedicated M5 database required');
    if (!process.env.MOYAN_TEST_LOGIN || !process.env.MOYAN_TEST_PASSWORD) throw new Error('Provide temporary test credentials in environment');
    const sessions = await Promise.all([browser.newContext(), browser.newContext()]);
    async function rpc(context, path, params) {
        const response = await context.request.post(base + path, { data: { jsonrpc: '2.0', method: 'call', params, id: 1 } });
        const result = await response.json();
        if (result.error) throw new Error(result.error.data?.message || result.error.message);
        return result.result;
    }
    try {
        for (const context of sessions) {
            await rpc(context, '/web/session/authenticate', { db, login: process.env.MOYAN_TEST_LOGIN, password: process.env.MOYAN_TEST_PASSWORD });
        }
        const call = (context, model, method, args, kwargs = {}) => rpc(context, '/web/dataset/call_kw/' + model + '/' + method, { model, method, args, kwargs });
        const actionRows = await call(sessions[0], 'ir.model.data', 'search_read', [[['module', '=', 'moyan_operations'], ['name', '=', 'action_queue']]], { fields: ['res_id'], limit: 1 });
        // Account must be authorised to read metadata in this dedicated test setup.
        const action = actionRows[0].res_id;
        const lineRows = await call(sessions[0], 'moyan.order.line', 'search_read', [[['order_id.payment_status', '=', 'confirmed'], ['order_state', '=', 'paid'], ['state', '=', 'waiting']]], { fields: ['id', 'pager', 'product_id'], limit: 1 });
        if (!lineRows.length) throw new Error('Prepare a confirmed payment with an unstarted item before this test');
        const line = lineRows[0];
        const pages = await Promise.all(sessions.map(c => c.newPage()));
        await Promise.all(pages.map(p => p.goto(base + '/web?db=' + db + '#action=' + action)));
        const row = page => page.locator('.o_data_row').filter({ hasText: line.pager }).filter({ hasText: line.product_id[1] }).first();
        await expect(row(pages[1])).toContainText('Menunggu');
        await call(sessions[0], 'moyan.order.line', 'action_start', [[line.id]]);
        // No reload()/goto() after mutation: session two must refresh itself.
        await expect(row(pages[1])).toContainText('Diproses', { timeout: 15000 });
        await call(sessions[0], 'moyan.order.line', 'action_done', [[line.id]]);
        await expect(row(pages[1])).toContainText('Selesai', { timeout: 15000 });
    } finally {
        await Promise.all(sessions.map(c => c.close()));
    }
});
