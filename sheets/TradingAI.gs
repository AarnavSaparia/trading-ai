/**
 * Trading AI - Google Sheet for the Rs 50,000 paper-trading account.
 *
 * Raw data (trades, daily account value, latest picks) is copied from the GitHub repository
 * into the *_Raw tabs. EVERY figure on the other tabs is a sheet formula - nothing is typed.
 *
 * Menu "Trading AI":
 *   1. Build / rebuild the sheet  - creates all tabs, formulas, formatting and charts
 *   2. Set GitHub token           - paste a read-only GitHub token (stored privately in this script)
 *   3. Sync now                   - pull the latest data from GitHub
 *   4. Turn on daily sync         - syncs every evening at about 6-7 pm IST
 *   Data source (Settings tab)    - "Live" paper account, or "Backtest" (2018-2026 realistic account)
 */

var REPO = 'AarnavSaparia/trading-ai';
var ROWS = 5000;                     // formula rows prepared for trades
var HROWS = 120;                     // holding rows
var DROWS = 2500;                    // daily rows
var C = {navy: '#1f3864', blue: '#2f5597', light: '#dde5f2', grey: '#f3f3f3', green: '#e2f0d9', red: '#fbe5e5'};

function onOpen() {
  SpreadsheetApp.getUi().createMenu('Trading AI')
    .addItem('1. Build / rebuild the sheet', 'buildAll')
    .addItem('2. Set GitHub token', 'setToken')
    .addItem('3. Sync now', 'syncNow')
    .addItem('4. Turn on daily sync', 'installDailySync')
    .addToUi();
}

/* ------------------------------------------------------------------ data sync */

function setToken() {
  var ui = SpreadsheetApp.getUi();
  var r = ui.prompt('GitHub token', 'Paste a fine-grained GitHub token with READ-ONLY "Contents" access to ' + REPO +
                    '.\nIt is stored privately in this script and never shown in the sheet.', ui.ButtonSet.OK_CANCEL);
  if (r.getSelectedButton() == ui.Button.OK && r.getResponseText().trim()) {
    PropertiesService.getScriptProperties().setProperty('GITHUB_TOKEN', r.getResponseText().trim());
    ui.alert('Saved. Now use Trading AI > Sync now.');
  }
}

function fetchCsv_(path) {
  var token = PropertiesService.getScriptProperties().getProperty('GITHUB_TOKEN');
  var headers = {'Accept': 'application/vnd.github.raw'};
  if (token) headers['Authorization'] = 'Bearer ' + token;
  var res = UrlFetchApp.fetch('https://api.github.com/repos/' + REPO + '/contents/' + path,
                              {headers: headers, muteHttpExceptions: true});
  if (res.getResponseCode() == 404) return null;
  if (res.getResponseCode() != 200) throw new Error('GitHub said ' + res.getResponseCode() + ' for ' + path +
                                                    (token ? '' : ' (no token set: use Trading AI > Set GitHub token)'));
  return Utilities.parseCsv(res.getContentText());
}

function toTyped_(rows) {           // dates -> Date, numbers -> Number
  return rows.map(function (r) {
    return r.map(function (v) {
      if (/^\d{4}-\d{2}-\d{2}$/.test(v)) { var p = v.split('-'); return new Date(+p[0], +p[1] - 1, +p[2]); }
      if (v !== '' && !isNaN(Number(v))) return Number(v);
      return v;
    });
  });
}

function writeRaw_(name, rows, header) {
  var sh = SpreadsheetApp.getActive().getSheetByName(name);
  sh.clearContents();
  sh.getRange(1, 1, 1, header.length).setValues([header]);
  if (rows && rows.length > 1) {
    var body = toTyped_(rows.slice(1)).map(function (r) { while (r.length < header.length) r.push(''); return r.slice(0, header.length); });
    sh.getRange(2, 1, body.length, header.length).setValues(body);
  }
}

function syncNow() {
  var ss = SpreadsheetApp.getActive();
  var src = String(ss.getRangeByName('DataSource').getValue()).toLowerCase();
  var live = src.indexOf('back') < 0;
  var trades = fetchCsv_(live ? 'live/trades.csv' : 'reports/phase1_real_trades.csv');
  var value = fetchCsv_(live ? 'live/value.csv' : 'reports/phase1_real_curve.csv');
  writeRaw_('Trades_Raw', trades, ['date', 'ticker', 'side', 'shares', 'price']);
  writeRaw_('Value_Raw', value, ['date', 'account_value_rs', 'nifty_same_money_rs']);
  if (live) {
    writeRaw_('Holdings_Raw', fetchCsv_('live/holdings.csv'), ['ticker', 'shares', 'last_price', 'value_rs']);
    writeRaw_('Account_Raw', fetchCsv_('live/account.csv'), ['key', 'value']);
    writeRaw_('Picks_Raw', fetchCsv_('live/picks.csv'), ['rank', 'ticker', 'score']);
  } else {
    writeRaw_('Holdings_Raw', null, ['ticker', 'shares', 'last_price', 'value_rs']);
    var t = trades && trades.length > 1 ? trades[1][0] : '';
    writeRaw_('Account_Raw', [['key', 'value'], ['capital', 50000], ['start_date', t], ['tax_paid', 0]], ['key', 'value']);
    writeRaw_('Picks_Raw', null, ['rank', 'ticker', 'score']);
  }
  ss.getRangeByName('LastSync').setValue(new Date());
  SpreadsheetApp.flush();
}

function installDailySync() {
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() == 'syncNow') ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('syncNow').timeBased().everyDays(1).atHour(18).nearMinute(45).inTimezone('Asia/Kolkata').create();
  SpreadsheetApp.getUi().alert('Daily sync is on (about 6:45 pm IST, after the GitHub job at 5:10 pm).');
}

/* ------------------------------------------------------------------ build */

function sheet_(name, index) {
  var ss = SpreadsheetApp.getActive();
  var sh = ss.getSheetByName(name);
  if (sh) { var flt = sh.getFilter(); if (flt) flt.remove(); sh.clear(); sh.getCharts().forEach(function (c) { sh.removeChart(c); }); sh.clearConditionalFormatRules(); }
  else sh = ss.insertSheet(name, index);
  return sh;
}

function header_(sh, row, labels) {
  sh.getRange(row, 1, 1, labels.length).setValues([labels]).setFontWeight('bold').setFontColor('white')
    .setBackground(C.blue).setWrap(true).setVerticalAlignment('middle');
}

function title_(sh, text, sub) {
  sh.getRange('A1').setValue(text).setFontSize(16).setFontWeight('bold').setFontColor(C.navy);
  if (sub) sh.getRange('A2').setValue(sub).setFontColor('#666666').setFontStyle('italic');
}

function fillDown_(sh, row, col, formulas, n) {   // formulas: array of R1C1-free A1 templates using {r}
  var out = [];
  for (var i = 0; i < n; i++) {
    var r = row + i;
    out.push(formulas.map(function (f) { return af_(f.replace(/\{r\}/g, r).replace(/\{p\}/g, r - 1)); }));
  }
  sh.getRange(row, col, n, formulas.length).setFormulas(out);
}

function pnlColours_(sh, a1) {
  var rng = sh.getRange(a1);
  var rules = sh.getConditionalFormatRules();
  rules.push(SpreadsheetApp.newConditionalFormatRule().whenNumberGreaterThan(0).setFontColor('#1e7b34').setRanges([rng]).build());
  rules.push(SpreadsheetApp.newConditionalFormatRule().whenNumberLessThan(0).setFontColor('#c00000').setRanges([rng]).build());
  sh.setConditionalFormatRules(rules);
}

// Google Sheets needs ARRAYFORMULA for array maths inside LOOKUP / SUMIF (Excel does not)
function af_(f) { return /LOOKUP\(2,1\/|LET\(/.test(f) ? '=ARRAYFORMULA(' + f.substring(1) + ')' : f; }

var RS = '[$₹]#,##,##0.00;[Red]-[$₹]#,##,##0.00';
var RS0 = '[$₹]#,##,##0;[Red]-[$₹]#,##,##0';
var PCT = '0.00%;[Red]-0.00%';

function buildAll() {
  var ss = SpreadsheetApp.getActive();
  ss.setSpreadsheetTimeZone('Asia/Kolkata');
  ss.setSpreadsheetLocale('en_IN');

  // raw tabs (filled by Sync)
  ['Trades_Raw', 'Value_Raw', 'Holdings_Raw', 'Account_Raw', 'Picks_Raw'].forEach(function (n) {
    if (!ss.getSheetByName(n)) ss.insertSheet(n);
  });

  if (!ss.getSheetByName('Overview')) ss.insertSheet('Overview', 0);   // other tabs refer to it
  buildSettings_();
  buildTrades_();
  buildHoldings_();
  buildDaily_();
  buildMaster_();
  buildShare_();
  buildOverview_();
  addLearningBox();

  // order, hide raw tabs, remove the default empty sheet
  var order = ['Overview', 'Holdings', 'Trade History', 'Share Lookup', 'Master Report', 'Daily Performance', 'Settings',
               'Trades_Raw', 'Value_Raw', 'Holdings_Raw', 'Account_Raw', 'Picks_Raw'];
  order.forEach(function (n, i) { var s = ss.getSheetByName(n); ss.setActiveSheet(s); ss.moveActiveSheet(i + 1); });
  ['Trades_Raw', 'Value_Raw', 'Holdings_Raw', 'Account_Raw', 'Picks_Raw'].forEach(function (n) { ss.getSheetByName(n).hideSheet(); });
  var def = ss.getSheetByName('Sheet1'); if (def && ss.getSheets().length > 1) ss.deleteSheet(def);
  ss.setActiveSheet(ss.getSheetByName('Overview'));
  try { syncNow(); } catch (e) { SpreadsheetApp.getUi().alert('Sheet built. Data sync needs a token: Trading AI > Set GitHub token.\n\n' + e.message); }
}

function buildSettings_() {
  var sh = sheet_('Settings');
  var ss = SpreadsheetApp.getActive();
  title_(sh, 'Settings', 'Values below come from the GitHub account files; only "Data source" is a choice.');
  header_(sh, 4, ['Setting', 'Value', 'Note']);
  sh.getRange('A5:C11').setValues([
    ['Starting capital', '', 'From the account file'],
    ['Cost per buy / sell', '', '0.20% = brokerage, STT, stamp, GST, slippage'],
    ['Start date', '', 'First day of the account'],
    ['Tax set aside', '', '20% short-term gains tax, worked out yearly by the simulator'],
    ['Data source', 'Live', 'Live = paper account since Dec 2026; Backtest = 2018-2026 realistic account'],
    ['Last sync', '', 'Written by Sync'],
    ['Repository', REPO, '']]);
  sh.getRange('B5').setFormula('=IFERROR(VALUE(VLOOKUP("capital",Account_Raw!A:B,2,0)),50000)');
  sh.getRange('B6').setFormula('=IFERROR(VALUE(VLOOKUP("cost_per_side",Account_Raw!A:B,2,0)),0.002)');
  sh.getRange('B7').setFormula('=IFERROR(VLOOKUP("start_date",Account_Raw!A:B,2,0)+0,IFERROR(MIN(FILTER(Trades_Raw!A2:A,Trades_Raw!A2:A<>"")),TODAY()))');
  sh.getRange('B8').setFormula('=IFERROR(VALUE(VLOOKUP("tax_paid",Account_Raw!A:B,2,0)),0)');
  sh.getRange('B9').setDataValidation(SpreadsheetApp.newDataValidation().requireValueInList(['Live', 'Backtest'], true).build())
    .setBackground('#fff2cc');
  sh.getRange('B5').setNumberFormat(RS0); sh.getRange('B6').setNumberFormat('0.00%');
  sh.getRange('B7').setNumberFormat('dd-mmm-yyyy'); sh.getRange('B8').setNumberFormat(RS);
  sh.getRange('B10').setNumberFormat('dd-mmm-yyyy hh:mm');
  [['Capital', 'B5'], ['CostRate', 'B6'], ['StartDate', 'B7'], ['TaxPaid', 'B8'], ['DataSource', 'B9'], ['LastSync', 'B10']]
    .forEach(function (n) { ss.setNamedRange(n[0], sh.getRange(n[1])); });
  sh.setColumnWidth(1, 190); sh.setColumnWidth(2, 170); sh.setColumnWidth(3, 470);
}

function buildTrades_() {
  var sh = sheet_('Trade History');
  title_(sh, 'Trade History', 'Every buy and sell, with average-cost basis and realised profit worked out by formulas.');
  var H = ['Date', 'Ticker', 'Google Finance code', 'Side', 'Shares', 'Price', 'Trade value', 'Charges',
           'Cash in / (out)', 'Signed shares', 'Shares held after', 'Avg cost before', 'Shares held before',
           'Avg cost after', 'Realised P&L (before charges)', 'Return on shares sold'];
  header_(sh, 4, H);
  var r0 = 5, last = r0 + ROWS - 1;
  var f = [
    '=IF(Trades_Raw!A{q}="","",Trades_Raw!A{q})',
    '=IF(A{r}="","",Trades_Raw!B{q})',
    '=IF(B{r}="","",IF(RIGHT(B{r},3)=".NS","NSE:","BOM:")&LEFT(B{r},LEN(B{r})-3))',
    '=IF(A{r}="","",IF(LEFT(Trades_Raw!C{q},4)="SELL","SELL","BUY"))',
    '=IF(A{r}="","",Trades_Raw!D{q})',
    '=IF(A{r}="","",Trades_Raw!E{q})',
    '=IF(A{r}="","",E{r}*F{r})',
    '=IF(A{r}="","",G{r}*CostRate)',
    '=IF(A{r}="","",IF(D{r}="BUY",-(G{r}+H{r}),G{r}-H{r}))',
    '=IF(A{r}="","",IF(D{r}="BUY",E{r},-E{r}))',
    '=IF(A{r}="","",SUMIFS(J$' + r0 + ':J{r},B$' + r0 + ':B{r},B{r}))',
    '=IF(A{r}="","",IF(ROW()=' + r0 + ',0,IFERROR(LOOKUP(2,1/(B$' + (r0 - 1) + ':B{p}=B{r}),N$' + (r0 - 1) + ':N{p}),0)))',
    '=IF(A{r}="","",K{r}-J{r})',
    '=IF(A{r}="","",IF(D{r}="BUY",(M{r}*L{r}+G{r})/K{r},IF(K{r}<=0,0,L{r})))',
    '=IF(A{r}="","",IF(D{r}="SELL",E{r}*(F{r}-L{r}),0))',
    '=IF(A{r}="","",IF(AND(D{r}="SELL",L{r}>0),F{r}/L{r}-1,""))'];
  var out = [];
  for (var i = 0; i < ROWS; i++) {
    var r = r0 + i, q = 2 + i;
    out.push(f.map(function (x) { return af_(x.replace(/\{r\}/g, r).replace(/\{p\}/g, r - 1).replace(/\{q\}/g, q)); }));
  }
  sh.getRange(r0, 1, ROWS, f.length).setFormulas(out);
  sh.getRange('A5:A' + last).setNumberFormat('dd-mmm-yyyy');
  sh.getRange('E5:E' + last).setNumberFormat('#,##0');
  ['F', 'G', 'H', 'I', 'L', 'N', 'O'].forEach(function (c) { sh.getRange(c + '5:' + c + last).setNumberFormat(RS); });
  sh.getRange('J5:K' + last).setNumberFormat('#,##0'); sh.getRange('M5:M' + last).setNumberFormat('#,##0');
  sh.getRange('P5:P' + last).setNumberFormat(PCT);
  pnlColours_(sh, 'O5:P' + last); pnlColours_(sh, 'I5:I' + last);
  var rules = sh.getConditionalFormatRules();
  rules.push(SpreadsheetApp.newConditionalFormatRule().whenFormulaSatisfied('=$D5="BUY"').setBackground('#eef6ea')
    .setRanges([sh.getRange('D5:D' + last)]).build());
  rules.push(SpreadsheetApp.newConditionalFormatRule().whenFormulaSatisfied('=$D5="SELL"').setBackground('#fbeaea')
    .setRanges([sh.getRange('D5:D' + last)]).build());
  sh.setConditionalFormatRules(rules);
  sh.setFrozenRows(4); sh.setFrozenColumns(2);
  sh.setRowHeight(4, 42); sh.setColumnWidths(1, 16, 110); sh.setColumnWidth(3, 130);
  sh.getRange('J4:N4').setBackground('#8497b0');   // helper columns in a lighter colour
  sh.getRange('A4:P' + last).createFilter();
}

function buildHoldings_() {
  var sh = sheet_('Holdings');
  title_(sh, 'Current Holdings', 'Live prices from Google Finance (15-20 min delay); falls back to the last close if a share is not found.');
  header_(sh, 4, ['Ticker', 'Shares', 'Avg cost', 'Invested', 'Live price', 'Market value', 'Unrealised P&L',
                  'Unrealised %', 'Weight', "Today's change", 'First bought', 'Days held', 'Price trend (3 months)']);
  var TH = "'Trade History'";
  sh.getRange('A5').setFormula(af_('=IFERROR(LET(t,UNIQUE(FILTER(' + TH + '!B5:B,' + TH + '!B5:B<>"")),q,SUMIF(' + TH +
    '!B5:B,t,' + TH + '!J5:J),SORT(FILTER(t,q>0))),"")'));
  var last = 4 + HROWS;
  var f = [
    '=IF(A{r}="","",SUMIF(' + TH + '!B$5:B,A{r},' + TH + '!J$5:J))',
    '=IF(A{r}="","",LOOKUP(2,1/(' + TH + '!B$5:B$' + (4 + ROWS) + '=A{r}),' + TH + '!N$5:N$' + (4 + ROWS) + '))',
    '=IF(A{r}="","",B{r}*C{r})',
    '=IF(A{r}="","",IFERROR(GOOGLEFINANCE(IF(RIGHT(A{r},3)=".NS","NSE:","BOM:")&LEFT(A{r},LEN(A{r})-3),"price"),IFERROR(VLOOKUP(A{r},Holdings_Raw!A:C,3,0),C{r})))',
    '=IF(A{r}="","",B{r}*E{r})',
    '=IF(A{r}="","",F{r}-D{r})',
    '=IF(A{r}="","",IFERROR(G{r}/D{r},0))',
    '=IF(A{r}="","",IFERROR(F{r}/Overview!$C$8,0))',
    '=IF(A{r}="","",IFERROR(GOOGLEFINANCE(IF(RIGHT(A{r},3)=".NS","NSE:","BOM:")&LEFT(A{r},LEN(A{r})-3),"changepct")/100,""))',
    '=IF(A{r}="","",MINIFS(' + TH + '!A$5:A,' + TH + '!B$5:B,A{r},' + TH + '!D$5:D,"BUY"))',
    '=IF(A{r}="","",TODAY()-K{r})',
    '=IF(A{r}="","",IFERROR(SPARKLINE(INDEX(GOOGLEFINANCE(IF(RIGHT(A{r},3)=".NS","NSE:","BOM:")&LEFT(A{r},LEN(A{r})-3),"close",TODAY()-90,TODAY()),0,2),{"color","#2f5597"}),""))'];
  fillDown_(sh, 5, 2, f, HROWS);
  sh.getRange(last + 2, 1, 1, 8).setValues([['TOTAL', '', '', '', '', '', '', '']]).setFontWeight('bold').setBackground(C.light);
  sh.getRange(last + 2, 4).setFormula('=SUM(D5:D' + last + ')');
  sh.getRange(last + 2, 6).setFormula('=SUM(F5:F' + last + ')');
  sh.getRange(last + 2, 7).setFormula('=SUM(G5:G' + last + ')');
  sh.getRange(last + 2, 8).setFormula('=IFERROR(G' + (last + 2) + '/D' + (last + 2) + ',0)');
  sh.getRange('B5:B' + last).setNumberFormat('#,##0');
  ['C', 'D', 'E', 'F', 'G'].forEach(function (c) { sh.getRange(c + '5:' + c + (last + 2)).setNumberFormat(RS); });
  sh.getRange('H5:J' + (last + 2)).setNumberFormat(PCT);
  sh.getRange('K5:K' + last).setNumberFormat('dd-mmm-yyyy');
  pnlColours_(sh, 'G5:H' + (last + 2)); pnlColours_(sh, 'J5:J' + last);
  sh.setFrozenRows(4); sh.setRowHeight(4, 36); sh.setColumnWidths(1, 12, 110); sh.setColumnWidth(13, 190);
}

function buildDaily_() {
  var sh = sheet_('Daily Performance');
  title_(sh, 'Daily Performance', 'Account value at each close (from the simulator) against the same money in the Nifty 50.');
  header_(sh, 4, ['Date', 'Account value', 'Nifty 50 (same money)', 'Daily return', 'Nifty daily return', 'Peak value',
                  'Drawdown', 'Ahead of Nifty by', 'Month end']);
  sh.getRange('A5').setFormula('=IFERROR(SORT(FILTER(Value_Raw!A2:A,Value_Raw!A2:A<>"")),"")');
  var last = 4 + DROWS;
  var f = [
    '=IF(A{r}="","",VLOOKUP(A{r},Value_Raw!A:C,2,0))',
    '=IF(A{r}="","",IFERROR(VLOOKUP(A{r},Value_Raw!A:C,3,0),""))',
    '=IF(OR(A{r}="",ROW()=5),"",B{r}/B{p}-1)',
    '=IF(OR(A{r}="",ROW()=5,C{r}=""),"",C{r}/C{p}-1)',
    '=IF(A{r}="","",MAX(B$5:B{r}))',
    '=IF(A{r}="","",B{r}/F{r}-1)',
    '=IF(OR(A{r}="",C{r}=""),"",B{r}-C{r})',
    '=IF(A{r}="","",EOMONTH(A{r},0))'];
  fillDown_(sh, 5, 2, f, DROWS);
  sh.getRange('A5:A' + last).setNumberFormat('dd-mmm-yyyy');
  sh.getRange('B5:C' + last).setNumberFormat(RS0); sh.getRange('F5:F' + last).setNumberFormat(RS0);
  sh.getRange('H5:H' + last).setNumberFormat(RS0);
  sh.getRange('D5:E' + last).setNumberFormat(PCT); sh.getRange('G5:G' + last).setNumberFormat(PCT);
  sh.getRange('I5:I' + last).setNumberFormat('mmm-yyyy');
  pnlColours_(sh, 'D5:E' + last); pnlColours_(sh, 'H5:H' + last);
  sh.setFrozenRows(4); sh.setRowHeight(4, 36); sh.setColumnWidths(1, 9, 125);
  var chart = sh.newChart().asLineChart().addRange(sh.getRange('A4:C' + last))
    .setOption('title', 'Account value vs Nifty 50').setOption('legend', {position: 'bottom'})
    .setOption('colors', ['#2f5597', '#a5a5a5']).setOption('height', 340).setOption('width', 720)
    .setPosition(4, 11, 0, 0).build();
  sh.insertChart(chart);
  var dd = sh.newChart().asAreaChart().addRange(sh.getRange('A4:A' + last)).addRange(sh.getRange('G4:G' + last))
    .setOption('title', 'Drawdown (fall from the highest value so far)').setOption('legend', {position: 'none'})
    .setOption('colors', ['#c00000']).setOption('height', 260).setOption('width', 720).setOption('vAxis', {format: 'percent'})
    .setPosition(23, 11, 0, 0).build();
  sh.insertChart(dd);
}

function buildMaster_() {
  var sh = sheet_('Master Report');
  var TH = "'Trade History'", DP = "'Daily Performance'";
  title_(sh, 'Master Report', 'Monthly returns, share-by-share results, best and worst trades and risk figures.');

  // Monthly returns
  sh.getRange('A4').setValue('Monthly returns').setFontWeight('bold').setFontColor(C.navy).setFontSize(12);
  header_(sh, 5, ['Month', 'Value at month end', 'Month return', 'Nifty month return', 'Ahead of Nifty']);
  sh.getRange('A6').setFormula('=IFERROR(SORT(UNIQUE(FILTER(' + DP + '!I5:I,' + DP + '!I5:I<>""))),"")');
  var f = [
    '=IF(A{r}="","",LOOKUP(2,1/((' + DP + '!A$5:A$' + (4 + DROWS) + '<=A{r})*(' + DP + '!A$5:A$' + (4 + DROWS) + '<>"")),' + DP + '!B$5:B$' + (4 + DROWS) + '))',
    '=IF(A{r}="","",B{r}/IF(ROW()=6,Capital,B{p})-1)',
    '=IF(A{r}="","",IFERROR(LOOKUP(2,1/((' + DP + '!A$5:A$' + (4 + DROWS) + '<=A{r})*(' + DP + '!C$5:C$' + (4 + DROWS) + '<>"")),' + DP + '!C$5:C$' + (4 + DROWS) + ')/IF(ROW()=6,Capital,LOOKUP(2,1/((' + DP + '!A$5:A$' + (4 + DROWS) + '<=A{p})*(' + DP + '!C$5:C$' + (4 + DROWS) + '<>"")),' + DP + '!C$5:C$' + (4 + DROWS) + '))-1,""))',
    '=IF(OR(A{r}="",D{r}=""),"",C{r}-D{r})'];
  fillDown_(sh, 6, 2, f, 120);
  sh.getRange('A6:A125').setNumberFormat('mmm-yyyy'); sh.getRange('B6:B125').setNumberFormat(RS0);
  sh.getRange('C6:E125').setNumberFormat(PCT); pnlColours_(sh, 'C6:E125');

  // Share-by-share
  sh.getRange('G4').setValue('Share-by-share results').setFontWeight('bold').setFontColor(C.navy).setFontSize(12);
  sh.getRange('G5:P5').setValues([['Ticker', 'Times traded', 'Bought for', 'Sold for', 'Realised P&L', 'Shares held',
                                   'Unrealised P&L', 'Total P&L (before charges)', 'Win rate on sells', 'Status']])
    .setFontWeight('bold').setFontColor('white').setBackground(C.blue).setWrap(true);
  sh.getRange('G6').setFormula('=IFERROR(SORT(UNIQUE(FILTER(' + TH + '!B5:B,' + TH + '!B5:B<>""))),"")');
  var g = [
    '=IF(G{r}="","",COUNTIF(' + TH + '!B$5:B,G{r}))',
    '=IF(G{r}="","",SUMIFS(' + TH + '!G$5:G,' + TH + '!B$5:B,G{r},' + TH + '!D$5:D,"BUY"))',
    '=IF(G{r}="","",SUMIFS(' + TH + '!G$5:G,' + TH + '!B$5:B,G{r},' + TH + '!D$5:D,"SELL"))',
    '=IF(G{r}="","",SUMIF(' + TH + '!B$5:B,G{r},' + TH + '!O$5:O))',
    '=IF(G{r}="","",SUMIF(' + TH + '!B$5:B,G{r},' + TH + '!J$5:J))',
    '=IF(G{r}="","",IFERROR(VLOOKUP(G{r},Holdings!A$5:G$' + (4 + HROWS) + ',7,0),0))',
    '=IF(G{r}="","",K{r}+M{r})',
    '=IF(G{r}="","",IFERROR(COUNTIFS(' + TH + '!B$5:B,G{r},' + TH + '!D$5:D,"SELL",' + TH + '!O$5:O,">0")/COUNTIFS(' + TH + '!B$5:B,G{r},' + TH + '!D$5:D,"SELL"),""))',
    '=IF(G{r}="","",IF(L{r}>0,"Holding","Closed"))'];
  var out = [];
  for (var i = 0; i < 600; i++) { var r = 6 + i; out.push(g.map(function (x) { return af_(x.replace(/\{r\}/g, r)); })); }
  sh.getRange(6, 8, 600, g.length).setFormulas(out);
  ['I', 'J', 'K', 'M', 'N'].forEach(function (c) { sh.getRange(c + '6:' + c + '605').setNumberFormat(RS0); });
  sh.getRange('O6:O605').setNumberFormat('0%'); pnlColours_(sh, 'K6:N605');

  // Best / worst trades and risk
  sh.getRange('R4').setValue('Best 10 sells').setFontWeight('bold').setFontColor(C.navy).setFontSize(12);
  sh.getRange('R5:U5').setValues([['Date', 'Ticker', 'Realised P&L', 'Return']]).setFontWeight('bold').setFontColor('white').setBackground(C.blue);
  sh.getRange('R6').setFormula('=IFERROR(SORTN(FILTER({' + TH + '!A5:A,' + TH + '!B5:B,' + TH + '!O5:O,' + TH + '!P5:P},' + TH + '!D5:D="SELL"),10,0,3,FALSE),"No sells yet")');
  sh.getRange('R18').setValue('Worst 10 sells').setFontWeight('bold').setFontColor(C.navy).setFontSize(12);
  sh.getRange('R19:U19').setValues([['Date', 'Ticker', 'Realised P&L', 'Return']]).setFontWeight('bold').setFontColor('white').setBackground(C.blue);
  sh.getRange('R20').setFormula('=IFERROR(SORTN(FILTER({' + TH + '!A5:A,' + TH + '!B5:B,' + TH + '!O5:O,' + TH + '!P5:P},' + TH + '!D5:D="SELL"),10,0,3,TRUE),"No sells yet")');
  sh.getRange('R6:R30').setNumberFormat('dd-mmm-yyyy'); sh.getRange('T6:T30').setNumberFormat(RS0);
  sh.getRange('U6:U30').setNumberFormat(PCT); pnlColours_(sh, 'T6:U30');

  sh.getRange('R32').setValue('Risk and quality').setFontWeight('bold').setFontColor(C.navy).setFontSize(12);
  var risk = [
    ['Trading days', '=COUNT(' + DP + '!B5:B)', '0'],
    ['Average daily return', '=IFERROR(AVERAGE(' + DP + '!D5:D),"")', PCT],
    ['Volatility (yearly)', '=IFERROR(STDEV(' + DP + '!D5:D)*SQRT(252),"")', PCT],
    ['Sharpe ratio (yearly, no risk-free)', '=IFERROR(AVERAGE(' + DP + '!D5:D)*252/(STDEV(' + DP + '!D5:D)*SQRT(252)),"")', '0.00'],
    ['Worst drawdown', '=IFERROR(MIN(' + DP + '!G5:G),"")', PCT],
    ['Best day', '=IFERROR(MAX(' + DP + '!D5:D),"")', PCT],
    ['Worst day', '=IFERROR(MIN(' + DP + '!D5:D),"")', PCT],
    ['Days beating the Nifty', '=IFERROR(SUMPRODUCT((' + DP + '!D5:D<>"")*(' + DP + '!E5:E<>"")*(' + DP + '!D5:D>' + DP + '!E5:E))/COUNT(' + DP + '!E5:E),"")', '0%'],
    ['Months with a profit', '=IFERROR(COUNTIF(C6:C125,">0")/COUNT(C6:C125),"")', '0%'],
    ['Sells with a profit', '=IFERROR(COUNTIFS(' + TH + '!D5:D,"SELL",' + TH + '!O5:O,">0")/COUNTIF(' + TH + '!D5:D,"SELL"),"")', '0%'],
    ['Average profit on winning sells', '=IFERROR(AVERAGEIFS(' + TH + '!O5:O,' + TH + '!D5:D,"SELL",' + TH + '!O5:O,">0"),"")', RS0],
    ['Average loss on losing sells', '=IFERROR(AVERAGEIFS(' + TH + '!O5:O,' + TH + '!D5:D,"SELL",' + TH + '!O5:O,"<0"),"")', RS0],
    ['Turnover (bought / starting capital)', '=IFERROR(SUMIF(' + TH + '!D5:D,"BUY",' + TH + '!G5:G)/Capital,"")', '0.0"x"']];
  risk.forEach(function (row, i) {
    sh.getRange(33 + i, 18).setValue(row[0]);
    sh.getRange(33 + i, 21).setFormula(af_(row[1])).setNumberFormat(row[2]).setFontWeight('bold');
  });
  sh.getRange('R33:U' + (32 + risk.length)).setBackground(C.grey);
  sh.setFrozenRows(5); sh.setColumnWidths(1, 21, 105); sh.setColumnWidth(6, 20); sh.setColumnWidth(17, 20); sh.setColumnWidth(18, 210);
  var ch = sh.newChart().asColumnChart().addRange(sh.getRange('A5:A125')).addRange(sh.getRange('C5:D125'))
    .setOption('title', 'Monthly return: model vs Nifty').setOption('legend', {position: 'bottom'})
    .setOption('colors', ['#2f5597', '#a5a5a5']).setOption('vAxis', {format: 'percent'})
    .setOption('height', 300).setOption('width', 620).setPosition(48, 18, 0, 0).build();
  sh.insertChart(ch);
}

function buildShare_() {
  var sh = sheet_('Share Lookup');
  var TH = "'Trade History'";
  title_(sh, 'Share Lookup', 'Pick a share in the yellow box to see its full trade history and results.');
  sh.getRange('A4').setValue('Share').setFontWeight('bold');
  sh.getRange('B4').setBackground('#fff2cc').setFontWeight('bold')
    .setDataValidation(SpreadsheetApp.newDataValidation().requireValueInRange(
      SpreadsheetApp.getActive().getSheetByName('Master Report').getRange('G6:G605'), true).build());
  sh.getRange('B4').setFormula('=IFERROR(INDEX(\'Master Report\'!G6:G,1),"")');
  var stats = [
    ['Shares held now', '=IF($B$4="","",SUMIF(' + TH + '!B5:B,$B$4,' + TH + '!J5:J))', '#,##0'],
    ['Average cost now', '=IFERROR(VLOOKUP($B$4,Holdings!A5:C,3,0),"-")', RS],
    ['Live price', '=IFERROR(GOOGLEFINANCE(IF(RIGHT($B$4,3)=".NS","NSE:","BOM:")&LEFT($B$4,LEN($B$4)-3),"price"),"-")', RS],
    ['Realised P&L', '=IF($B$4="","",SUMIF(' + TH + '!B5:B,$B$4,' + TH + '!O5:O))', RS],
    ['Unrealised P&L', '=IFERROR(VLOOKUP($B$4,Holdings!A5:G,7,0),0)', RS],
    ['Charges paid', '=IF($B$4="","",SUMIF(' + TH + '!B5:B,$B$4,' + TH + '!H5:H))', RS],
    ['Net P&L (after charges)', '=IFERROR(B9+B10-B11,"")', RS],
    ['Number of trades', '=IF($B$4="","",COUNTIF(' + TH + '!B5:B,$B$4))', '0']];
  stats.forEach(function (s, i) {
    sh.getRange(6 + i, 1).setValue(s[0]);
    sh.getRange(6 + i, 2).setFormula(af_(s[1])).setNumberFormat(s[2]).setFontWeight('bold');
  });
  sh.getRange('A6:B13').setBackground(C.grey); pnlColours_(sh, 'B9:B12');
  sh.getRange('D4').setValue('Price, last 6 months').setFontWeight('bold');
  sh.getRange('D5').setFormula('=IFERROR(SPARKLINE(INDEX(GOOGLEFINANCE(IF(RIGHT($B$4,3)=".NS","NSE:","BOM:")&LEFT($B$4,LEN($B$4)-3),"close",TODAY()-180,TODAY()),0,2),{"color","#2f5597";"linewidth",2}),"")');
  sh.getRange('D5:H8').merge();
  header_(sh, 15, ['Date', 'Side', 'Shares', 'Price', 'Trade value', 'Charges', 'Avg cost before', 'Realised P&L', 'Return']);
  sh.getRange('A16').setFormula('=IFERROR(FILTER({' + TH + '!A5:A,' + TH + '!D5:D,' + TH + '!E5:E,' + TH + '!F5:F,' + TH +
    '!G5:G,' + TH + '!H5:H,' + TH + '!L5:L,' + TH + '!O5:O,' + TH + '!P5:P},' + TH + '!B5:B=$B$4),"No trades for this share")');
  sh.getRange('A16:A400').setNumberFormat('dd-mmm-yyyy'); sh.getRange('C16:C400').setNumberFormat('#,##0');
  sh.getRange('D16:H400').setNumberFormat(RS); sh.getRange('I16:I400').setNumberFormat(PCT); pnlColours_(sh, 'H16:I400');
  sh.setColumnWidth(1, 190); sh.setColumnWidths(2, 8, 115); sh.setRowHeight(4, 28);
}

function buildOverview_() {
  var sh = sheet_('Overview', 0);
  var TH = "'Trade History'", HD = 'Holdings', DP = "'Daily Performance'";
  sh.getRange('A1').setValue('Quant AI Trading - Paper Portfolio').setFontSize(20).setFontWeight('bold').setFontColor(C.navy);
  sh.getRange('A2').setFormula('="Data: "&DataSource&"   |   Started "&TEXT(StartDate,"dd-mmm-yyyy")&"   |   Last sync "&IF(LastSync="","not yet",TEXT(LastSync,"dd-mmm-yyyy hh:mm"))&"   |   Prices: Google Finance (delayed)"')
    .setFontColor('#666666');
  sh.getRange('A3').setValue('Simulation only - no real orders. Every number below is a formula.').setFontStyle('italic').setFontColor('#999999');

  var k = [
    ['Starting capital', '=Capital', RS0],
    ['Cash', '=Capital+SUM(' + TH + '!I5:I)-TaxPaid', RS0],
    ['Holdings value (live prices)', "=SUM(" + HD + "!F5:F" + (4 + HROWS) + ")", RS0],
    ['Portfolio value', '=C6+C7', RS0],
    ['Net profit / loss', '=C8-C5', RS0],
    ['Total return', '=IFERROR(C9/C5,0)', PCT],
    ['XIRR (yearly return)', '=IFERROR(IF(TODAY()-StartDate<7,"needs 7+ days",XIRR({-C5;C8},{StartDate;TODAY()})),"-")', PCT],
    ['Realised P&L (before charges)', '=SUM(' + TH + '!O5:O)', RS0],
    ['Unrealised P&L', '=SUM(' + HD + '!G5:G' + (4 + HROWS) + ')', RS0],
    ['Charges paid', '=SUM(' + TH + '!H5:H)', RS0],
    ['Tax set aside', '=TaxPaid', RS0],
    ['Check: realised + unrealised - charges - tax', '=C12+C13-C14-C15', RS0]];
  sh.getRange('B4').setValue('Account').setFontWeight('bold').setFontColor('white').setBackground(C.navy);
  sh.getRange('C4').setValue('').setBackground(C.navy);
  k.forEach(function (row, i) {
    sh.getRange(5 + i, 2).setValue(row[0]);
    sh.getRange(5 + i, 3).setFormula(af_(row[1])).setNumberFormat(row[2]).setFontWeight('bold').setHorizontalAlignment('right');
  });
  sh.getRange('B8:C8').setBackground(C.light).setFontSize(12);
  sh.getRange('B11:C11').setBackground(C.light).setFontSize(12);
  sh.getRange('B16:C16').setFontColor('#777777').setFontStyle('italic');
  sh.getRange('D16').setFormula('=IF(ABS(C16-C9)<1,"matches net P&L","differs by "&TEXT(C9-C16,"₹#,##0")&" (live vs close prices)")')
    .setFontColor('#777777').setFontStyle('italic');
  pnlColours_(sh, 'C9:C13');

  var m = [
    ['Same money in Nifty 50', '=IFERROR(LOOKUP(2,1/(Value_Raw!C2:C<>""),Value_Raw!C2:C),"-")', RS0],
    ['Nifty return', '=IFERROR(C19/C5-1,"-")', PCT],
    ['Ahead of Nifty', '=IFERROR(C10-C20,"-")', PCT],
    ['Worst drawdown', '=IFERROR(MIN(' + DP + '!G5:G),0)', PCT],
    ['Shares held', '=COUNTIF(' + HD + '!B5:B' + (4 + HROWS) + ',">0")', '0'],
    ['Number of trades', '=COUNTIF(' + TH + '!D5:D,"?*")', '0'],
    ['Sells with a profit', '=IFERROR(COUNTIFS(' + TH + '!D5:D,"SELL",' + TH + '!O5:O,">0")/COUNTIF(' + TH + '!D5:D,"SELL"),"-")', '0%'],
    ['Days running', '=TODAY()-StartDate', '0']];
  sh.getRange('B18').setValue('Performance').setFontWeight('bold').setFontColor('white').setBackground(C.navy);
  sh.getRange('C18').setBackground(C.navy);
  m.forEach(function (row, i) {
    sh.getRange(19 + i, 2).setValue(row[0]);
    sh.getRange(19 + i, 3).setFormula(af_(row[1])).setNumberFormat(row[2]).setFontWeight('bold').setHorizontalAlignment('right');
  });
  pnlColours_(sh, 'C20:C22');

  sh.getRange('B28').setValue("Model's top 15 picks today").setFontWeight('bold').setFontColor('white').setBackground(C.navy);
  sh.getRange('C28:D28').setBackground(C.navy);
  sh.getRange('B29:D29').setValues([['Rank / Ticker', 'Score', 'Held?']]).setFontWeight('bold').setBackground(C.light);
  sh.getRange('B30').setFormula('=IFERROR(ARRAYFORMULA(IF(Picks_Raw!B2:B16="","",Picks_Raw!A2:A16&". "&Picks_Raw!B2:B16)),"")');
  sh.getRange('C30').setFormula('=IFERROR(ARRAYFORMULA(IF(Picks_Raw!B2:B16="","",Picks_Raw!C2:C16)),"")');
  sh.getRange('D30').setFormula('=IFERROR(ARRAYFORMULA(IF(Picks_Raw!B2:B16="","",IF(COUNTIF(' + HD + '!A5:A,Picks_Raw!B2:B16)>0,"Yes",""))),"")');

  sh.setColumnWidth(1, 20); sh.setColumnWidth(2, 290); sh.setColumnWidth(3, 150); sh.setColumnWidth(4, 230);
  sh.setHiddenGridlines(true);

  var dps = SpreadsheetApp.getActive().getSheetByName('Daily Performance');
  var eq = sh.newChart().asLineChart().addRange(dps.getRange('A4:C' + (4 + DROWS)))
    .setOption('title', 'Account value vs Nifty 50 (same ₹ start)').setOption('legend', {position: 'bottom'})
    .setOption('colors', ['#2f5597', '#a5a5a5']).setOption('height', 330).setOption('width', 640)
    .setPosition(4, 6, 0, 0).build();
  sh.insertChart(eq);
  var hs = SpreadsheetApp.getActive().getSheetByName('Holdings');
  var pie = sh.newChart().asPieChart().addRange(hs.getRange('A5:A' + (4 + HROWS))).addRange(hs.getRange('F5:F' + (4 + HROWS)))
    .setOption('title', 'Where the money is (by market value)').setOption('pieHole', 0.45)
    .setOption('height', 300).setOption('width', 420).setPosition(22, 6, 0, 0).build();
  sh.insertChart(pie);
  var pl = sh.newChart().asBarChart().addRange(hs.getRange('A5:A' + (4 + HROWS))).addRange(hs.getRange('G5:G' + (4 + HROWS)))
    .setOption('title', 'Unrealised P&L by share').setOption('legend', {position: 'none'}).setOption('colors', ['#2f5597'])
    .setOption('height', 300).setOption('width', 420).setPosition(22, 11, 0, 0).build();
  sh.insertChart(pl);
}

// "AI learning check" box on the Overview (safe to run on its own: it only writes rows 46-53 of Overview)
function addLearningBox() {
  var sh = SpreadsheetApp.getActive().getSheetByName('Overview');
  if (!sh) return;
  var A = 'Account_Raw!A:B';
  var v = function (key) { return 'VLOOKUP("' + key + '",' + A + ',2,0)'; };
  sh.getRange('B46:D53').clear();
  sh.getRange('B46').setValue('AI learning check').setFontWeight('bold').setFontColor('white').setBackground(C.navy);
  sh.getRange('C46:D46').setBackground(C.navy);
  var rows = [
    ['Status', '=IFERROR(' + v('learning_status') + ',"Starts after the first live picks")', 'General'],
    ['Days of results checked', '=IFERROR(VALUE(' + v('live_days_measured') + '),0)', '0'],
    ['Skill (IC, last 60 days; 0.02+ is good)', '=IFERROR(VALUE(' + v('live_skill_ic') + '),"-")', '0.000;[Red]-0.000'],
    ['Top 10 vs market, per 5 days', '=IFERROR(VALUE(' + v('live_top10_vs_market_%') + ')/100,"-")', PCT],
    ['Model last re-learned', '=IFERROR(IF(' + v('model_retrained_on') + '="","Phase 1",' + v('model_retrained_on') + '),"-")', 'dd-mmm-yyyy'],
    ['Model data set', '=IFERROR(' + v('model') + ',"-")', 'General']];
  rows.forEach(function (r, i) {
    sh.getRange(47 + i, 2).setValue(r[0]);
    sh.getRange(47 + i, 3).setFormula(r[1]).setNumberFormat(r[2]).setFontWeight('bold').setHorizontalAlignment('right');
  });
  sh.getRange('C47:D47').merge().setHorizontalAlignment('left').setWrap(true);
  pnlColours_(sh, 'C49:C50');
  sh.getRange('B53').setValue('Checks its own picks every day, re-learns every Saturday, full new model search every quarter or if skill is lost.')
    .setFontStyle('italic').setFontColor('#777777');
}
