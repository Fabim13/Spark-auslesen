// Automatischer Oberflaechen-Test (Playwright): python make_mock.py ... && node ui_test.js
const { chromium } = require('playwright');
const { execFileSync } = require('child_process');
const path = require('path'), fs = require('fs'), os = require('os');
const OUT = process.env.UI_SHOTS || path.join(os.tmpdir(), 'ui-shots');
fs.mkdirSync(OUT, { recursive: true });
let fails = [];
const check = (c, m) => { if (!c) { fails.push(m); console.log('FEHLER:', m); } else console.log('ok:', m); };

(async () => {
  const b = await chromium.launch();
  for (const modus of ['einfach', 'experte']) for (const theme of ['dunkel', 'hell']) for (const width of [1180, 760]) {
    const tag = `${modus}-${theme}-${width}`;
    const file = path.join(os.tmpdir(), `mock-${tag}.html`);
    execFileSync('python', [path.join(__dirname, 'make_mock.py'), modus, theme, 'de', file], { stdio: 'pipe' });
    const pg = await b.newPage({ viewport: { width, height: 900 } });
    const errs = [];
    pg.on('pageerror', e => errs.push(String(e)));
    pg.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
    await pg.goto('file://' + file); await pg.waitForTimeout(500);
    check(await pg.evaluate(() => $('ov').classList.contains('on') && /Neue Version verfügbar/.test($('dlg').innerText) && /v1\.0\.40/.test($('dlg').innerText) && /Jetzt aktualisieren/.test($('dlg').innerText) && /Später/.test($('dlg').innerText)), `${tag}: Update-Fenster beim Start`);
    await pg.evaluate(() => dlgClose());
    check(await pg.evaluate(() => document.body.classList.contains('light')) === (theme === 'hell'), `${tag}: Theme`);
    check(await pg.evaluate(() => document.body.classList.contains('einfach')) === (modus === 'einfach'), `${tag}: Modus`);
    await pg.fill('#in', 'https://spark.lucko.me/abc'); await pg.click('#go'); await pg.waitForTimeout(700);
    check(await pg.locator('#out .verdict').count() >= 1, `${tag}: Urteil sichtbar`);
    check(await pg.locator('#out .k').count() >= 3, `${tag}: Kennzahlen`);
    check(await pg.locator('#out .fix').count() >= 1, `${tag}: Loesungen unter Befunden`);
    check(await pg.locator('#out .g').count() >= 3, `${tag}: Begriffserklaerungen`);
    if (modus === 'experte') {
      for (const t of ['prob', 'det', 'ueb']) { await pg.click(`.tabs button[data-t=${t}]`); check(await pg.locator(`.pane.on`).count() === 1, `${tag}: Tab ${t}`); }
    } else {
      check(await pg.locator('#out .pcard').count() >= 1, `${tag}: Einfach-Karten`);
    }
    await pg.screenshot({ path: path.join(OUT, `${tag}-ergebnis.png`) });
    for (const v of ['verlauf', 'konfigs', 'einstellungen', 'auswerten']) {
      await pg.evaluate(v => nav(v), v); await pg.waitForTimeout(500);
      check(await pg.locator(`#p-${v}.on`).count() === 1, `${tag}: Seite ${v}`);
      const over = await pg.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      check(over <= 1, `${tag}: ${v} ohne horizontalen Ueberlauf (${over}px)`);
      if (v === 'verlauf') check(await pg.locator('#charts svg').count() >= 3, `${tag}: Diagramme`);
      if (v === 'konfigs') check(await pg.locator('.kitem').count() >= 1, `${tag}: Config-Liste`);
      if (v !== 'auswerten') await pg.screenshot({ path: path.join(OUT, `${tag}-${v}.png`) });
    }
    for (const [v, fn] of [['wissen', 'leit()'], ['wissen', 'cfgall()'], ['verlauf', 'hist()'], ['wissen', "doku()"]]) {
      await pg.evaluate(v => nav(v), v); await pg.evaluate(f => eval(f), fn); await pg.waitForTimeout(500);
      check(await pg.locator('#out').count() === 1, `${tag}: genau ein Ausgabe-Block (${v})`);
      check(await pg.evaluate(() => { const o = document.getElementById('out'); return o.offsetHeight > 0 && o.innerText.length > 40 && !o.innerText.includes('Noch keine Auswertung'); }), `${tag}: ${fn} zeigt Inhalt auf Seite ${v}`);
    }
    check(await pg.evaluate(() => ['h1', '#out', '.k', 'summary', '.chip', 'nav button', 'aside small'].every(q => { const e = document.querySelector(q); return !e || getComputedStyle(e).userSelect === 'text'; })), `${tag}: Texte markierbar`);
    await pg.evaluate(() => nav('live')); await pg.waitForTimeout(600);
    check(await pg.locator('#lv-kpis .k').count() >= 4, `${tag}: Live-Kennzahlen`);
    check(await pg.locator('#lv-charts svg').count() >= 4, `${tag}: Live-Diagramme`);
    check(await pg.evaluate(() => { const t = [...document.querySelectorAll('#lv-charts svg')].map(s => [...s.querySelectorAll('text')].map(x => x.textContent)); const cpu = t[2] || []; return ['0', '25', '50', '75', '100'].every(v => cpu.includes(v)) && document.querySelectorAll('#lv-charts svg title').length > 20 && /jetzt .*Ø .*max/.test(document.getElementById('lv-charts').innerText); }), `${tag}: Live-Diagramme mit Zwischenwerten, Hover und Ø/max`);
    await pg.locator('#lv-ag div[style*="grid"]').filter({ hasText: 'item' }).first().hover(); await pg.waitForTimeout(150);
    check(await pg.evaluate(() => { const t = [...document.querySelectorAll('body > div')].find(d => d.style.zIndex === '99'); return !!t && t.style.display === 'block' && /Bruchstein/.test(t.innerText) && /Verrottetes Fleisch/.test(t.innerText) && /cobblestone/.test(t.innerText) && /world · X 8 · Z 8 \(Chunk-Mitte\)/.test(t.innerText); }), `${tag}: Hover bei Entity-Typ zeigt Items und Orte`);
    await pg.locator('#lv-last div[style*="grid"]').filter({ hasText: 'GravesX' }).first().hover(); await pg.waitForTimeout(150);
    check(await pg.evaluate(() => { const t = [...document.querySelectorAll('body > div')].find(d => d.style.zIndex === '99'); return !!t && t.style.display === 'block' && /GravesX/.test(t.innerText) && /Tick-Zeit/.test(t.innerText); }), `${tag}: Hover bei Plugin zeigt Anteil an Tick-Zeit`);
    await pg.locator('#lv-kpis .k').nth(1).hover(); await pg.waitForTimeout(150);
    check(await pg.evaluate(() => { const t = [...document.querySelectorAll('body > div')].find(d => d.style.zIndex === '99'); return !!t && t.style.display === 'block' && t.innerText.length > 20; }), `${tag}: Hover bei Kennzahl`);
    await pg.mouse.move(2, 2);
    check(await pg.locator('#lv-agver').innerText().then(x => /Neuere Plugin-Version verfügbar: v1\.0\.100/.test(x) && /installiert: v1\.0\.99/.test(x) && /Download-Link/.test(x)), `${tag}: Plugin-Versionsvergleich zeigt neuere Version`);
    await pg.evaluate(() => liveTb(false)); await pg.waitForTimeout(200);
    check(await pg.evaluate(() => /Tagesbericht/.test($('dlg').innerText) && /niedrigste 15\.0/.test($('dlg').innerText) && !!$('lv_tb') && $('lv_tbh').options.length === 24), `${tag}: Tagesbericht-Anzeige und Einstellung`);
    await pg.evaluate(() => dlgClose());
    check(await pg.locator('#lv-ag').innerText().then(x => /Spieler und Ping \(3 online · 1 über 200 ms · 1 zwischen 100 und 200 ms\)/.test(x) && /Notch · 310 ms/.test(x) && /Langsamste Ticks \(ab 100 ms, insgesamt 3/.test(x) && /340 ms/.test(x) && /GravesX/.test(x)), `${tag}: Spieler/Ping und langsamste Ticks`);
    await pg.locator('#lv-ag div[style*="grid"]').filter({ hasText: '340' }).first().hover(); await pg.waitForTimeout(150);
    check(await pg.evaluate(() => { const t = [...document.querySelectorAll('body > div')].find(d => d.style.zIndex === '99'); return !!t && t.style.display === 'block' && /Einstieg: GravesX: Listener\.onMove/.test(t.innerText) && /Level\.tick/.test(t.innerText) && /Plugins in diesem Tick/.test(t.innerText); }), `${tag}: Hover bei langsamem Tick zeigt Verursacher`);
    check(await pg.locator('#lv-ag details.chunklist').count() === 1 && await pg.locator('#lv-ag details.chunklist').evaluate(d => !d.open && /zusammen/.test(d.querySelector('summary').innerText) && /Last \(geschätzt\)/.test(d.querySelector('summary').innerText)), `${tag}: Chunk-Liste als Dropdown (zugeklappt, mit Last in der Zeile)`);
    check(await pg.locator('#lv-ag').innerText().then(x => /Zombie · 12\.0 % Last/.test(x) && /Verrottetes Fleisch|Bruchstein|Item|Gegenstand/.test(x) || /Zombie · 12\.0 % Last/.test(x)), `${tag}: gemessene Last pro Entity-Typ`);
    await pg.locator('#lv-ag details.chunklist summary').click();
    await pg.locator('#lv-ag div[style*="grid"]').filter({ hasText: 'X 172' }).first().hover(); await pg.waitForTimeout(150);
    check(await pg.locator('#lv-ag').innerText().then(x => /world · X 172 · Y 64 · Z 330/.test(x) && /world_nether · X 8 · Z -8 \(Chunk-Mitte\)/.test(x) && !/world 160 320/.test(x)) && await pg.evaluate(() => { const t = [...document.querySelectorAll('body > div')].find(d => d.style.zIndex === '99'); return !!t && /X 160 bis 175, Z 320 bis 335/.test(t.innerText) && /Y 60 bis 70/.test(t.innerText) && /\/execute in minecraft:overworld run tp @s 172 64 330/.test(t.innerText); }), `${tag}: Chunks mit Block-Koordinaten und Teleport-Befehl`);
    await pg.evaluate(() => { window.__cp = null; window.copyText = t => { window.__cp = t; }; });
    await pg.locator('#lv-ag details.chunklist button').click();
    check(await pg.evaluate(() => /^1\. world · X 172 · Y 64 · Z 330 · 90 Entities|^1\. world · X 172 · Y 64 · Z 330 · 70 Entities/.test(window.__cp || '') && /Last ≈ [\d.]+ % \(geschätzt\)/.test(window.__cp) && /\n2\. world_nether/.test(window.__cp) && /execute in minecraft:overworld run tp @s 172 64 330/.test(window.__cp)), `${tag}: Alle kopieren liefert Liste mit Koordinaten, Last und Befehl`);
    check(await pg.locator('#lv-ag').innerText().then(x => /Spieler online und ihre geschätzte Last \(ms pro Tick/.test(x) && /1 Spieler online · zusammen ≈ 3\.1 ms pro Tick/.test(x) && /Alex · 1 Enderperle · ≈ 3\.1 ms pro Tick/.test(x) && /Notch \(offline\)/.test(x) && /Keinem Spieler zuordenbar/.test(x)), `${tag}: Last pro Spieler (mit Enderperlen und Offline-Besitzer)`);
    await pg.evaluate(() => { window.__cp = null; window.copyText = t => { window.__cp = t; }; });
    await pg.locator('#lv-ag button', { hasText: 'Alle kopieren' }).last().click();
    check(await pg.evaluate(() => /^1\. Alex · ≈ 3\.1 ms pro Tick \(≈ 6\.2 % der Server-Zeit, geschätzt\) · 340 Entities · Zombie 200/.test(window.__cp || '') && /tp @s 500 70 -300/.test(window.__cp) && /Notch \(offline\)/.test(window.__cp)), `${tag}: Spielerliste Alle kopieren`);
    await pg.mouse.move(2, 2);
    await pg.evaluate(() => nav('chunks')); await pg.waitForFunction(() => document.querySelectorAll('#ck-liste button').length === 2, null, { timeout: 5000 });
    check(await pg.locator('#n-chunks').textContent().then(x => /Chunks auswerten/.test(x)) && await pg.locator('#ck-liste button').count() === 2, `${tag}: Menüpunkt Chunks auswerten zeigt alle Spieler mit Claims`);
    await pg.fill('#ck-q', 'ale'); await pg.waitForTimeout(100);
    check(await pg.locator('#ck-liste button').count() === 1 && await pg.locator('#ck-liste button').innerText().then(x => /Alex · 12 Chunks/.test(x)), `${tag}: Spielersuche filtert nach Namen`);
    await pg.locator('#ck-liste button').click();
    await pg.waitForFunction(() => /0 von 12 geladen/.test($('ck-gebiet').innerText), null, { timeout: 5000 });
    check(await pg.evaluate(() => !window.__geladen) && await pg.locator('#ck-gebiet button', { hasText: 'Stopp' }).isDisabled() && await pg.locator('#ck-gebiet button', { hasText: 'Nächste' }).count() === 0, `${tag}: Nach Spielerwahl wird nichts geladen, nur Start/Stopp`);
    await pg.locator('#ck-gebiet button', { hasText: 'Start' }).click();
    await pg.waitForFunction(() => /12 von 12 geladen/.test($('ck-gebiet').innerText) && /Fertig: alle 12/.test($('ck-gebiet').innerText), null, { timeout: 10000 });
    check(await pg.evaluate(() => (window.__geladen || []).length === 12 && window.__schuebe === 3), `${tag}: Start lädt alle Chunks des Spielers in Schüben (5+5+2)`);
    check(await pg.locator('#ck-gebiet details').first().evaluate(d => d.open && /Aufschlüsselung/.test(d.innerText) && /Entities: \d+/.test(d.innerText) && /Zombie: \d+/.test(d.innerText) && /Trichter: \d+/.test(d.innerText) && /Block-Entities: \d+/.test(d.innerText) && /Truhen, Öfen/.test(d.innerText)), `${tag}: Aufschlüsselung Entities/Trichter/Block-Entities mit Erklärung und Typen`);
    await pg.evaluate(() => { window.__cp = null; window.copyText = t => { window.__cp = t; }; });
    await pg.locator('#ck-gebiet button', { hasText: 'Als Markdown kopieren' }).click();
    check(await pg.evaluate(() => /^## Auswertung Alex \(12 von 12 Chunks/.test(window.__cp || '') && /\n- \*\*Entities:\*\* \d+\n  - Zombie: \d+/.test(window.__cp) && /- \*\*Trichter:\*\* \d+/.test(window.__cp) && /- \*\*Block-Entities:\*\* \d+/.test(window.__cp)), `${tag}: Aufschlüsselung als Markdown kopieren`);
    check(await pg.locator('#ck-gebiet').innerText().then(x => /Auslastung des Gebiets/.test(x) && /Letzte Messung vor 42 s/.test(x) && /Farm/.test(x) && /Nach Zone: Basis \(8 Chunks/.test(x)), `${tag}: Gebiet zeigt Auslastung und Zonen-Summe`);
    await pg.evaluate(() => { window.__cp = null; window.copyText = t => { window.__cp = t; }; });
    await pg.locator('#ck-gebiet button', { hasText: 'Geladene kopieren' }).click();
    check(await pg.evaluate(() => (window.__cp || '').split('\n').length === 12 && /execute in minecraft:overworld run tp @s/.test(window.__cp)), `${tag}: Geladene Chunks kopieren`);
    await pg.evaluate(() => nav('live')); await pg.waitForTimeout(200);
    check(await pg.locator('#lv-ev .it').count() >= 2, `${tag}: Live-Ereignisse`);
    check(await pg.locator('#alarm.on').count() === 1, `${tag}: Live-Alarm-Banner`);
    check(await pg.locator('#lv-last').innerText().then(x => /GravesX/.test(x) && /Entities/.test(x)), `${tag}: Last-Analyse zeigt Verbraucher`);
    check(await pg.locator('#lv-ag').innerText().then(x => /Entities nach Typ/.test(x) && /Zombie/.test(x) && /900 Chunks/.test(x) && /Eigener Aufwand/.test(x)) && await pg.locator('#lv-agtag').innerText().then(x => /v1\.0\.99/.test(x)), `${tag}: Plugin-Daten (Hotspots, Welten)`);
    check(await pg.locator('#lv-dcharts svg').count() >= 3, `${tag}: Dauerkurve Diagramme`);
    check(await pg.locator('#lv-dauff .it').count() >= 1, `${tag}: Auffaelligste Minuten`);
    check(await pg.locator('#lv-bc').innerText().then(x => /Chat-Meldungen/.test(x) && /Startparameter kopieren/.test(x)), `${tag}: Anleitung Chat-Meldungen`);
    await pg.evaluate(() => nav('wissen')); await pg.fill('#lf_ziel', '25'); await pg.click('text=Konfig auslesen'); await pg.waitForTimeout(500);
    check(await pg.locator('#out .pcard').count() >= 3, `${tag}: Leitfaden zeigt Aenderungen`);
    check(await pg.locator('#out .pcard .fix .o').first().innerText().then(x => /Wo:.*(Zeile|Abschnitt)/.test(x)), `${tag}: Leitfaden nennt genaue Stelle`);
    await pg.fill('#lf_ziel', '99'); await pg.evaluate(() => leitCfg()); await pg.waitForTimeout(300);
    check(await pg.locator('#out .KRITISCH').count() >= 1, `${tag}: Leitfaden meldet ungueltige Spielerzahl`);
    await pg.evaluate(() => nav('auswerten')); await pg.evaluate(() => serieDlg()); await pg.waitForTimeout(300);
    check(await pg.locator('#sn').count() === 1 && await pg.locator('#sm').count() === 1, `${tag}: Messreihe-Dialog`);
    await pg.evaluate(() => serieStart()); await pg.waitForTimeout(500);
    check((await pg.locator('#dlg').innerText()).includes('Profil 2 von 5'), `${tag}: Messreihe-Fortschritt`);
    await pg.evaluate(() => { clearInterval(serieT); dlgClose(); });
    check(errs.length === 0, `${tag}: keine JS-Fehler ${errs.join(' | ')}`);
    await pg.close();
  }
  // Englisch
  const file = path.join(os.tmpdir(), 'mock-en.html');
  execFileSync('python', [path.join(__dirname, 'make_mock.py'), 'experte', 'dunkel', 'en', file], { stdio: 'pipe' });
  const pg = await b.newPage({ viewport: { width: 1180, height: 900 } });
  await pg.goto('file://' + file); await pg.waitForTimeout(600); await pg.evaluate(() => dlgClose());
  check((await pg.locator('#n-auswerten').innerText()).includes('Analyze'), 'Englische Oberflaeche');
  await b.close();
  if (fails.length) { console.log(`\n${fails.length} Fehler`); process.exit(1); }
  console.log('\nUI-TEST OK');
})();
