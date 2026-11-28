/* Dashboard: summary cards, charts, recent transactions, reports. */
(function () {
  'use strict';
  const VM = window.VM;
  const $ = (id) => document.getElementById(id);
  const state = { range: 'today', from: '', to: '', incl: false, q: '', type: '' };
  let barChart = null, pieChart = null, txTimer = null;

  const CARDS = [
    ['c_sales', 'sales_fmt', 'sales'], ['c_cash', 'cash_received_fmt', 'cash'], ['c_upi', 'upi_received_fmt', 'upi'],
    ['c_credit', 'credit_given_fmt', 'credit'], ['c_repaid', 'repayments_fmt', 'repaid'], ['c_outstanding', null, 'out'],
    ['c_expenses', 'expenses_fmt', 'exp'], ['c_purchases', 'purchases_fmt', 'purch'], ['c_profit', 'profit_fmt', 'profit'],
  ];

  function qs(extra) {
    const p = new URLSearchParams({ range: state.range });
    if (state.range === 'custom') { p.set('from', state.from); p.set('to', state.to); }
    if (state.incl) p.set('include_purchases', '1');
    Object.entries(extra || {}).forEach(([k, v]) => v && p.set(k, v));
    return p.toString();
  }
  function bounds() {          // from/to (YYYY-MM-DD) for exports and transaction lists
    const r = state.summaryRange;
    return r ? { from: r.from, to: r.to } : { from: state.from, to: state.to };
  }

  function renderCards(d) {
    const s = d.summary;
    $('cards').innerHTML = CARDS.map(([label, key, cls]) => {
      const val = key ? s[key] : d.outstanding;
      return `<div class="stat ${cls}"><span>${VM.esc(VM.t(label))}</span><strong>${VM.esc(val)}</strong></div>`;
    }).join('');
    $('glance').innerHTML = ['today', 'week', 'month'].map((k) => {
      const p = d.periods[k];
      return `<tr><th>${VM.esc(VM.t('tab_' + k))}</th><td>${VM.esc(p.sales_fmt)}</td><td>${VM.esc(p.expenses_fmt)}</td><td>${VM.esc(p.profit_fmt)}</td><td>${VM.esc(p.total_received_fmt)}</td></tr>`;
    }).join('');
  }

  function renderCharts(d) {
    if (typeof Chart === 'undefined') { $('chartNote').hidden = false; return; }
    const css = getComputedStyle(document.documentElement);
    const green = css.getPropertyValue('--green').trim() || '#1b7f46', amber = css.getPropertyValue('--amber').trim() || '#c77d0a';
    if (barChart) barChart.destroy();
    barChart = new Chart($('barChart'), {
      type: 'bar',
      data: { labels: d.chart.labels, datasets: [
        { label: VM.t('c_sales'), data: d.chart.sales, backgroundColor: green, borderRadius: 4 },
        { label: VM.t('c_expenses'), data: d.chart.expenses, backgroundColor: amber, borderRadius: 4 }] },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom' } }, scales: { y: { beginAtZero: true } } },
    });
    if (pieChart) pieChart.destroy();
    const sp = d.split, any = sp.cash + sp.upi + sp.credit > 0;
    pieChart = new Chart($('pieChart'), {
      type: 'doughnut',
      data: { labels: [VM.t('m_cash'), VM.t('m_upi'), VM.t('m_credit')], datasets: [{ data: any ? [sp.cash, sp.upi, sp.credit] : [1], backgroundColor: any ? [green, '#2f6fb0', amber] : ['#cfd8d3'] }] },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom' } } },
    });
  }

  async function loadSummary() {
    const d = await VM.api('/api/dashboard/summary?' + qs());
    state.summaryRange = d.range;
    renderCards(d); renderCharts(d);
    $('periodLabel').textContent = d.range.from === d.range.to ? d.range.from : `${d.range.from} → ${d.range.to}`;
    return d;
  }

  function badge(t) {
    const cls = { cash_sale: 'in', upi_sale: 'in', credit_sale: 'cr', credit_repayment: 'in', expense: 'out', purchase: 'out' }[t.type] || '';
    return `<span class="badge ${cls}">${VM.esc(VM.t('tx_' + t.type))}</span>`;
  }

  async function loadTransactions() {
    const b = bounds();
    const p = new URLSearchParams({ from: b.from, to: b.to, limit: 50, reversed: '1' });
    if (state.q) p.set('q', state.q);
    if (state.type) p.set('type', state.type);
    const d = await VM.api('/api/transactions?' + p.toString());
    const body = $('txBody');
    if (!d.transactions.length) { body.innerHTML = `<tr><td colspan="6" class="empty">${VM.esc(VM.t('no_tx'))}</td></tr>`; return; }
    body.innerHTML = d.transactions.map((t) => {
      const rev = t.status === 'reversed';
      const detail = [t.customer_name, t.description].filter(Boolean).join(' · ');
      const extra = t.type === 'credit_sale' && t.credit_paise ? `<small>${VM.esc(VM.t('m_credit'))}: ${VM.esc(t.credit)}</small>` : '';
      const method = t.type === 'credit_sale' ? VM.t('m_credit') : VM.t('m_' + t.payment_method);
      const acts = rev ? `<span class="badge off">${VM.esc(VM.t('reversed'))}</span>` :
        (t.type !== 'expense' && t.type !== 'purchase' ? `<button class="link" data-rcp="${VM.esc(t.id)}">${VM.esc(VM.t('receipt_btn'))}</button> ` : '') +
        `<button class="link danger" data-rev="${VM.esc(t.id)}">${VM.esc(VM.t('reverse'))}</button>`;
      return `<tr class="${rev ? 'dim' : ''}"><td>${VM.esc(t.date_display)}</td><td>${badge(t)}</td><td>${VM.esc(detail)}${extra ? '<br>' + extra : ''}</td>` +
        `<td class="num">${VM.esc(t.amount)}<br><small>${VM.esc(method)}</small></td><td class="acts">${acts}</td></tr>`;
    }).join('');
  }

  async function refresh() {
    try {
      await Promise.all([loadSummary(), VM.khata ? VM.khata.load() : null]);
      await loadTransactions();
    } catch (e) { VM.toast(VM.errMsg(e), 'error'); }
  }
  VM.dashboard = { refresh };

  async function dailyClosing() {
    try {
      const r = await VM.api('/api/reports/daily');
      const s = r.summary, dlg = $('dailyDlg');
      $('dailyBody').innerHTML = `<h3>${VM.esc(VM.t('daily_close'))}: ${VM.esc(r.range.from)}</h3><div class="grid2">` +
        [['c_sales', s.sales_fmt], ['c_cash', s.cash_received_fmt], ['c_upi', s.upi_received_fmt], ['c_credit', s.credit_given_fmt],
         ['c_repaid', s.repayments_fmt], ['c_expenses', s.expenses_fmt], ['c_purchases', s.purchases_fmt], ['c_profit', s.profit_fmt], ['c_outstanding', r.outstanding]]
          .map(([l, v]) => `<div class="kv"><span>${VM.esc(VM.t(l))}</span><strong>${VM.esc(v)}</strong></div>`).join('') +
        `</div><p class="note">${VM.esc(VM.t('profit_how'))}</p>`;
      $('dailyPdf').href = `/api/reports/export?format=pdf&from=${r.range.from}&to=${r.range.to}`;
      dlg.showModal();
    } catch (e) { VM.toast(VM.errMsg(e), 'error'); }
  }

  function init() {
    const today = new Date().toISOString().slice(0, 10);
    $('dFrom').value = $('dTo').value = today;
    document.querySelectorAll('[data-range]').forEach((b) => b.addEventListener('click', () => {
      document.querySelectorAll('[data-range]').forEach((x) => x.classList.toggle('on', x === b));
      state.range = b.dataset.range; $('customBox').hidden = state.range !== 'custom';
      if (state.range === 'custom') { state.from = $('dFrom').value; state.to = $('dTo').value; }
      refresh();
    }));
    $('applyCustom').addEventListener('click', () => { state.from = $('dFrom').value; state.to = $('dTo').value; refresh(); });
    $('inclPurch').addEventListener('change', (e) => { state.incl = e.target.checked; loadSummary().catch((er) => VM.toast(VM.errMsg(er), 'error')); });
    $('txSearch').addEventListener('input', (e) => { state.q = e.target.value.trim(); clearTimeout(txTimer); txTimer = setTimeout(() => loadTransactions().catch(() => {}), 300); });
    $('txType').addEventListener('change', (e) => { state.type = e.target.value; loadTransactions().catch(() => {}); });
    $('txBody').addEventListener('click', async (e) => {
      const rcp = e.target.closest('[data-rcp]'), rev = e.target.closest('[data-rev]');
      if (rcp) VM.receipts.open(rcp.dataset.rcp);
      if (rev) {
        const r = await VM.confirmDialog({ msg: VM.t('reverse_ask'), reason: true, ok: VM.t('reverse') });
        if (!r) return;
        try { await VM.api(`/api/transactions/${encodeURIComponent(rev.dataset.rev)}/reverse`, { method: 'POST', body: { reason: r.reason } }); VM.toast(VM.t('reversed_done'), 'ok'); refresh(); }
        catch (er) { VM.toast(VM.errMsg(er), 'error'); }
      }
    });
    const exp = (fmt) => { const b = bounds(); location.href = `/api/reports/export?format=${fmt}&from=${b.from}&to=${b.to}` + (state.incl ? '&include_purchases=1' : ''); };
    $('expCsv').addEventListener('click', () => exp('csv'));
    $('expPdf').addEventListener('click', () => exp('pdf'));
    $('dailyBtn').addEventListener('click', dailyClosing);
    $('printBtn').addEventListener('click', () => window.print());
    $('logoutBtn').addEventListener('click', async () => { try { await VM.api('/api/logout', { method: 'POST', body: {} }); } catch (e) { /* ignore */ } location.href = '/'; });
    $('helpBtn').addEventListener('click', () => $('helpSec').scrollIntoView({ behavior: 'smooth' }));
    const sel = $('langSel'); sel.value = VM.lang;
    sel.addEventListener('change', async () => { await VM.setLanguage(sel.value); location.reload(); });
    document.querySelectorAll('dialog [data-close]').forEach((b) => b.addEventListener('click', () => b.closest('dialog').close()));
    VM.assistant.init();
    refresh();
    VM.voice.speak(VM.t('hello', { name: document.body.dataset.name || '' }));
  }
  document.addEventListener('DOMContentLoaded', () => { VM.applyI18n(); init(); });
})();
