/* Receipt dialog: normal receipt or (only when asked, with supplied details) GST invoice; PDF preview/print/download. */
(function () {
  'use strict';
  const VM = window.VM, $ = (id) => document.getElementById(id);
  const STATES = { '01': 'Jammu & Kashmir', '02': 'Himachal Pradesh', '03': 'Punjab', '04': 'Chandigarh', '05': 'Uttarakhand', '06': 'Haryana', '07': 'Delhi', '08': 'Rajasthan',
    '09': 'Uttar Pradesh', '10': 'Bihar', '11': 'Sikkim', '12': 'Arunachal Pradesh', '13': 'Nagaland', '14': 'Manipur', '15': 'Mizoram', '16': 'Tripura', '17': 'Meghalaya', '18': 'Assam',
    '19': 'West Bengal', '20': 'Jharkhand', '21': 'Odisha', '22': 'Chhattisgarh', '23': 'Madhya Pradesh', '24': 'Gujarat', '26': 'Dadra & Nagar Haveli and Daman & Diu', '27': 'Maharashtra',
    '29': 'Karnataka', '30': 'Goa', '31': 'Lakshadweep', '32': 'Kerala', '33': 'Tamil Nadu', '34': 'Puducherry', '35': 'Andaman & Nicobar', '36': 'Telangana', '37': 'Andhra Pradesh', '38': 'Ladakh' };
  let txnId = null, lastUrl = null;

  function gstFields(on) { $('gstBox').hidden = !on; $('rcpNote').textContent = VM.t(on ? 'rcp_gst_note' : 'rcp_normal_note'); }

  function open(id, opt) {
    txnId = id; opt = opt || {};
    $('rcpMsg').textContent = '';
    const sel = $('gPos');
    if (!sel.options.length) sel.innerHTML = '<option value="">—</option>' + Object.entries(STATES).map(([k, v]) => `<option value="${k}">${k} – ${v}</option>`).join('');
    document.querySelector(`input[name=rtype][value=${opt.gst ? 'gst' : 'normal'}]`).checked = true;
    gstFields(!!opt.gst);
    $('rcpDlg').showModal();
  }

  function showPdf(url, label) {
    lastUrl = url;
    $('pdfFrame').src = url;
    $('pdfDownload').href = url + (url.includes('?') ? '&' : '?') + 'download=1';
    $('pdfDownload').download = (label || 'document') + '.pdf';
    $('pdfDlg').showModal();
  }

  async function generate() {
    const type = document.querySelector('input[name=rtype]:checked').value;
    const body = { transaction_id: txnId, type };
    if (type === 'gst') {
      const incl = document.querySelector('input[name=gIncl]:checked');
      body.gst = { gstin: $('gGstin').value.trim().toUpperCase(), address: $('gAddr').value.trim(), hsn_sac: $('gHsn').value.trim(),
        gst_rate: $('gRate').value.trim(), place_of_supply: $('gPos').value, tax_inclusive: incl ? incl.value === '1' : null,
        customer_gstin: $('gCg').value.trim().toUpperCase() };
      if (body.gst.tax_inclusive === null) delete body.gst.tax_inclusive;
    }
    $('rcpMsg').textContent = '';
    try {
      const r = await VM.api('/api/receipts/generate', { method: 'POST', body });
      if (r.status === 'need_gst_details') {
        $('rcpMsg').textContent = VM.t('gst_missing', { items: r.missing.map((m) => VM.t('mf_' + m)).join(', ') });
        return;
      }
      $('rcpDlg').close(); showPdf(r.url, r.receipt_id);
    } catch (e) { $('rcpMsg').textContent = VM.errMsg(e); }
  }

  document.addEventListener('DOMContentLoaded', () => {
    if (!$('rcpDlg')) return;
    document.querySelectorAll('input[name=rtype]').forEach((r) => r.addEventListener('change', () => gstFields(r.value === 'gst' && r.checked)));
    $('rcpGo').addEventListener('click', generate);
    $('pdfPrint').addEventListener('click', () => { try { $('pdfFrame').contentWindow.focus(); $('pdfFrame').contentWindow.print(); } catch (e) { window.open(lastUrl, '_blank'); } });
    $('pdfDlg').addEventListener('close', () => { $('pdfFrame').src = 'about:blank'; });
  });
  VM.receipts = { open, showPdf };
})();
