// Offline smoke test and optional previews. Use only the public, capture-free HTML.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");

const html = path.resolve(__dirname, "../docs/painel-agente.html");
const sections = {
  trace: "Projeto", scores: "Placar", map: "Arquitetura",
  plan: "Ablacao", book: "Tecnicas", explore: "Exploracao",
};
const topics = ["protocol", "review", "descriptions", "values", "relations", "compiler", "transfer", "investigation", "reconstruction", "diagnosis", "protected", "transfer"];
async function verify(browser, width) {
  const page = await browser.newPage({ viewport: {width, height: 950} });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.setDefaultTimeout(4000);
  await page.goto(pathToFileURL(html).href);
  const nav = async key => {
    const tab = page.locator('nav a[href="#' + key + '"]');
    await tab.click();
    await page.waitForSelector('nav a[aria-current][href="#' + key + '"]');
  };
  const preview = async label => {
    if (width === 1400 && process.argv[2]) {
      await page.screenshot({ path: path.join(process.argv[2], "Painel - " + label + ".png"), fullPage: true });
    }
  };
  for (const [key, label] of Object.entries(sections)) {
    await nav(key);
    assert.equal(await page.evaluate(() => document.body.scrollWidth), width, key);
    assert.doesNotMatch(await page.locator("#view").innerText(), /NaN|undefined/);
    assert.deepEqual(errors, []);
    await preview(label);
  }
  await nav("trace");
  assert.ok(await page.locator(".reports table").count() >= 3);
  assert.match(await page.locator(".reports").innerText(), /Abstenção calibrada/);
  assert.equal(await page.locator(".milestone").count(), topics.length);
  await page.getByRole("button", {name:"Ver seleção", exact:true}).click();
  await page.waitForSelector(".scores.selection");
  assert.equal(await page.locator(".scores.selection tbody tr").count(), 6);
  assert.equal(await page.evaluate(() => document.body.scrollWidth), width);
  assert.match(await page.locator(".scores.selection").innerText(), /725\/1204/);
  assert.match(await page.locator(".scores.selection").innerText(), /463\/588/);
  assert.doesNotMatch(await page.locator("#view").innerText(), /NaN|undefined/);
  await preview("Selecao");
  await page.getByRole("button", {name:"Integral", exact:true}).click();
  await nav("scores");
  assert.equal(await page.locator(".scores tbody tr").count(), 6);
  assert.match(await page.locator(".scores").innerText(), /772\/1198/);
  await page.getByRole("button", {name:"Amostra", exact:true}).click();
  assert.match(await page.locator(".scores").innerText(), /26\/33/);
  await page.getByRole("button", {name:"Integral", exact:true}).click();
  assert.match(await page.locator(".scores").innerText(), /466\/588/);
  await nav("explore");
  assert.equal(await page.locator(".historical tbody tr").count(), 9);
  for (const [i, id] of ["chess","reforce","consensus"].entries()) {
    await page.locator(".milestone").nth(i).click();
    await page.waitForSelector('[data-topic="' + id + '"][aria-pressed="true"]');
    await nav("explore");
  }
  for (const [i, id] of topics.entries()) {
    await nav("trace");
    await page.locator(".milestone").nth(i).click();
    await page.locator("#decision button").filter({hasText:"Técnica"}).click();
    await page.waitForSelector('[data-topic="' + id + '"][aria-pressed="true"]');
    assert.equal(await page.evaluate(i => stages[i].rq === reading[stages[i].technique][7], i), true);
  }
  await nav("trace");
  assert.match(await page.locator("#view").innerText(), /selected-v1/);
  const diagnostic = page.locator(".reports .panel").filter({hasText:"Detecção de erros compartilhados · fase A"});
  assert.equal(await diagnostic.locator("tr").count(), 7);
  assert.match(await diagnostic.innerText(), /27\/97/);
  await page.getByText("Valores e saída", {exact:true}).first().click();
  await page.waitForSelector("dialog[open]");
  const values = await page.locator("dialog[open]").innerText();
  assert.match(values, /Decisão integral · retirar os candidatos/i);
  assert.match(values, /Amostra de desenvolvimento/i);
  await preview("Valores");
  await page.keyboard.press("Escape");
  await page.getByText("Decisão do catálogo").click();
  await page.getByText("Abrir placar").click();
  await page.waitForSelector(".scores");
  await nav("map");
  for (const mode of [0,1,0]) {
    await page.locator(".segment button").nth(mode).click();
    assert.equal(await page.locator(".node").count(), 8+mode);
    assert.equal(await page.locator(".node.active").getAttribute("data-step"), mode ? "6" : "5");
    await page.locator(".node").last().click();
    assert.match(await page.locator("#info").innerText(), /Entregar resposta/);
  }
  await page.getByText(/pares pendentes/).click();
  await page.waitForSelector("#matrixBody");
  assert.equal(await page.locator("[data-db]").count(), await page.evaluate(()=>missing));
  await page.getByText("Próximos controles").click();
  assert.equal(await page.locator("#matrixBody .item").count(), 6);
  assert.deepEqual(errors, []);
  await page.close();
}
(async () => {
  assert.ok(fs.readFileSync(html,"utf8").includes("const capture=null;"));
  const browser = await chromium.launch({channel: process.env.CHROME_CHANNEL || undefined});
  try {
    for (const width of [1400, 1024, 768, 390, 320]) await verify(browser, width);
    console.log("Six views, selection results and twelve stage links verified across five widths.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
