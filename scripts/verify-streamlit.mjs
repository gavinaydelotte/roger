// Browser QA only. Roger's Streamlit runtime does not load or require this script.
import assert from 'node:assert/strict';
import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { chromium } from 'playwright';
import { browserOptions, qaScratch } from './quality/scratch.mjs';

const scratch = await qaScratch();
const browser = await chromium.launch(browserOptions);
const base = process.env.ROGER_STREAMLIT_URL || 'http://127.0.0.1:8501';
const errors = [];
let checks = 0;
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const page = await context.newPage();
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto(base);
  await page.getByRole('heading', { name: 'Roger', exact: true }).waitFor();
  await page.getByText('Reader', {exact:true}).click();
  await page.locator('input[type=file]').waitFor({state:'attached'});
  assert.equal(await page.locator('input[type="file"]').count(), 1);
  checks++;
  const upload = page.locator('input[type="file"]');
  const first = {
    name: 'Reading one.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('A reading for class.\n<script>window.untrustedExecuted=true</script>'),
  };
  await upload.setInputFiles(first);
  const note = page.getByRole('textbox', { name: 'Write in your own words' });
  await note.waitFor();
  assert.equal(await page.evaluate(() => window.untrustedExecuted), undefined);
  checks++;
  await note.fill('My explanation of this reading.');
  await note.press('Tab');
  const download = page.getByRole('button', { name: 'Download notes', exact: true });
  await download.waitFor();
  const event = page.waitForEvent('download');
  await download.click();
  const file = await event;
  assert.match(await readFile(await file.path(), 'utf8'), /My explanation of this reading/);
  checks++;
  await upload.setInputFiles({
    name: 'Reading two.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('Another reading.'),
  });
  await page.getByTestId('stText').filter({ hasText: 'Reading two.txt' }).waitFor();
  assert.equal(await note.inputValue(), '');
  await note.fill('A separate note for reading two.');
  await note.press('Tab');
  await upload.setInputFiles(first);
  await page.getByTestId('stText').filter({ hasText: 'Reading one.txt' }).waitFor();
  assert.equal(await note.inputValue(), 'My explanation of this reading.');
  checks++;
  await upload.setInputFiles({
    name: 'Broken.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.from('Not a PDF'),
  });
  await page.getByText(/does not have a PDF header/).waitFor();
  checks++;
  const fixture = await context.newPage();
  await fixture.setContent('<h1>Reading for class</h1><p>Original PDF layout stays visible.</p>');
  const pdf = await fixture.pdf({ format: 'Letter' });
  await fixture.close();
  await upload.setInputFiles({
    name: 'Class reading.pdf',
    mimeType: 'application/pdf',
    buffer: pdf,
  });
  await page.getByTestId('stText').filter({ hasText: 'Class reading.pdf' }).waitFor();
  await page.locator('canvas').first().waitFor({ timeout: 30000 });
  checks++;
  const pdfCanvas = await page.locator('canvas').first().elementHandle();
  await note.fill('My notes beside the original PDF.');
  await note.press('Tab');
  await download.waitFor();
  assert.ok(await pdfCanvas.evaluate((canvas) => canvas.isConnected));
  checks++;
  await page.getByRole('heading', { name: 'Roger', exact: true }).scrollIntoViewIfNeeded();
  await page.screenshot({
    path: path.join(scratch.work, 'streamlit-reading-desktop.png'),
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForFunction(
    () =>
      document.querySelectorAll('.roger-brand').length === 1 &&
      !document.querySelector('[data-stale="true"]'),
  );
  await page.evaluate(
    () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
  );
  assert.equal(await page.getByRole('heading', { name: 'Roger', exact: true }).count(), 1);
  const buttonStyle = await download.evaluate((el) => ({
    background: getComputedStyle(el).backgroundColor,
    color: getComputedStyle(el).color,
  }));
  assert.ok(
    buttonStyle.background.startsWith('rgb('),
    `Download button needs an opaque background: ${JSON.stringify(buttonStyle)}`,
  );
  checks++;
  await page.screenshot({
    path: path.join(scratch.work, 'streamlit-reading-phone.png'),
    fullPage: true,
  });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2));
  checks++;
  const secondContext = await browser.newContext();
  const secondPage = await secondContext.newPage();
  await secondPage.goto(base);
  await secondPage.getByText('Reader', {exact:true}).click();
  await secondPage.getByText('Choose a reading to begin.', { exact: true }).waitFor();
  assert.equal(
    await secondPage.getByRole('button', { name: 'Download notes', exact: true }).count(),
    0,
  );
  checks++;
  await secondContext.close();
  assert.deepEqual(errors, []);
  checks++;
  const receipt = {
    checks,
    errors,
    workflow:
      'Streamlit upload, PDF view, separate notes, download, invalid input, phone layout, isolated session',
  };
  await writeFile(
    path.join(scratch.work, 'streamlit-workflow.json'),
    JSON.stringify(receipt, null, 2),
  );
  console.log(JSON.stringify(receipt));
} finally {
  await browser.close();
  await scratch.close();
}
