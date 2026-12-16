// Gera "recursos/docs/Tutorial DoomResume.pdf" a partir de tutorial.html (precisa do Playwright).
// Uso: node recursos/docs/tutorial/gerar_pdf.js
const path = require('path');
let pw; try { pw = require('playwright'); } catch { pw = require('/opt/node22/lib/node_modules/playwright'); }
(async () => {
  const b = await pw.chromium.launch();
  const pg = await b.newPage();
  await pg.goto('file://' + path.join(__dirname, 'tutorial.html'));
  await pg.waitForTimeout(500);
  await pg.pdf({ path: path.join(__dirname, '..', 'Tutorial DoomResume.pdf'), format: 'A4', printBackground: true,
    displayHeaderFooter: true, headerTemplate: '<span></span>',
    footerTemplate: '<div style="font-size:8px;color:#888;width:100%;text-align:center">DoomResume 1.2 · <span class="pageNumber"></span>/<span class="totalPages"></span></div>',
    margin: { top: '16mm', bottom: '18mm', left: '15mm', right: '15mm' } });
  await b.close();
})();
