/* Customer Khata Book: list, add, ledger, repayment, statement, reminder. */
(function () {
  'use strict';
  const VM = window.VM, $ = (id) => document.getElementById(id);
  let all = [], current = null;

  function render() {
    const q = $('custSearch').value.trim().toLowerCase();
    const list = all.filter((c) => !q || c.name.toLowerCase().includes(q) || c.mobile.includes(q));
    $('custList').innerHTML = list.length ? list.map((c) =>
      `<button class="cust" data-id="${VM.esc(c.id)}"><span class="av">${VM.esc(c.name.slice(0, 1).toUpperCase())}</span>` +
      `<span class="nm">${VM.esc(c.name)}<small>${VM.esc(c.mobile)}</small></span>` +
      `<span class="bal ${c.balance_paise > 0 ? 'owes' : 'ok'}">${c.balance_paise > 0 ? VM.esc(VM.t('owes')) + ' ' + VM.esc(c.balance) : VM.esc(VM.t('settled'))}</span></button>`).join('')
      : `<p class="empty">${VM.esc(VM.t('no_customers'))}</p>`;
  }

  async function load() { const d = await VM.api('/api/customers'); all = d.customers; render(); }

  async function openLedger(id) {
    try {
      const d = await VM.api(`/api/customers/${encodeURIComponent(id)}/ledger`);
      current = d;
      const t = d.totals;
      $('ledgerHead').innerHTML = `<h3>${VM.esc(d.customer.name)}</h3><p class="muted">${VM.esc(d.customer.mobile)}</p>` +
        `<div class="grid2">${[['l_sales', t.sales], ['l_credit', t.credit], ['l_paid', t.paid_at_sale], ['l_repaid', t.repaid], ['l_balance', t.balance]]
          .map(([l, v]) => `<div class="kv ${l === 'l_balance' ? 'big' : ''}"><span>${VM.esc(VM.t(l))}</span><strong>${VM.esc(v)}</strong></div>`).join('')}</div>`;
      $('ledgerBody').innerHTML = d.rows.map((r) => {
        const rev = r.status === 'reversed';
        const amt = r.type === 'credit_repayment' ? '−' + r.amount : (r.type === 'credit_sale' ? '+' + r.credit : r.amount);
        return `<tr class="${rev ? 'dim' : ''}"><td>${VM.esc(r.date_display)}</td><td>${VM.esc(VM.t('tx_' + r.type))}${rev ? ' (' + VM.esc(VM.t('reversed')) + ')' : ''}<br><small>${VM.esc(r.description)}</small></td>` +
          `<td class="num">${VM.esc(amt)}</td><td class="num">${VM.esc(r.running)}</td></tr>`;
      }).join('');
      $('stmtLink').onclick = () => VM.receipts.showPdf(`/api/customers/${encodeURIComponent(id)}/statement.pdf`, 'statement');
      $('remindBtn').hidden = !(t.balance_paise > 0);
      $('ledgerDlg').showModal();
    } catch (e) { VM.toast(VM.errMsg(e), 'error'); }
  }

  async function recordRepayment() {
    if (!current) return;
    const amt = $('repAmt').value.trim(), method = $('repMethod').value;
    if (!amt) return;
    const ok = await VM.confirmDialog({ msg: VM.t('repay_ask', { amount: '₹' + amt, name: current.customer.name }) });
    if (!ok) return;
    try {
      await VM.api(`/api/customers/${encodeURIComponent(current.customer.id)}/repayment`, { method: 'POST', body: { amount: amt, payment_method: method, request_id: VM.uid() } });
      $('repAmt').value = ''; VM.toast(VM.t('st_saved'), 'ok');
      await VM.dashboard.refresh(); openLedger(current.customer.id);
    } catch (e) { VM.toast(VM.errMsg(e), 'error'); }
  }

  async function remind() {
    const d = current, v = document.body.dataset;
    const msg = VM.t('reminder_msg', { name: d.customer.name, shop: v.shop || '', amount: d.totals.balance });
    if (d.customer.mobile) window.open(`https://wa.me/91${d.customer.mobile}?text=${encodeURIComponent(msg)}`, '_blank', 'noopener');
    else { try { await navigator.clipboard.writeText(msg); VM.toast(VM.t('copied'), 'ok'); } catch (e) { VM.toast(msg); } }
  }

  document.addEventListener('DOMContentLoaded', () => {
    if (!$('custList')) return;
    $('custSearch').addEventListener('input', render);
    $('custList').addEventListener('click', (e) => { const b = e.target.closest('.cust'); if (b) openLedger(b.dataset.id); });
    $('addCustBtn').addEventListener('click', async () => {
      const name = $('newCustName').value.trim(), mobile = $('newCustMobile').value.trim();
      if (!name) return;
      try { await VM.api('/api/customers', { method: 'POST', body: { name, mobile } }); $('newCustName').value = ''; $('newCustMobile').value = ''; await load(); }
      catch (e) { VM.toast(VM.errMsg(e), 'error'); }
    });
    $('repBtn').addEventListener('click', recordRepayment);
    $('remindBtn').addEventListener('click', remind);
  });
  VM.khata = { load };
})();
