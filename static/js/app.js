/* VyapaarMitra shared code: centralized language dictionary, API helper, UI helpers. */
(function () {
  'use strict';
  const VM = (window.VM = window.VM || {});

  VM.LANGS = {
    te: { label: 'తెలుగు', bcp: 'te-IN' },
    hi: { label: 'हिन्दी', bcp: 'hi-IN' },
    en: { label: 'English', bcp: 'en-IN' },
  };

  /* ---------- Centralized dictionary: every label, prompt, confirmation, error and spoken answer ---------- */
  const I18N = {
    en: {
      tagline: 'Your Business, Your Language, Your Assistant.',
      choose_lang: 'Choose your language', who_are_you: 'Are you an existing vendor or a new vendor?',
      existing_vendor: 'Existing vendor', new_vendor: 'New vendor',
      back: 'Back', yes: 'Yes', no: 'No', confirm: 'Confirm', again: 'Say again', edit: 'Type instead', skip: 'Skip',
      cancel: 'Cancel', save: 'Save', close: 'Close', continue: 'Continue', logout: 'Log out', language: 'Language',
      help: 'Help', loading: 'Loading…', optional: '(optional)', send: 'Send', apply: 'Apply', change_lang: 'Change language',
      st_idle: 'Tap the mic and speak', st_listening: 'Listening…', st_processing: 'Processing…',
      st_confirm: 'Waiting for your confirmation', st_saved: 'Saved successfully', st_error: 'Something went wrong',
      tap_speak: 'Tap to speak', tap_stop: 'Tap to stop',
      heard: 'I heard', heard_confirm: 'I heard: {x}. Is this correct?', type_here: 'Type here', type_mobile: 'Or type your 10-digit mobile number',
      no_tts: 'Voice reply is not available for this language on this device. Please read the text on screen.',
      mic_denied: 'Microphone permission was denied. Allow it in your browser settings, or type instead.',
      mic_none: 'No microphone found. Please type instead.',
      mic_unsupported: 'This browser cannot record voice. Use Chrome or Edge, or type instead.',
      reg_title: 'New vendor registration', step_of: 'Step {n} of {m}',
      q_name: 'Please say your full name.', q_mobile: 'Please say your mobile number.',
      q_shop: 'Please say your shop or business name.',
      q_biztype: 'What type of business do you run? Kirana shop, vegetable shop, fruit shop, general store, street vendor, or other.',
      q_lang: 'Your language is {lang}. Keep it?', q_address: 'Where is your shop? You can skip this.',
      q_upi: 'Please say your UPI ID. You can skip this.', q_gstin: 'If you have a GST number, please say it. Otherwise skip.',
      q_pin: 'Now type a 4-digit PIN on the screen. Never say your PIN aloud.',
      pin_label: 'Choose a 4-digit PIN', pin2_label: 'Type the PIN again', pin_mismatch: 'The two PINs do not match.',
      pin_note: 'The PIN is typed, never spoken, and is stored securely.', create_account: 'Create my account',
      review_title: 'Please check your details', creating: 'Creating your account…',
      f_name: 'Name', f_mobile: 'Mobile', f_shop: 'Shop', f_biztype: 'Business type', f_lang: 'Language',
      f_address: 'Location', f_upi: 'UPI ID', f_gstin: 'GSTIN',
      biz_kirana: 'Kirana shop', biz_vegetable: 'Vegetable shop', biz_fruit: 'Fruit shop', biz_general: 'General store',
      biz_street: 'Street vendor', biz_other: 'Other small business',
      login_title: 'Vendor login', q_login_id: 'Please say your registered name or mobile number.',
      q_login_mobile: 'Several vendors share that name. Please say your mobile number.',
      acct_ask: 'Is this your account?', not_me: 'No, try again', enter_pin: 'Enter your 4-digit PIN', login_btn: 'Log in',
      forgot_pin: 'Forgot PIN?', recovery_unavailable: 'PIN recovery by mobile OTP is not set up yet. Please contact support or register again with a new mobile number.',
      session_expired: 'Your session expired. Please log in again.',
      hello: 'Hello, {name}', sec_voice: 'Voice assistant', sec_charts: 'Sales and expenses', sec_recent: 'Recent transactions',
      sec_khata: 'Customer Khata Book', sec_reports: 'Reports', sec_help: 'What can I say?',
      tab_today: 'Today', tab_week: 'This week', tab_month: 'This month', tab_custom: 'Choose dates', from: 'From', to: 'To',
      c_sales: 'Total sales', c_cash: 'Cash received', c_upi: 'UPI received', c_expenses: 'Expenses', c_purchases: 'Purchases',
      c_credit: 'Credit given', c_repaid: 'Credit collected', c_outstanding: 'Customers owe you', c_profit: 'Estimated profit',
      c_note: 'Cash and UPI include money collected from earlier credit. Credit given is not counted as cash.',
      outstanding_note: 'Customers owe you is the total today, not only for this period.',
      profit_how_title: 'How is profit estimated?',
      profit_how: 'Estimated profit = total sales − expenses. Money customers pay back later is not a new sale. Credit sales count as sales when given, even if the money is not received yet. Because the cost of the goods you sold is not recorded, this is an estimate, not exact profit.',
      incl_purchases: 'Also subtract purchases', glance_title: 'Daily, weekly, monthly',
      th_period: 'Period', th_sales: 'Sales', th_expenses: 'Expenses', th_profit: 'Profit', th_received: 'Received',
      p_today: 'today', p_yesterday: 'yesterday', p_week: 'this week', p_month: 'this month', p_all: 'in total',
      ch_split: 'How money came in',
      search: 'Search', all_types: 'All types', no_tx: 'No transactions yet. Tap the microphone and say, for example: "I sold goods worth 500 rupees".',
      tx_cash_sale: 'Cash sale', tx_upi_sale: 'UPI sale', tx_credit_sale: 'Credit sale', tx_expense: 'Expense',
      tx_purchase: 'Purchase', tx_credit_repayment: 'Repayment',
      th_date: 'Date', th_type: 'Type', th_detail: 'Details', th_amount: 'Amount', th_status: 'Status',
      m_cash: 'Cash', m_upi: 'UPI', m_credit: 'Credit', reversed: 'Cancelled', reverse: 'Cancel entry', reverse_ask: 'Cancel this entry? The record stays in history as cancelled.',
      reverse_reason: 'Reason (optional)', receipt_btn: 'Receipt', reversed_done: 'Entry cancelled.',
      add_customer: 'Add customer', cust_name: 'Customer name', cust_mobile: 'Mobile (optional)', no_customers: 'No customers yet. Credit sales add customers automatically.',
      owes: 'Owes', settled: 'Settled', ledger_title: 'Customer ledger', l_sales: 'Total purchases', l_credit: 'Credit given',
      l_paid: 'Paid at sale', l_repaid: 'Repayments', l_balance: 'Balance', repay_title: 'Record a repayment', amount: 'Amount (₹)',
      method: 'Paid by', record_repay: 'Record repayment', repay_ask: 'Record a repayment of {amount} from {name}?',
      statement: 'Statement', reminder: 'Send reminder', reminder_msg: 'Hello {name}, a gentle reminder from {shop}: you have {amount} pending. Thank you!', copied: 'Reminder copied.',
      daily_close: 'Daily closing report', export_csv: 'Download CSV', export_pdf: 'Download PDF', print: 'Print', download: 'Download',
      rcp_title: 'Receipt', rcp_normal: 'Normal receipt', rcp_gst: 'GST tax invoice',
      rcp_normal_note: 'A simple payment receipt. It is not a GST invoice.',
      rcp_gst_note: 'A GST invoice needs correct tax details. We never guess rates or codes. Please confirm them with an accountant.',
      gst_hsn: 'HSN/SAC code (4–8 digits)', gst_rate: 'GST rate (%)', gst_pos: 'Place of supply (state)', gst_incl: 'Is the amount already including GST?',
      gst_gstin: 'Your GSTIN', gst_addr: 'Your shop address', gst_cgstin: 'Customer GSTIN (optional)',
      gst_missing: 'Please provide: {items}', gen_receipt: 'Create receipt', preview: 'Preview',
      mf_gstin: 'your GSTIN', mf_address: 'shop address', mf_hsn_sac: 'HSN/SAC code', mf_gst_rate: 'GST rate', mf_place_of_supply: 'place of supply',
      mf_tax_inclusive: 'whether amount includes GST', mf_customer_gstin: 'valid customer GSTIN',
      help_1: '"I sold goods worth 500 rupees." (cash or UPI)', help_2: '"I gave Ramesh goods worth 300 rupees on credit."',
      help_3: '"Sita bought goods worth 500 but paid only 200."', help_4: '"Ramesh paid me 100 rupees."',
      help_5: '"I spent 100 rupees on transport."', help_6: '"How much did I sell today?" "Who owes me money?" "Show Ramesh\'s balance."',
      help_7: '"Generate a receipt for Ramesh\'s last transaction."', help_8: 'You can speak in Telugu, Hindi, English or a mix.',
      a_placeholder: 'Or type here, e.g. "Ramesh paid 100 rupees"', a_hint: 'Tap the big microphone and speak.',
      a_you_said: 'You said', a_edit_send: 'Wrong? Edit below and send again.',
      cf_cash_sale: 'Record a cash sale of {amount}?', cf_upi_sale: 'Record a UPI sale of {amount}?',
      cf_credit_sale: 'Record a credit sale of {amount} to {customer}. Paid now: {received}. Credit: {credit}.',
      cf_expense: 'Record an expense of {amount}?', cf_purchase: 'Record a purchase of {amount}?',
      cf_credit_repayment: 'Record {amount} received from {customer}?', cf_save_q: 'Shall I save this?',
      cf_save: 'Yes, save', cf_method: 'Payment method',
      w_duplicate: 'A similar entry was saved a few minutes ago. Save only if this is a new one.',
      w_similar: 'Matched "{heard}" to existing customer {name}.', w_overpay: 'This is more than the customer owes ({balance}).',
      w_new_customer: 'New customer "{name}" will be added.', w_assumed: 'Payment method was not mentioned: assumed. Please check.',
      saved_msg: 'Saved: {text}.', saved_bal: '{name} now owes {balance}.', cancelled: 'Cancelled. Nothing was saved.',
      refused: 'I can help only with your business records, sales, expenses and customer accounts.',
      unclear: 'Sorry, I did not understand. Please say it again, for example: "I sold goods worth 500 rupees".',
      ask_amount: 'What is the amount in rupees?', ask_customer: 'Which customer is this for?',
      received_more: 'The amount received is more than the sale amount. Please say the amounts again.',
      cust_not_found: 'I could not find a customer named {name}. Please say the name again, or add the customer first.',
      ans_sales: 'Your sales {period}: {amount}.', ans_expenses: 'Your expenses {period}: {amount}.',
      ans_purchases: 'Your purchases {period}: {amount}.', ans_profit: 'Estimated profit {period}: {profit} (sales {sales} minus expenses {expenses}).',
      ans_received: 'Money received {period}: {total} (cash {cash}, UPI {upi}).',
      ans_summary: 'Summary {period}: sales {sales}, received {received}, expenses {expenses}, estimated profit {profit}. Customers owe you {pending}.',
      ans_pending: 'Customers owe you {total} in total ({count} customers).', ans_none_owe: 'No customer owes you money right now.',
      ans_cust_bal: '{name} owes you {amount}.', ans_cust_clear: '{name} has nothing pending.',
      ans_recent: 'Your recent transactions:', ans_recent_none: 'There are no transactions yet.',
      no_txn_found: 'I could not find a matching transaction.', gst_sales_only: 'A GST invoice can be made only for a sale.',
      receipt_ready: 'Your receipt is ready.', need_gst: 'A GST invoice needs more details. Please fill them in.',
      e_generic: 'Something went wrong. Please try again.', e_csrf: 'Security check failed. Please refresh the page.',
      e_auth: 'Your session has expired. Please log in again.', e_name: 'Please give a valid name.',
      e_mobile: 'Please give a valid 10-digit mobile number.', e_pin: 'The PIN must be exactly 4 digits.',
      e_required: 'Some required details are missing.', e_dup_mobile: 'This mobile number is already registered. Please log in.',
      e_login: 'Wrong PIN. Please try again.', e_locked: 'Too many attempts. Please wait a few minutes and try again.',
      e_no_account: 'No account found. Check the name or number, or register as a new vendor.',
      e_stt_cfg: 'Voice recognition is not set up on the server. Please type instead.', e_stt_fail: 'Could not understand the audio right now. Please try again.',
      e_stt_empty: 'I could not hear anything. Please speak clearly and try again.', e_audio: 'The recording is too large.',
      e_ai_cfg: 'The assistant is not set up on the server.', e_ai_fail: 'The assistant is busy. Please try again.',
      e_ai_rate: 'Too many requests. Please wait a moment.', e_db: 'Cannot reach the database. Check your internet and try again.',
      e_notfound: 'Record not found.', e_draft: 'This entry expired. Please say it again.', e_amount: 'I could not understand the amount.',
      e_future: 'The date cannot be in the future.', e_offline: 'No internet connection. Please check and try again.',
      e_invalid: 'Some details are not valid.', e_biztype: 'I could not tell the business type. Please tap one below.',
      e_upi: 'That does not look like a valid UPI ID (for example name@bank).', e_gstin: 'That is not a valid 15-character GSTIN.',
      e_dup_customer: 'This customer already exists.', e_already_reversed: 'This entry is already cancelled.',
      e_receipt_type: 'A receipt cannot be made for this kind of entry.', e_gst_missing: 'Some GST details are missing.',
    },

    hi: {
      tagline: 'आपका व्यापार, आपकी भाषा, आपका सहायक।',
      choose_lang: 'अपनी भाषा चुनें', who_are_you: 'आप पुराने व्यापारी हैं या नए व्यापारी?',
      existing_vendor: 'पुराने व्यापारी', new_vendor: 'नए व्यापारी',
      back: 'पीछे', yes: 'हाँ', no: 'नहीं', confirm: 'पुष्टि करें', again: 'फिर से बोलें', edit: 'टाइप करें', skip: 'छोड़ें',
      cancel: 'रद्द करें', save: 'सेव करें', close: 'बंद करें', continue: 'आगे बढ़ें', logout: 'लॉग आउट', language: 'भाषा',
      help: 'मदद', loading: 'लोड हो रहा है…', optional: '(वैकल्पिक)', send: 'भेजें', apply: 'लागू करें', change_lang: 'भाषा बदलें',
      st_idle: 'माइक दबाकर बोलें', st_listening: 'सुन रहा हूँ…', st_processing: 'प्रोसेस हो रहा है…',
      st_confirm: 'आपकी पुष्टि का इंतज़ार है', st_saved: 'सफलतापूर्वक सेव हुआ', st_error: 'कुछ गड़बड़ हुई',
      tap_speak: 'बोलने के लिए दबाएँ', tap_stop: 'रोकने के लिए दबाएँ',
      heard: 'मैंने सुना', heard_confirm: 'मैंने सुना: {x}। क्या यह सही है?', type_here: 'यहाँ टाइप करें', type_mobile: 'या अपना 10 अंकों का मोबाइल नंबर टाइप करें',
      no_tts: 'इस फ़ोन/कंप्यूटर पर इस भाषा की आवाज़ उपलब्ध नहीं है। कृपया स्क्रीन पर लिखा पढ़ें।',
      mic_denied: 'माइक्रोफ़ोन की अनुमति नहीं मिली। ब्राउज़र सेटिंग में अनुमति दें, या टाइप करें।',
      mic_none: 'माइक्रोफ़ोन नहीं मिला। कृपया टाइप करें।',
      mic_unsupported: 'यह ब्राउज़र आवाज़ रिकॉर्ड नहीं कर सकता। Chrome या Edge इस्तेमाल करें, या टाइप करें।',
      reg_title: 'नए व्यापारी का पंजीकरण', step_of: 'चरण {n} / {m}',
      q_name: 'कृपया अपना पूरा नाम बोलिए।', q_mobile: 'कृपया अपना मोबाइल नंबर बोलिए।',
      q_shop: 'कृपया अपनी दुकान या व्यापार का नाम बोलिए।',
      q_biztype: 'आपका कैसा व्यापार है? किराना, सब्ज़ी, फल, जनरल स्टोर, ठेला या अन्य।',
      q_lang: 'आपकी भाषा {lang} है। क्या इसे रखें?', q_address: 'आपकी दुकान कहाँ है? चाहें तो छोड़ सकते हैं।',
      q_upi: 'कृपया अपनी UPI आईडी बोलिए। चाहें तो छोड़ सकते हैं।', q_gstin: 'अगर आपके पास GST नंबर है तो बोलिए, वरना छोड़ दीजिए।',
      q_pin: 'अब स्क्रीन पर 4 अंकों का पिन टाइप कीजिए। पिन कभी बोलकर न बताएँ।',
      pin_label: '4 अंकों का पिन चुनें', pin2_label: 'पिन दोबारा टाइप करें', pin_mismatch: 'दोनों पिन एक जैसे नहीं हैं।',
      pin_note: 'पिन सिर्फ़ टाइप किया जाता है, बोला नहीं जाता, और सुरक्षित रखा जाता है।', create_account: 'मेरा खाता बनाएँ',
      review_title: 'कृपया अपनी जानकारी जाँचें', creating: 'खाता बन रहा है…',
      f_name: 'नाम', f_mobile: 'मोबाइल', f_shop: 'दुकान', f_biztype: 'व्यापार का प्रकार', f_lang: 'भाषा',
      f_address: 'जगह', f_upi: 'UPI आईडी', f_gstin: 'GSTIN',
      biz_kirana: 'किराना दुकान', biz_vegetable: 'सब्ज़ी की दुकान', biz_fruit: 'फल की दुकान', biz_general: 'जनरल स्टोर',
      biz_street: 'ठेला / फेरीवाला', biz_other: 'अन्य छोटा व्यापार',
      login_title: 'व्यापारी लॉगिन', q_login_id: 'कृपया अपना पंजीकृत नाम या मोबाइल नंबर बोलिए।',
      q_login_mobile: 'इस नाम के कई व्यापारी हैं। कृपया अपना मोबाइल नंबर बोलिए।',
      acct_ask: 'क्या यह आपका खाता है?', not_me: 'नहीं, फिर से', enter_pin: 'अपना 4 अंकों का पिन डालें', login_btn: 'लॉग इन',
      forgot_pin: 'पिन भूल गए?', recovery_unavailable: 'मोबाइल OTP से पिन रिकवरी अभी चालू नहीं है। कृपया सहायता से संपर्क करें या नए मोबाइल नंबर से दोबारा पंजीकरण करें।',
      session_expired: 'आपका सत्र समाप्त हो गया। कृपया फिर से लॉग इन करें।',
      hello: 'नमस्ते, {name}', sec_voice: 'आवाज़ सहायक', sec_charts: 'बिक्री और खर्च', sec_recent: 'हाल के लेन-देन',
      sec_khata: 'ग्राहक खाता बही', sec_reports: 'रिपोर्ट', sec_help: 'मैं क्या बोल सकता हूँ?',
      tab_today: 'आज', tab_week: 'इस हफ़्ते', tab_month: 'इस महीने', tab_custom: 'तारीख़ चुनें', from: 'से', to: 'तक',
      c_sales: 'कुल बिक्री', c_cash: 'नकद मिला', c_upi: 'UPI से मिला', c_expenses: 'खर्च', c_purchases: 'खरीद',
      c_credit: 'उधार दिया', c_repaid: 'उधार वसूला', c_outstanding: 'ग्राहकों से लेना बाकी', c_profit: 'अनुमानित मुनाफ़ा',
      c_note: 'नकद और UPI में पुराने उधार की वसूली भी शामिल है। उधार को नकद नहीं गिना जाता।',
      outstanding_note: 'लेना बाकी राशि आज तक की कुल राशि है, सिर्फ़ इस अवधि की नहीं।',
      profit_how_title: 'मुनाफ़ा कैसे निकाला जाता है?',
      profit_how: 'अनुमानित मुनाफ़ा = कुल बिक्री − खर्च। ग्राहक बाद में जो पैसे लौटाते हैं वह नई बिक्री नहीं है। उधार की बिक्री देते समय ही बिक्री मानी जाती है। बेचे गए माल की लागत दर्ज नहीं होती, इसलिए यह अनुमान है, सटीक मुनाफ़ा नहीं।',
      incl_purchases: 'खरीद भी घटाएँ', glance_title: 'रोज़, हफ़्ता, महीना',
      th_period: 'अवधि', th_sales: 'बिक्री', th_expenses: 'खर्च', th_profit: 'मुनाफ़ा', th_received: 'मिला',
      p_today: 'आज', p_yesterday: 'कल', p_week: 'इस हफ़्ते', p_month: 'इस महीने', p_all: 'कुल',
      ch_split: 'पैसा कैसे आया',
      search: 'खोजें', all_types: 'सभी प्रकार', no_tx: 'अभी कोई लेन-देन नहीं। माइक दबाकर बोलिए, जैसे: "मैंने 500 रुपये का सामान बेचा"।',
      tx_cash_sale: 'नकद बिक्री', tx_upi_sale: 'UPI बिक्री', tx_credit_sale: 'उधार बिक्री', tx_expense: 'खर्च',
      tx_purchase: 'खरीद', tx_credit_repayment: 'वापसी (जमा)',
      th_date: 'तारीख़', th_type: 'प्रकार', th_detail: 'विवरण', th_amount: 'रकम', th_status: 'स्थिति',
      m_cash: 'नकद', m_upi: 'UPI', m_credit: 'उधार', reversed: 'रद्द', reverse: 'एंट्री रद्द करें', reverse_ask: 'यह एंट्री रद्द करें? रिकॉर्ड इतिहास में "रद्द" के रूप में रहेगा।',
      reverse_reason: 'कारण (वैकल्पिक)', receipt_btn: 'रसीद', reversed_done: 'एंट्री रद्द हो गई।',
      add_customer: 'ग्राहक जोड़ें', cust_name: 'ग्राहक का नाम', cust_mobile: 'मोबाइल (वैकल्पिक)', no_customers: 'अभी कोई ग्राहक नहीं। उधार बिक्री से ग्राहक अपने आप जुड़ जाते हैं।',
      owes: 'बाकी', settled: 'हिसाब साफ़', ledger_title: 'ग्राहक का खाता', l_sales: 'कुल खरीद', l_credit: 'उधार दिया',
      l_paid: 'बिक्री पर चुकाया', l_repaid: 'वापसी', l_balance: 'बाकी रकम', repay_title: 'पैसे वापसी दर्ज करें', amount: 'रकम (₹)',
      method: 'भुगतान का तरीका', record_repay: 'वापसी दर्ज करें', repay_ask: '{name} से {amount} की वापसी दर्ज करें?',
      statement: 'स्टेटमेंट', reminder: 'याद दिलाएँ', reminder_msg: 'नमस्ते {name}, {shop} की ओर से याद दिलाना: आपके {amount} बाकी हैं। धन्यवाद!', copied: 'संदेश कॉपी हो गया।',
      daily_close: 'दैनिक क्लोज़िंग रिपोर्ट', export_csv: 'CSV डाउनलोड', export_pdf: 'PDF डाउनलोड', print: 'प्रिंट', download: 'डाउनलोड',
      rcp_title: 'रसीद', rcp_normal: 'सामान्य रसीद', rcp_gst: 'GST टैक्स इनवॉइस',
      rcp_normal_note: 'सामान्य भुगतान रसीद। यह GST इनवॉइस नहीं है।',
      rcp_gst_note: 'GST इनवॉइस के लिए सही टैक्स जानकारी चाहिए। हम दर या कोड का अंदाज़ा नहीं लगाते। कृपया अकाउंटेंट से पुष्टि करें।',
      gst_hsn: 'HSN/SAC कोड (4–8 अंक)', gst_rate: 'GST दर (%)', gst_pos: 'आपूर्ति का स्थान (राज्य)', gst_incl: 'क्या रकम में GST पहले से शामिल है?',
      gst_gstin: 'आपका GSTIN', gst_addr: 'आपकी दुकान का पता', gst_cgstin: 'ग्राहक का GSTIN (वैकल्पिक)',
      gst_missing: 'कृपया दें: {items}', gen_receipt: 'रसीद बनाएँ', preview: 'पूर्वावलोकन',
      mf_gstin: 'आपका GSTIN', mf_address: 'दुकान का पता', mf_hsn_sac: 'HSN/SAC कोड', mf_gst_rate: 'GST दर', mf_place_of_supply: 'आपूर्ति का स्थान',
      mf_tax_inclusive: 'रकम में GST शामिल है या नहीं', mf_customer_gstin: 'सही ग्राहक GSTIN',
      help_1: '"मैंने 500 रुपये का सामान बेचा।" (नकद या UPI)', help_2: '"मैंने रमेश को 300 रुपये का सामान उधार दिया।"',
      help_3: '"सीता ने 500 का सामान लिया पर सिर्फ़ 200 दिए।"', help_4: '"रमेश ने मुझे 100 रुपये दिए।"',
      help_5: '"मैंने ट्रांसपोर्ट पर 100 रुपये खर्च किए।"', help_6: '"आज कितनी बिक्री हुई?" "किसके पैसे बाकी हैं?" "रमेश का हिसाब दिखाओ।"',
      help_7: '"रमेश के आखिरी लेन-देन की रसीद बनाओ।"', help_8: 'आप तेलुगु, हिन्दी, अंग्रेज़ी या मिली-जुली भाषा में बोल सकते हैं।',
      a_placeholder: 'या यहाँ टाइप करें, जैसे "रमेश ने 100 रुपये दिए"', a_hint: 'बड़े माइक को दबाकर बोलिए।',
      a_you_said: 'आपने कहा', a_edit_send: 'गलत है? नीचे बदलकर फिर भेजें।',
      cf_cash_sale: '{amount} की नकद बिक्री दर्ज करें?', cf_upi_sale: '{amount} की UPI बिक्री दर्ज करें?',
      cf_credit_sale: '{customer} को {amount} की उधार बिक्री दर्ज करें। अभी चुकाया: {received}। उधार: {credit}।',
      cf_expense: '{amount} का खर्च दर्ज करें?', cf_purchase: '{amount} की खरीद दर्ज करें?',
      cf_credit_repayment: '{customer} से {amount} मिले, दर्ज करें?', cf_save_q: 'क्या मैं इसे सेव कर दूँ?',
      cf_save: 'हाँ, सेव करें', cf_method: 'भुगतान का तरीका',
      w_duplicate: 'ऐसी ही एंट्री कुछ मिनट पहले सेव हुई थी। नई हो तभी सेव करें।',
      w_similar: '"{heard}" को मौजूदा ग्राहक {name} से मिलाया गया।', w_overpay: 'यह रकम ग्राहक के बाकी ({balance}) से ज़्यादा है।',
      w_new_customer: 'नया ग्राहक "{name}" जोड़ा जाएगा।', w_assumed: 'भुगतान का तरीका नहीं बताया गया, अनुमान लगाया है। कृपया जाँचें।',
      saved_msg: 'सेव हो गया: {text}।', saved_bal: '{name} के अब {balance} बाकी हैं।', cancelled: 'रद्द किया। कुछ सेव नहीं हुआ।',
      refused: 'मैं सिर्फ़ आपके व्यापार के रिकॉर्ड, बिक्री, खर्च और ग्राहकों के खातों में मदद कर सकता हूँ।',
      unclear: 'माफ़ कीजिए, समझ नहीं आया। कृपया फिर से बोलिए, जैसे: "मैंने 500 रुपये का सामान बेचा"।',
      ask_amount: 'रकम कितने रुपये है?', ask_customer: 'यह किस ग्राहक के लिए है?',
      received_more: 'मिली रकम बिक्री की रकम से ज़्यादा है। कृपया रकम फिर से बोलिए।',
      cust_not_found: '{name} नाम का ग्राहक नहीं मिला। कृपया नाम फिर से बोलिए, या पहले ग्राहक जोड़ें।',
      ans_sales: 'आपकी बिक्री {period}: {amount}।', ans_expenses: 'आपका खर्च {period}: {amount}।',
      ans_purchases: 'आपकी खरीद {period}: {amount}।', ans_profit: 'अनुमानित मुनाफ़ा {period}: {profit} (बिक्री {sales} घटा खर्च {expenses})।',
      ans_received: 'मिली रकम {period}: {total} (नकद {cash}, UPI {upi})।',
      ans_summary: 'सारांश {period}: बिक्री {sales}, मिला {received}, खर्च {expenses}, अनुमानित मुनाफ़ा {profit}। ग्राहकों से लेना बाकी {pending}।',
      ans_pending: 'ग्राहकों से कुल {total} लेना बाकी है ({count} ग्राहक)।', ans_none_owe: 'अभी किसी ग्राहक के पैसे बाकी नहीं हैं।',
      ans_cust_bal: '{name} के {amount} बाकी हैं।', ans_cust_clear: '{name} का कुछ बाकी नहीं है।',
      ans_recent: 'आपके हाल के लेन-देन:', ans_recent_none: 'अभी कोई लेन-देन नहीं है।',
      no_txn_found: 'मुझे कोई मेल खाता लेन-देन नहीं मिला।', gst_sales_only: 'GST इनवॉइस सिर्फ़ बिक्री के लिए बन सकता है।',
      receipt_ready: 'आपकी रसीद तैयार है।', need_gst: 'GST इनवॉइस के लिए और जानकारी चाहिए। कृपया भरें।',
      e_generic: 'कुछ गड़बड़ हुई। कृपया फिर से कोशिश करें।', e_csrf: 'सुरक्षा जाँच विफल। कृपया पेज रिफ़्रेश करें।',
      e_auth: 'आपका सत्र समाप्त हो गया। कृपया फिर से लॉग इन करें।', e_name: 'कृपया सही नाम बताएँ।',
      e_mobile: 'कृपया सही 10 अंकों का मोबाइल नंबर बताएँ।', e_pin: 'पिन ठीक 4 अंकों का होना चाहिए।',
      e_required: 'कुछ ज़रूरी जानकारी छूट गई है।', e_dup_mobile: 'यह मोबाइल नंबर पहले से पंजीकृत है। कृपया लॉग इन करें।',
      e_login: 'गलत पिन। कृपया फिर से कोशिश करें।', e_locked: 'बहुत ज़्यादा कोशिशें। कृपया कुछ मिनट रुककर फिर कोशिश करें।',
      e_no_account: 'खाता नहीं मिला। नाम या नंबर जाँचें, या नए व्यापारी के रूप में पंजीकरण करें।',
      e_stt_cfg: 'सर्वर पर आवाज़ पहचान चालू नहीं है। कृपया टाइप करें।', e_stt_fail: 'अभी आवाज़ समझ नहीं आई। कृपया फिर से कोशिश करें।',
      e_stt_empty: 'कुछ सुनाई नहीं दिया। कृपया साफ़ बोलकर फिर कोशिश करें।', e_audio: 'रिकॉर्डिंग बहुत बड़ी है।',
      e_ai_cfg: 'सहायक सर्वर पर चालू नहीं है।', e_ai_fail: 'सहायक अभी व्यस्त है। कृपया फिर से कोशिश करें।',
      e_ai_rate: 'बहुत ज़्यादा अनुरोध। कृपया थोड़ी देर रुकें।', e_db: 'डेटाबेस तक नहीं पहुँच पा रहे। इंटरनेट जाँचें और फिर कोशिश करें।',
      e_notfound: 'रिकॉर्ड नहीं मिला।', e_draft: 'यह एंट्री पुरानी हो गई। कृपया फिर से बोलिए।', e_amount: 'रकम समझ नहीं आई।',
      e_future: 'तारीख़ भविष्य की नहीं हो सकती।', e_offline: 'इंटरनेट नहीं है। कृपया जाँचकर फिर कोशिश करें।',
      e_invalid: 'कुछ जानकारी सही नहीं है।', e_biztype: 'व्यापार का प्रकार समझ नहीं आया। कृपया नीचे से चुनें।',
      e_upi: 'यह सही UPI आईडी नहीं लगती (जैसे name@bank)।', e_gstin: 'यह सही 15 अक्षरों का GSTIN नहीं है।',
      e_dup_customer: 'यह ग्राहक पहले से मौजूद है।', e_already_reversed: 'यह एंट्री पहले ही रद्द है।',
      e_receipt_type: 'इस तरह की एंट्री की रसीद नहीं बन सकती।', e_gst_missing: 'GST की कुछ जानकारी छूटी है।',
    },

    te: {
      tagline: 'మీ వ్యాపారం, మీ భాష, మీ సహాయకుడు.',
      choose_lang: 'మీ భాషను ఎంచుకోండి', who_are_you: 'మీరు ఇప్పటికే ఉన్న వ్యాపారినా లేక కొత్త వ్యాపారినా?',
      existing_vendor: 'ఇప్పటికే ఉన్న వ్యాపారి', new_vendor: 'కొత్త వ్యాపారి',
      back: 'వెనుకకు', yes: 'అవును', no: 'కాదు', confirm: 'నిర్ధారించు', again: 'మళ్ళీ చెప్పండి', edit: 'టైప్ చేయండి', skip: 'దాటవేయి',
      cancel: 'రద్దు చేయి', save: 'సేవ్ చేయి', close: 'మూసివేయి', continue: 'కొనసాగించు', logout: 'లాగ్ అవుట్', language: 'భాష',
      help: 'సహాయం', loading: 'లోడ్ అవుతోంది…', optional: '(ఐచ్ఛికం)', send: 'పంపు', apply: 'వర్తింపజేయి', change_lang: 'భాష మార్చండి',
      st_idle: 'మైక్ నొక్కి మాట్లాడండి', st_listening: 'వింటున్నాను…', st_processing: 'ప్రాసెస్ చేస్తున్నాను…',
      st_confirm: 'మీ నిర్ధారణ కోసం ఎదురుచూస్తున్నాను', st_saved: 'విజయవంతంగా సేవ్ అయింది', st_error: 'ఏదో తప్పు జరిగింది',
      tap_speak: 'మాట్లాడడానికి నొక్కండి', tap_stop: 'ఆపడానికి నొక్కండి',
      heard: 'నాకు వినిపించింది', heard_confirm: 'నాకు ఇలా వినిపించింది: {x}. ఇది సరైనదేనా?', type_here: 'ఇక్కడ టైప్ చేయండి', type_mobile: 'లేదా మీ 10 అంకెల మొబైల్ నంబర్ టైప్ చేయండి',
      no_tts: 'ఈ పరికరంలో ఈ భాషకు వాయిస్ లేదు. దయచేసి స్క్రీన్‌పై ఉన్న వచనం చదవండి.',
      mic_denied: 'మైక్రోఫోన్ అనుమతి ఇవ్వలేదు. బ్రౌజర్ సెట్టింగ్‌లలో అనుమతించండి, లేదా టైప్ చేయండి.',
      mic_none: 'మైక్రోఫోన్ కనిపించలేదు. దయచేసి టైప్ చేయండి.',
      mic_unsupported: 'ఈ బ్రౌజర్ వాయిస్ రికార్డ్ చేయలేదు. Chrome లేదా Edge వాడండి, లేదా టైప్ చేయండి.',
      reg_title: 'కొత్త వ్యాపారి నమోదు', step_of: 'దశ {n} / {m}',
      q_name: 'దయచేసి మీ పూర్తి పేరు చెప్పండి.', q_mobile: 'దయచేసి మీ మొబైల్ నంబర్ చెప్పండి.',
      q_shop: 'దయచేసి మీ దుకాణం లేదా వ్యాపారం పేరు చెప్పండి.',
      q_biztype: 'మీది ఏ రకమైన వ్యాపారం? కిరాణా, కూరగాయలు, పండ్లు, జనరల్ స్టోర్, వీధి వ్యాపారి లేదా ఇతరం.',
      q_lang: 'మీ భాష {lang}. ఇదే ఉంచాలా?', q_address: 'మీ దుకాణం ఎక్కడ ఉంది? కావాలంటే దాటవేయవచ్చు.',
      q_upi: 'దయచేసి మీ UPI ఐడి చెప్పండి. కావాలంటే దాటవేయవచ్చు.', q_gstin: 'మీకు GST నంబర్ ఉంటే చెప్పండి, లేకపోతే దాటవేయండి.',
      q_pin: 'ఇప్పుడు స్క్రీన్‌పై 4 అంకెల PIN టైప్ చేయండి. PIN ను ఎప్పుడూ గట్టిగా చెప్పకండి.',
      pin_label: '4 అంకెల PIN ఎంచుకోండి', pin2_label: 'PIN మళ్ళీ టైప్ చేయండి', pin_mismatch: 'రెండు PINలు ఒకేలా లేవు.',
      pin_note: 'PIN ను టైప్ మాత్రమే చేస్తారు, చెప్పరు, మరియు సురక్షితంగా నిల్వ చేస్తారు.', create_account: 'నా ఖాతా సృష్టించు',
      review_title: 'దయచేసి మీ వివరాలు చూడండి', creating: 'ఖాతా సృష్టిస్తున్నాను…',
      f_name: 'పేరు', f_mobile: 'మొబైల్', f_shop: 'దుకాణం', f_biztype: 'వ్యాపార రకం', f_lang: 'భాష',
      f_address: 'ప్రదేశం', f_upi: 'UPI ఐడి', f_gstin: 'GSTIN',
      biz_kirana: 'కిరాణా దుకాణం', biz_vegetable: 'కూరగాయల దుకాణం', biz_fruit: 'పండ్ల దుకాణం', biz_general: 'జనరల్ స్టోర్',
      biz_street: 'వీధి వ్యాపారి', biz_other: 'ఇతర చిన్న వ్యాపారం',
      login_title: 'వ్యాపారి లాగిన్', q_login_id: 'దయచేసి మీ నమోదైన పేరు లేదా మొబైల్ నంబర్ చెప్పండి.',
      q_login_mobile: 'ఆ పేరుతో చాలా మంది ఉన్నారు. దయచేసి మీ మొబైల్ నంబర్ చెప్పండి.',
      acct_ask: 'ఇది మీ ఖాతానా?', not_me: 'కాదు, మళ్ళీ ప్రయత్నిస్తాను', enter_pin: 'మీ 4 అంకెల PIN ఇవ్వండి', login_btn: 'లాగిన్',
      forgot_pin: 'PIN మర్చిపోయారా?', recovery_unavailable: 'మొబైల్ OTP ద్వారా PIN తిరిగి పొందడం ఇంకా అందుబాటులో లేదు. దయచేసి సహాయం కోసం సంప్రదించండి లేదా కొత్త మొబైల్ నంబర్‌తో మళ్ళీ నమోదు చేసుకోండి.',
      session_expired: 'మీ సెషన్ ముగిసింది. దయచేసి మళ్ళీ లాగిన్ అవ్వండి.',
      hello: 'నమస్కారం, {name}', sec_voice: 'వాయిస్ సహాయకుడు', sec_charts: 'అమ్మకాలు మరియు ఖర్చులు', sec_recent: 'ఇటీవలి లావాదేవీలు',
      sec_khata: 'కస్టమర్ ఖాతా పుస్తకం', sec_reports: 'నివేదికలు', sec_help: 'నేను ఏమి చెప్పవచ్చు?',
      tab_today: 'ఈ రోజు', tab_week: 'ఈ వారం', tab_month: 'ఈ నెల', tab_custom: 'తేదీలు ఎంచుకోండి', from: 'నుండి', to: 'వరకు',
      c_sales: 'మొత్తం అమ్మకాలు', c_cash: 'నగదు వచ్చింది', c_upi: 'UPI ద్వారా వచ్చింది', c_expenses: 'ఖర్చులు', c_purchases: 'కొనుగోళ్లు',
      c_credit: 'అప్పు ఇచ్చింది', c_repaid: 'అప్పు వసూలు', c_outstanding: 'కస్టమర్లు ఇవ్వాల్సింది', c_profit: 'అంచనా లాభం',
      c_note: 'నగదు, UPI లో పాత అప్పుల వసూళ్లు కూడా ఉంటాయి. అప్పును నగదుగా లెక్కించరు.',
      outstanding_note: 'కస్టమర్లు ఇవ్వాల్సిన మొత్తం ఈ రోజు వరకు మొత్తం, ఈ కాలానికి మాత్రమే కాదు.',
      profit_how_title: 'లాభం ఎలా అంచనా వేస్తారు?',
      profit_how: 'అంచనా లాభం = మొత్తం అమ్మకాలు − ఖర్చులు. కస్టమర్లు తర్వాత తిరిగి ఇచ్చే డబ్బు కొత్త అమ్మకం కాదు. అప్పు అమ్మకాలు ఇచ్చినప్పుడే అమ్మకంగా లెక్కిస్తారు. అమ్మిన సరుకు ఖరీదు నమోదు కాదు కాబట్టి ఇది అంచనా మాత్రమే, ఖచ్చితమైన లాభం కాదు.',
      incl_purchases: 'కొనుగోళ్లు కూడా తీసివేయి', glance_title: 'రోజు, వారం, నెల',
      th_period: 'కాలం', th_sales: 'అమ్మకాలు', th_expenses: 'ఖర్చులు', th_profit: 'లాభం', th_received: 'వచ్చింది',
      p_today: 'ఈ రోజు', p_yesterday: 'నిన్న', p_week: 'ఈ వారం', p_month: 'ఈ నెల', p_all: 'మొత్తం',
      ch_split: 'డబ్బు ఎలా వచ్చింది',
      search: 'వెతకండి', all_types: 'అన్ని రకాలు', no_tx: 'ఇంకా లావాదేవీలు లేవు. మైక్ నొక్కి ఇలా చెప్పండి: "నేను 500 రూపాయల సరుకు అమ్మాను".',
      tx_cash_sale: 'నగదు అమ్మకం', tx_upi_sale: 'UPI అమ్మకం', tx_credit_sale: 'అప్పు అమ్మకం', tx_expense: 'ఖర్చు',
      tx_purchase: 'కొనుగోలు', tx_credit_repayment: 'తిరిగి చెల్లింపు',
      th_date: 'తేదీ', th_type: 'రకం', th_detail: 'వివరాలు', th_amount: 'మొత్తం', th_status: 'స్థితి',
      m_cash: 'నగదు', m_upi: 'UPI', m_credit: 'అప్పు', reversed: 'రద్దు', reverse: 'ఎంట్రీ రద్దు చేయి', reverse_ask: 'ఈ ఎంట్రీ రద్దు చేయాలా? రికార్డు చరిత్రలో "రద్దు"గా ఉంటుంది.',
      reverse_reason: 'కారణం (ఐచ్ఛికం)', receipt_btn: 'రసీదు', reversed_done: 'ఎంట్రీ రద్దు అయింది.',
      add_customer: 'కస్టమర్‌ను చేర్చు', cust_name: 'కస్టమర్ పేరు', cust_mobile: 'మొబైల్ (ఐచ్ఛికం)', no_customers: 'ఇంకా కస్టమర్లు లేరు. అప్పు అమ్మకాలతో కస్టమర్లు ఆటోమేటిక్‌గా చేరతారు.',
      owes: 'ఇవ్వాల్సింది', settled: 'లెక్క సరి', ledger_title: 'కస్టమర్ ఖాతా', l_sales: 'మొత్తం కొనుగోళ్లు', l_credit: 'అప్పు ఇచ్చింది',
      l_paid: 'అమ్మకం సమయంలో చెల్లించింది', l_repaid: 'తిరిగి చెల్లింపులు', l_balance: 'బాకీ', repay_title: 'తిరిగి చెల్లింపు నమోదు', amount: 'మొత్తం (₹)',
      method: 'చెల్లింపు పద్ధతి', record_repay: 'చెల్లింపు నమోదు చేయి', repay_ask: '{name} నుండి {amount} చెల్లింపు నమోదు చేయాలా?',
      statement: 'స్టేట్‌మెంట్', reminder: 'గుర్తు చేయి', reminder_msg: 'నమస్కారం {name}, {shop} నుండి చిన్న గుర్తింపు: మీరు {amount} ఇవ్వాల్సి ఉంది. ధన్యవాదాలు!', copied: 'సందేశం కాపీ అయింది.',
      daily_close: 'రోజువారీ ముగింపు నివేదిక', export_csv: 'CSV డౌన్‌లోడ్', export_pdf: 'PDF డౌన్‌లోడ్', print: 'ప్రింట్', download: 'డౌన్‌లోడ్',
      rcp_title: 'రసీదు', rcp_normal: 'సాధారణ రసీదు', rcp_gst: 'GST పన్ను ఇన్వాయిస్',
      rcp_normal_note: 'సాధారణ చెల్లింపు రసీదు. ఇది GST ఇన్వాయిస్ కాదు.',
      rcp_gst_note: 'GST ఇన్వాయిస్‌కు సరైన పన్ను వివరాలు కావాలి. మేము రేట్లు, కోడ్‌లు ఊహించము. దయచేసి అకౌంటెంట్‌తో నిర్ధారించుకోండి.',
      gst_hsn: 'HSN/SAC కోడ్ (4–8 అంకెలు)', gst_rate: 'GST రేటు (%)', gst_pos: 'సరఫరా స్థలం (రాష్ట్రం)', gst_incl: 'మొత్తంలో GST ఇప్పటికే కలిసి ఉందా?',
      gst_gstin: 'మీ GSTIN', gst_addr: 'మీ దుకాణం చిరునామా', gst_cgstin: 'కస్టమర్ GSTIN (ఐచ్ఛికం)',
      gst_missing: 'దయచేసి ఇవ్వండి: {items}', gen_receipt: 'రసీదు తయారు చేయి', preview: 'ప్రివ్యూ',
      mf_gstin: 'మీ GSTIN', mf_address: 'దుకాణం చిరునామా', mf_hsn_sac: 'HSN/SAC కోడ్', mf_gst_rate: 'GST రేటు', mf_place_of_supply: 'సరఫరా స్థలం',
      mf_tax_inclusive: 'మొత్తంలో GST ఉందా లేదా', mf_customer_gstin: 'సరైన కస్టమర్ GSTIN',
      help_1: '"నేను 500 రూపాయల సరుకు అమ్మాను." (నగదు లేదా UPI)', help_2: '"రమేష్‌కు 300 రూపాయల సరుకు అప్పుగా ఇచ్చాను."',
      help_3: '"సీత 500 రూపాయల సరుకు తీసుకుంది కానీ 200 మాత్రమే ఇచ్చింది."', help_4: '"రమేష్ నాకు 100 రూపాయలు ఇచ్చాడు."',
      help_5: '"రవాణాకు 100 రూపాయలు ఖర్చు చేశాను."', help_6: '"ఈ రోజు ఎంత అమ్మాను?" "ఎవరు నాకు డబ్బు ఇవ్వాలి?" "రమేష్ బాకీ చూపించు."',
      help_7: '"రమేష్ చివరి లావాదేవీకి రసీదు ఇవ్వు."', help_8: 'మీరు తెలుగు, హిందీ, ఇంగ్లీష్ లేదా కలిపి మాట్లాడవచ్చు.',
      a_placeholder: 'లేదా ఇక్కడ టైప్ చేయండి, ఉదా. "రమేష్ 100 రూపాయలు ఇచ్చాడు"', a_hint: 'పెద్ద మైక్ నొక్కి మాట్లాడండి.',
      a_you_said: 'మీరు చెప్పింది', a_edit_send: 'తప్పా? కింద సరిచేసి మళ్ళీ పంపండి.',
      cf_cash_sale: '{amount} నగదు అమ్మకం నమోదు చేయాలా?', cf_upi_sale: '{amount} UPI అమ్మకం నమోదు చేయాలా?',
      cf_credit_sale: '{customer}కు {amount} అప్పు అమ్మకం నమోదు చేయాలా? ఇప్పుడు చెల్లించింది: {received}. అప్పు: {credit}.',
      cf_expense: '{amount} ఖర్చు నమోదు చేయాలా?', cf_purchase: '{amount} కొనుగోలు నమోదు చేయాలా?',
      cf_credit_repayment: '{customer} నుండి {amount} వచ్చింది, నమోదు చేయాలా?', cf_save_q: 'ఇది సేవ్ చేయమంటారా?',
      cf_save: 'అవును, సేవ్ చేయి', cf_method: 'చెల్లింపు పద్ధతి',
      w_duplicate: 'ఇలాంటి ఎంట్రీ కొన్ని నిమిషాల క్రితమే సేవ్ అయింది. ఇది కొత్తదైతేనే సేవ్ చేయండి.',
      w_similar: '"{heard}" ను ఉన్న కస్టమర్ {name} తో సరిపోల్చాను.', w_overpay: 'ఇది కస్టమర్ ఇవ్వాల్సిన మొత్తం ({balance}) కంటే ఎక్కువ.',
      w_new_customer: 'కొత్త కస్టమర్ "{name}" చేరుతారు.', w_assumed: 'చెల్లింపు పద్ధతి చెప్పలేదు, ఊహించాను. దయచేసి చూడండి.',
      saved_msg: 'సేవ్ అయింది: {text}.', saved_bal: '{name} ఇప్పుడు {balance} ఇవ్వాల్సి ఉంది.', cancelled: 'రద్దు చేశాను. ఏదీ సేవ్ కాలేదు.',
      refused: 'నేను మీ వ్యాపార రికార్డులు, అమ్మకాలు, ఖర్చులు, కస్టమర్ ఖాతాలలో మాత్రమే సహాయం చేయగలను.',
      unclear: 'క్షమించండి, అర్థం కాలేదు. దయచేసి మళ్ళీ చెప్పండి, ఉదా: "నేను 500 రూపాయల సరుకు అమ్మాను".',
      ask_amount: 'మొత్తం ఎన్ని రూపాయలు?', ask_customer: 'ఇది ఏ కస్టమర్ కోసం?',
      received_more: 'వచ్చిన మొత్తం అమ్మకం మొత్తం కంటే ఎక్కువ. దయచేసి మొత్తాలు మళ్ళీ చెప్పండి.',
      cust_not_found: '{name} అనే కస్టమర్ కనిపించలేదు. దయచేసి పేరు మళ్ళీ చెప్పండి, లేదా ముందు కస్టమర్‌ను చేర్చండి.',
      ans_sales: 'మీ అమ్మకాలు {period}: {amount}.', ans_expenses: 'మీ ఖర్చులు {period}: {amount}.',
      ans_purchases: 'మీ కొనుగోళ్లు {period}: {amount}.', ans_profit: 'అంచనా లాభం {period}: {profit} (అమ్మకాలు {sales} మైనస్ ఖర్చులు {expenses}).',
      ans_received: 'వచ్చిన డబ్బు {period}: {total} (నగదు {cash}, UPI {upi}).',
      ans_summary: 'సారాంశం {period}: అమ్మకాలు {sales}, వచ్చింది {received}, ఖర్చులు {expenses}, అంచనా లాభం {profit}. కస్టమర్లు ఇవ్వాల్సింది {pending}.',
      ans_pending: 'కస్టమర్లు మొత్తం {total} ఇవ్వాల్సి ఉంది ({count} మంది).', ans_none_owe: 'ప్రస్తుతం ఏ కస్టమర్ మీకు డబ్బు ఇవ్వాల్సిన అవసరం లేదు.',
      ans_cust_bal: '{name} మీకు {amount} ఇవ్వాల్సి ఉంది.', ans_cust_clear: '{name} ఏమీ ఇవ్వాల్సిన అవసరం లేదు.',
      ans_recent: 'మీ ఇటీవలి లావాదేవీలు:', ans_recent_none: 'ఇంకా లావాదేవీలు లేవు.',
      no_txn_found: 'సరిపోయే లావాదేవీ కనిపించలేదు.', gst_sales_only: 'GST ఇన్వాయిస్ అమ్మకానికి మాత్రమే తయారు చేయవచ్చు.',
      receipt_ready: 'మీ రసీదు సిద్ధంగా ఉంది.', need_gst: 'GST ఇన్వాయిస్‌కు మరిన్ని వివరాలు కావాలి. దయచేసి నింపండి.',
      e_generic: 'ఏదో తప్పు జరిగింది. దయచేసి మళ్ళీ ప్రయత్నించండి.', e_csrf: 'భద్రతా తనిఖీ విఫలమైంది. దయచేసి పేజీని రిఫ్రెష్ చేయండి.',
      e_auth: 'మీ సెషన్ ముగిసింది. దయచేసి మళ్ళీ లాగిన్ అవ్వండి.', e_name: 'దయచేసి సరైన పేరు చెప్పండి.',
      e_mobile: 'దయచేసి సరైన 10 అంకెల మొబైల్ నంబర్ చెప్పండి.', e_pin: 'PIN సరిగ్గా 4 అంకెలు ఉండాలి.',
      e_required: 'కొన్ని అవసరమైన వివరాలు లేవు.', e_dup_mobile: 'ఈ మొబైల్ నంబర్ ఇప్పటికే నమోదైంది. దయచేసి లాగిన్ అవ్వండి.',
      e_login: 'తప్పు PIN. దయచేసి మళ్ళీ ప్రయత్నించండి.', e_locked: 'చాలా ప్రయత్నాలు జరిగాయి. కొన్ని నిమిషాలు ఆగి మళ్ళీ ప్రయత్నించండి.',
      e_no_account: 'ఖాతా కనిపించలేదు. పేరు లేదా నంబర్ చూడండి, లేదా కొత్త వ్యాపారిగా నమోదు చేసుకోండి.',
      e_stt_cfg: 'సర్వర్‌లో వాయిస్ గుర్తింపు సెటప్ కాలేదు. దయచేసి టైప్ చేయండి.', e_stt_fail: 'ఇప్పుడు ఆడియో అర్థం కాలేదు. దయచేసి మళ్ళీ ప్రయత్నించండి.',
      e_stt_empty: 'ఏమీ వినిపించలేదు. దయచేసి స్పష్టంగా మాట్లాడి మళ్ళీ ప్రయత్నించండి.', e_audio: 'రికార్డింగ్ చాలా పెద్దదిగా ఉంది.',
      e_ai_cfg: 'సహాయకుడు సర్వర్‌లో సెటప్ కాలేదు.', e_ai_fail: 'సహాయకుడు ఇప్పుడు బిజీగా ఉన్నాడు. దయచేసి మళ్ళీ ప్రయత్నించండి.',
      e_ai_rate: 'చాలా అభ్యర్థనలు. దయచేసి కొద్దిసేపు ఆగండి.', e_db: 'డేటాబేస్‌ను చేరుకోలేకపోయాను. ఇంటర్నెట్ చూసి మళ్ళీ ప్రయత్నించండి.',
      e_notfound: 'రికార్డు కనిపించలేదు.', e_draft: 'ఈ ఎంట్రీ గడువు ముగిసింది. దయచేసి మళ్ళీ చెప్పండి.', e_amount: 'మొత్తం అర్థం కాలేదు.',
      e_future: 'తేదీ భవిష్యత్తులో ఉండకూడదు.', e_offline: 'ఇంటర్నెట్ లేదు. దయచేసి చూసి మళ్ళీ ప్రయత్నించండి.',
      e_invalid: 'కొన్ని వివరాలు సరిగా లేవు.', e_biztype: 'వ్యాపార రకం అర్థం కాలేదు. దయచేసి కింద ఒకటి నొక్కండి.',
      e_upi: 'ఇది సరైన UPI ఐడి లాగా లేదు (ఉదా. name@bank).', e_gstin: 'ఇది సరైన 15 అక్షరాల GSTIN కాదు.',
      e_dup_customer: 'ఈ కస్టమర్ ఇప్పటికే ఉన్నారు.', e_already_reversed: 'ఈ ఎంట్రీ ఇప్పటికే రద్దు అయింది.',
      e_receipt_type: 'ఈ రకమైన ఎంట్రీకి రసీదు తయారు చేయలేము.', e_gst_missing: 'కొన్ని GST వివరాలు లేవు.',
    },
  };

  /* ---------- language state ---------- */
  const body = document.body;
  let stored = null;
  try { stored = localStorage.getItem('vm_lang'); } catch (e) { /* storage blocked */ }
  VM.lang = VM.LANGS[body.dataset.lang] ? body.dataset.lang : (VM.LANGS[stored] ? stored : 'en');
  VM.langChosen = !!(VM.LANGS[body.dataset.lang] || VM.LANGS[stored]);
  VM.setLangLocal = function (l) {
    VM.lang = l;
    try { localStorage.setItem('vm_lang', l); } catch (e) { /* ignore */ }
    document.documentElement.lang = l;
  };
  if (VM.langChosen) VM.setLangLocal(VM.lang);

  VM.has = (k) => Object.prototype.hasOwnProperty.call(I18N.en, k);
  VM.t = function (k, p) {
    let s = (I18N[VM.lang] && I18N[VM.lang][k]);
    if (s === undefined) s = I18N.en[k];
    if (s === undefined) return k;
    return p ? s.replace(/\{(\w+)\}/g, (m, n) => (p[n] !== undefined ? p[n] : m)) : s;
  };
  VM.applyI18n = function (root) {
    (root || document).querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = VM.t(el.dataset.i18n); });
    (root || document).querySelectorAll('[data-i18n-ph]').forEach((el) => { el.placeholder = VM.t(el.dataset.i18nPh); });
    (root || document).querySelectorAll('[data-i18n-title]').forEach((el) => { el.title = VM.t(el.dataset.i18nTitle); el.setAttribute('aria-label', el.title); });
  };

  /* ---------- helpers ---------- */
  VM.esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  VM.uid = () => Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, '0')).join('');
  VM.csrf = () => (document.querySelector('meta[name=csrf-token]') || {}).content || '';

  class VMError extends Error {
    constructor(code, status, data) { super(code); this.code = code; this.status = status; this.data = data; }
  }
  VM.Error = VMError;

  VM.errMsg = function (e) {
    const code = (e && e.code) || 'generic';
    if (VM.has('e_' + code)) return VM.t('e_' + code);
    if (VM.has(code)) return VM.t(code);            // mic_denied, mic_none, ...
    return VM.t('e_generic');
  };

  VM.api = async function (path, opt) {
    opt = opt || {};
    const o = { method: opt.method || 'GET', credentials: 'same-origin', headers: { 'X-CSRF-Token': VM.csrf(), Accept: 'application/json' } };
    if (opt.form) o.body = opt.form;
    else if (opt.body !== undefined) { o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(opt.body); }
    let res;
    try { res = await fetch(path, o); } catch (e) { throw new VMError('offline', 0); }
    let data = null;
    if ((res.headers.get('content-type') || '').includes('json')) data = await res.json().catch(() => null);
    if (!res.ok) {
      const code = (data && data.error) || 'generic';
      if (res.status === 401 && code === 'auth' && document.body.dataset.page === 'dashboard') {
        location.href = '/login?expired=1';
      }
      throw new VMError(code, res.status, data);
    }
    return data;
  };

  VM.toast = function (msg, type) {
    let el = document.getElementById('toast');
    if (!el) { el = document.createElement('div'); el.id = 'toast'; el.setAttribute('role', 'status'); document.body.appendChild(el); }
    el.textContent = msg; el.className = 'show ' + (type || '');
    clearTimeout(VM._tt); VM._tt = setTimeout(() => { el.className = ''; }, 4500);
  };

  VM.confirmDialog = function (o) {
    return new Promise((resolve) => {
      const d = document.createElement('dialog');
      d.className = 'dlg small';
      d.innerHTML = `<p class="dlg-msg">${VM.esc(o.msg)}</p>` +
        (o.reason ? `<input class="in" id="dlgReason" maxlength="120" placeholder="${VM.esc(VM.t('reverse_reason'))}">` : '') +
        `<div class="row end"><button class="btn ghost" data-v="0">${VM.esc(VM.t('cancel'))}</button>` +
        `<button class="btn primary" data-v="1">${VM.esc(o.ok || VM.t('confirm'))}</button></div>`;
      d.addEventListener('click', (e) => { const b = e.target.closest('button[data-v]'); if (b) { d.returnValue = b.dataset.v; d.close(); } });
      d.addEventListener('close', () => {
        const r = d.returnValue === '1';
        const reason = (d.querySelector('#dlgReason') || {}).value || '';
        d.remove(); resolve(r ? { ok: true, reason } : null);
      });
      document.body.appendChild(d); d.showModal();
    });
  };

  VM.setLanguage = async function (l) {
    VM.setLangLocal(l);
    try { await VM.api('/api/language', { method: 'POST', body: { language: l } }); } catch (e) { /* offline: local choice still applies */ }
  };

  /* param values like period keys are translated when rendering spoken/visible answers */
  VM.say = function (key, params) {
    const p = Object.assign({}, params || {});
    if (p.period) p.period = VM.t('p_' + p.period);
    return VM.t(key, p);
  };

  document.addEventListener('DOMContentLoaded', () => VM.applyI18n());
})();
