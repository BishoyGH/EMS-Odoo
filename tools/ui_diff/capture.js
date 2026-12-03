// Usage: node capture.js <outdir> [base_url] [db]
// Captures every screen in screens.json at a fixed viewport, plus a JSON
// "structure" file (list columns, form labels, tabs, buttons) used by diff.py.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const out = process.argv[2] || 'out';
const base = process.argv[3] || 'http://localhost:8069';
const db = process.argv[4] || 'ems';
const cfg = JSON.parse(fs.readFileSync(path.join(__dirname, 'screens.json')));
fs.mkdirSync(out, { recursive: true });

const extract = () => {
  const txt = (e) => e.innerText.trim().replace(/\s+/g, ' ');
  const q = (s) => [...document.querySelectorAll(s)];
  return {
    columns: q('.o_list_view thead th[data-name]').map(e => txt(e)).filter(Boolean),
    labels: q('.o_form_view .o_form_label').map(txt).filter(Boolean),
    tabs: q('.o_notebook .nav-link').map(txt),
    buttons: q('.o_control_panel button, .o_statusbar_buttons button').map(txt).filter(Boolean),
    heatmapHeaders: q('.o_ems_planner th, .o_ems_planner_grid th').map(txt).filter(Boolean).slice(0, 40),
    kanbanGroups: q('.o_kanban_header .o_column_title').map(txt),
  };
};

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: cfg.viewport, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  await page.goto(`${base}/web/login?db=${db}`);
  await page.fill('input[name=login]', 'admin');
  await page.fill('input[name=password]', 'admin');
  await page.click('button[type=submit]');
  await page.waitForSelector('.o_navbar, .o_home_menu', { timeout: 60000 });
  const structure = {};
  for (const s of cfg.screens) {
    try {
      await page.goto(`${base}/odoo/action-${s.action}`, { waitUntil: 'load' });
      await page.waitForSelector('.o_action', { timeout: 30000 });
      await page.waitForTimeout(2500);
      await page.screenshot({ path: path.join(out, `${s.id}.png`) });
      structure[s.id] = await page.evaluate(extract);
      // first record form, when the screen is a list
      if (await page.$('.o_list_view .o_data_row')) {
        await page.click('.o_list_view .o_data_row .o_data_cell', { timeout: 5000 }).catch(() => {});
        await page.waitForSelector('.o_form_view .o_form_sheet_bg, .o_form_view .o_form_renderer', { timeout: 8000 }).catch(() => {});
        await page.waitForTimeout(800);
        if (await page.$('.o_form_view')) {
          await page.screenshot({ path: path.join(out, `${s.id}__form.png`) });
          structure[`${s.id}__form`] = await page.evaluate(extract);
        }
      }
    } catch (e) {
      console.error('FAIL', s.id, e.message.split('\n')[0]);
      structure[s.id] = { error: e.message.split('\n')[0] };
    }
  }
  fs.writeFileSync(path.join(out, 'structure.json'), JSON.stringify(structure, null, 1));
  await browser.close();
})();
