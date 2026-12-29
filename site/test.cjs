const { chromium } = require('playwright');
const { pathToFileURL } = require('node:url');
const { resolve } = require('node:path');
const assert = require('node:assert/strict');

async function test() {
  const url = pathToFileURL(resolve(process.argv[2] || __dirname, 'index.html'));
  const browser = await chromium.launch({ headless: true });
  try {
    for (const width of [360, 390, 768, 980, 1440]) {
      const page = await browser.newPage({ viewport: { width, height: 900 } });
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.goto(url.href);
      for (const language of ['vi', 'en']) {
        await page.locator('html[lang=' + language + ']').waitFor();
        const fields = await page.evaluate(async () => {
          await Promise.all([...document.images].map(image => image.decode()));
          const shot = document.querySelector('#shot');
          return {
            archive: document.querySelector('.cta').href,
            checksum: document.querySelector('small a').href,
            width: document.documentElement.scrollWidth,
            image: shot.naturalWidth,
            zoom: document.querySelector('#zoom').href === shot.src,
            guide: document.querySelector('#guide').href,
          };
        });
        const prefix = 'https://github.com/vietvanai/vietfetch/releases/download/v0.9.0-rc.2/';
        assert.equal(fields.archive, prefix + 'VietFetch-0.9.0-RC2-source.zip');
        assert.equal(fields.checksum, prefix + 'SHA256SUMS.txt');
        assert.equal(fields.width, width);
        assert.equal(fields.image, 1340);
        assert.equal(fields.zoom, true);
        assert.equal(fields.guide.endsWith('README.vi.md'), language === 'vi');
        if (language === 'vi') await page.getByRole('button', { name: 'English' }).click();
      }
      await page.getByRole('button', { name: 'Tiếng Việt' }).click();
      await page.locator('html[lang=vi]').waitFor();
      assert.deepEqual(errors, []);
      console.log('Passed VI / EN / VI at', width);
      await page.close();
    }
  } finally {
    await browser.close();
  }
}

test().catch(error => { console.error(error); process.exitCode = 1; });
