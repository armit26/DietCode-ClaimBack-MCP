(() => {
  const launcher = document.getElementById('cb-chat-launcher');
  const panel = document.getElementById('cb-chat-panel');
  const closeButton = document.getElementById('cb-chat-close');
  const messages = document.getElementById('cb-chat-messages');
  const actions = document.getElementById('cb-chat-actions');
  const form = document.getElementById('cb-chat-form');
  const input = document.getElementById('cb-chat-input');
  const charCount = document.getElementById('cb-chat-char-count');

  if (!launcher || !panel || !closeButton || !messages || !actions || !form || !input || !charCount) {
    return;
  }

  const topics = [
    {
      id: 'rejected',
      label: 'My claim was rejected',
      answer: 'Ask the insurer for the full written reason and the exact policy clause relied on. For a repudiated claim, ask whether the required Product Management Committee (PMC) or three-member Claims Review Committee (CRC) approval was obtained. You can raise a written grievance with the insurer’s GRO; the insurer should resolve it within 14 days. You may also register directly on IRDAI’s Bima Bharosa portal.',
      source: 'IRDAI Master Circulars on Protection of Policyholders’ Interests (5 Sep 2024), Section I, Part B, V.3(iii); and Health Insurance Business (29 May 2024), Chapter I, Para 17. See rules/irdai_2024_rules.json.',
      keywords: ['rejected', 'repudiated', 'denied', 'denial', 'claim rejection', 'claim refused', 'not approved', 'repudiation'],
      followups: [
        { id: 'topic:partial', label: 'Only part of my claim was paid' },
        { id: 'topic:escalation', label: 'How do I escalate?' }
      ]
    },
    {
      id: 'cashless',
      label: 'Cashless approval is delayed',
      answer: 'The bundled IRDAI rule says the insurer must decide on an initial cashless authorization immediately and no later than 1 hour after receiving the request. Keep the hospital’s request time and insurer/TPA response, and ask the hospital insurance desk for a written status. This does not guarantee that a request will be approved.',
      source: 'IRDAI Master Circular on Protection of Policyholders’ Interests (5 Sep 2024), Section I, Part B, V.3(i), 1(i). See rules/irdai_2024_rules.json.',
      keywords: ['cashless', 'preauth', 'pre-auth', 'initial authorization', 'admission approval', 'one hour', '1 hour', 'hospital approval'],
      followups: [
        { id: 'topic:discharge', label: 'The delay is at discharge' },
        { id: 'topic:escalation', label: 'How do I escalate?' }
      ]
    },
    {
      id: 'discharge',
      label: 'Discharge authorization is delayed',
      answer: 'The bundled IRDAI rule sets a 3-hour limit for final cashless discharge authorization after the insurer receives the hospital’s discharge request. It also says extra hospital charges caused by delay beyond 3 hours must be borne by the insurer from shareholders’ funds. Keep the discharge request time and any delay-related bill details, then raise them with the insurer in writing.',
      source: 'IRDAI Master Circular on Protection of Policyholders’ Interests (5 Sep 2024), Section I, Part B, V.3(i), 2(i)–(ii). See rules/irdai_2024_rules.json.',
      keywords: ['discharge', 'final authorization', 'final approval', 'three hours', '3 hours', 'discharge delay', 'extra stay'],
      followups: [
        { id: 'topic:cashless', label: 'What about initial cashless approval?' },
        { id: 'topic:escalation', label: 'How do I escalate?' }
      ]
    },
    {
      id: 'reimbursement',
      label: 'My reimbursement is pending',
      answer: 'The bundled IRDAI rule says non-cashless claims should be settled within 15 days from submission. If they miss the specified timeline, the insurer must automatically pay interest at bank rate + 2%, calculated from receipt of claim intimation until payment. Check your submission and intimation dates, and ask the insurer for a written status and calculation.',
      source: 'IRDAI Master Circular on Protection of Policyholders’ Interests (5 Sep 2024), Section I, Part B, V.2(ii) and V.3(iii)(6). See rules/irdai_2024_rules.json.',
      keywords: ['reimbursement', 'pending', 'settlement delay', '15 days', 'fifteen days', 'interest', 'bank rate', 'not paid', 'claim status'],
      followups: [
        { id: 'topic:partial', label: 'The insurer paid less than I claimed' },
        { id: 'topic:escalation', label: 'How do I escalate?' }
      ]
    },
    {
      id: 'partial',
      label: 'Only part of my claim was paid',
      answer: 'For a partial disallowance, ask for full written details that identify the exact policy terms and conditions used for each deduction. The bundled rule specifically requires PMC/CRC approval before a claim is repudiated; it separately requires written, clause-based reasons for rejected or partially disallowed claims. Compare each deduction with your policy schedule and wording.',
      source: 'IRDAI Master Circular on Protection of Policyholders’ Interests (5 Sep 2024), Section I, Part B, V.3(iii); and Health Insurance Business (29 May 2024), Chapter I, Para 17. See rules/irdai_2024_rules.json.',
      keywords: ['partial', 'deducted', 'deduction', 'short paid', 'underpaid', 'less than', 'copay', 'co-pay', 'room rent', 'sub-limit', 'sub limit', 'disallowed'],
      followups: [
        { id: 'topic:policy-terms', label: 'How do I check policy limits?' },
        { id: 'topic:escalation', label: 'How do I challenge the deduction?' }
      ]
    },
    {
      id: 'policy-terms',
      label: 'Coverage, exclusions, or waiting periods',
      answer: 'Coverage depends on the exact policy wording, schedule, endorsements, and the facts of the claim. Check the named benefit, waiting period, exclusions, and any sub-limit in your documents; ask the insurer to cite the clause in writing. This guided chat does not read or upload your policy documents, so it cannot determine whether a specific treatment is covered.',
      source: 'Policy-specific contract terms vary by product. The bundled IRDAI rules are in rules/irdai_2024_rules.json; verify your current policy wording with your insurer.',
      keywords: ['coverage', 'covered', 'cover', 'exclusion', 'excluded', 'waiting period', 'waiting', 'pre existing', 'pre-existing', 'treatment', 'policy wording', 'policy clause'],
      followups: [
        { id: 'topic:moratorium', label: 'Tell me about the 5-year moratorium' },
        { id: 'topic:policy-limits', label: 'Room rent, co-pay, and sub-limits' }
      ]
    },
    {
      id: 'moratorium',
      label: '5-year moratorium or non-disclosure',
      answer: 'The bundled 2024 rule describes a 60-continuous-month moratorium: after that period, a health policy/claim is generally not contestable for non-disclosure or misrepresentation, except established fraud. It includes accrued credits from ported or migrated policies. It applies to the first policy’s sum insured; an enhanced portion has its own 60-month period. Permanent exclusions remain separate, so the moratorium does not turn an excluded benefit into covered treatment.',
      source: 'IRDAI (Insurance Products) Regulations, 2024, Schedule III, Para 8; and Master Circular on Health Insurance Business (29 May 2024), Chapter I, Para 13. See rules/irdai_2024_rules.json.',
      keywords: ['moratorium', '60 months', '60-month', 'five years', '5 years', 'non disclosure', 'nondisclosure', 'misrepresentation', 'fraud', 'continuous coverage'],
      followups: [
        { id: 'topic:portability', label: 'How does portability affect continuity?' },
        { id: 'topic:policy-terms', label: 'What about permanent exclusions?' }
      ]
    },
    {
      id: 'policy-limits',
      label: 'Room rent, co-pay, or sub-limits',
      answer: 'These limits are product-specific. Check the schedule and policy wording for room category limits, co-payment percentage, disease/procedure sub-limits, and any proportionate deductions. Ask the insurer to show the calculation and cite the clause in writing. This chat does not inspect your uploaded files or calculate your specific entitlement.',
      source: 'Your policy schedule and wording control these contract-specific limits. For a deduction dispute, see the written-reasons requirement in rules/irdai_2024_rules.json.',
      keywords: ['room rent', 'room limit', 'co pay', 'copay', 'co-payment', 'sub limit', 'sublimit', 'proportionate deduction', 'room category'],
      followups: [
        { id: 'topic:partial', label: 'Challenge a deduction' },
        { id: 'topic:policy-terms', label: 'Other coverage question' }
      ]
    },
    {
      id: 'portability',
      label: 'Portability or renewal continuity',
      answer: 'The bundled 2024 moratorium rule includes accrued credits from ported or migrated policies when counting continuous coverage. Keep proof of every renewal and portability/migration, and ask the insurer to confirm the continuity credits and any separate waiting periods or enhanced sum-insured periods in writing. This chat cannot verify an individual policy’s transfer record.',
      source: 'IRDAI (Insurance Products) Regulations, 2024, Schedule III, Para 8; and Master Circular on Health Insurance Business (29 May 2024), Chapter I, Para 13. See rules/irdai_2024_rules.json.',
      keywords: ['portability', 'portable', 'port', 'migrated', 'migration', 'renewal', 'continuity', 'continuous coverage', 'policy transfer'],
      followups: [
        { id: 'topic:moratorium', label: 'How does the 5-year moratorium work?' },
        { id: 'topic:policy-terms', label: 'Ask about a policy waiting period' }
      ]
    },
    {
      id: 'billing',
      label: 'Duplicate or unclear hospital bill items',
      answer: 'Compare the itemized bill line by line and ask the hospital billing desk to explain repeated charges or provide a corrected bill. ClaimBack’s audit can flag similar bill items, but a match is only a review prompt—not proof of fraud or a guaranteed reimbursement. Keep the original bill and written explanations.',
      source: 'ClaimBack’s local duplicate-item audit (mcp_server/auditor.py); it is a review aid, not an IRDAI coverage rule.',
      keywords: ['duplicate', 'same item', 'hospital bill', 'billing', 'overcharged', 'overcharge', 'charged twice', 'bill item', 'invoice'],
      followups: [
        { id: 'topic:partial', label: 'The insurer deducted a bill item' },
        { id: 'topic:escalation', label: 'How do I escalate?' }
      ]
    },
    {
      id: 'escalation',
      label: 'Escalate a complaint',
      answer: '1) Send a written grievance to your insurer’s Grievance Redressal Officer (GRO) and keep proof of submission; the bundled rules set a 14-day resolution timeline. 2) You may also register directly with IRDAI’s Bima Bharosa portal—no 14-day wait is required. 3) If the insurer’s response is unsatisfactory or there is no response within 30 days, the bundled guidance says the Insurance Ombudsman may be available for eligible claims up to ₹50 lakh, subject to filing conditions and time limits. Verify current eligibility before filing.',
      source: 'IRDAI Master Circular on Protection of Policyholders’ Interests (5 Sep 2024), Section I, Part B, V.3(iii); rules/irdai_2024_rules.json escalation_ladder.',
      keywords: ['escalate', 'escalation', 'complaint', 'grievance', 'gro', 'ombudsman', 'bima bharosa', '14 days', '30 days', 'where to complain', 'file complaint'],
      links: [
        { label: 'IRDAI Bima Bharosa', href: 'https://bimabharosa.irdai.gov.in/' },
        { label: 'Council for Insurance Ombudsmen', href: 'https://cioins.co.in/' }
      ],
      followups: [
        { id: 'topic:rejected', label: 'My claim was rejected' },
        { id: 'topic:partial', label: 'I disagree with a deduction' }
      ]
    }
  ];

  const byId = new Map(topics.map((topic) => [topic.id, topic]));
  const menuTopics = topics.filter((topic) => topic.id !== 'partial');
  let hasStarted = false;

  function appendMessage(role, text) {
    const message = document.createElement('div');
    message.className = `cb-chat-message ${role}`;
    message.textContent = text;
    messages.appendChild(message);
    messages.scrollTop = messages.scrollHeight;
  }

  function renderActions(items) {
    actions.replaceChildren();
    for (const item of items) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'cb-chat-action';
      button.dataset.chatAction = item.id;
      button.textContent = item.label;
      actions.appendChild(button);
    }
  }

  function renderMenu() {
    renderActions([
      ...menuTopics.map((topic) => ({ id: `topic:${topic.id}`, label: topic.label })),
      { id: 'other', label: 'Other — type my question' }
    ]);
  }

  function showWelcome() {
    appendMessage(
      'assistant',
      'Hi! Pick a common claim or policy issue below. I use only guidance bundled with this app. Your messages stay in this page and are not sent to an AI service or saved to the server. For exact coverage, check your policy wording.'
    );
    renderMenu();
  }

  function showTopic(topic) {
    if (!topic) return;
    appendMessage('assistant', topic.answer);

    if (topic.source) {
      const source = document.createElement('p');
      source.className = 'cb-chat-source';
      source.textContent = `Source: ${topic.source}`;
      messages.appendChild(source);
    }

    if (topic.links && topic.links.length) {
      const links = document.createElement('div');
      links.className = 'cb-chat-links';
      for (const item of topic.links) {
        const link = document.createElement('a');
        link.href = item.href;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.textContent = item.label;
        links.appendChild(link);
      }
      messages.appendChild(links);
    }

    messages.scrollTop = messages.scrollHeight;
    renderActions([
      ...(topic.followups || []),
      { id: 'ask', label: 'Ask a follow-up' },
      { id: 'menu', label: 'Choose another topic' }
    ]);
  }

  function normalize(value) {
    return value.toLocaleLowerCase().replace(/[^a-z0-9₹]+/g, ' ').trim();
  }

  function findTopic(question) {
    const query = normalize(question);
    let bestTopic = null;
    let bestScore = 0;

    for (const topic of topics) {
      const score = topic.keywords.reduce((total, keyword) => {
        return total + (query.includes(normalize(keyword)) ? 1 : 0);
      }, 0);
      if (score > bestScore) {
        bestTopic = topic;
        bestScore = score;
      }
    }

    return bestTopic;
  }

  function enableTyping(prompt) {
    if (prompt) appendMessage('assistant', prompt);
    form.hidden = false;
    input.focus();
    renderActions([{ id: 'menu', label: 'Choose a guided topic' }]);
  }

  function handleAction(id, label) {
    if (id === 'menu') {
      appendMessage('assistant', 'Choose another topic, or select “Other” to type a question.');
      form.hidden = true;
      renderMenu();
      return;
    }

    if (id === 'other') {
      appendMessage('user', label);
      enableTyping('Type your question below. I’ll match it locally to the verified guidance included with this app.');
      return;
    }

    if (id === 'ask') {
      appendMessage('user', label);
      enableTyping('What would you like to clarify? Please leave out names, policy numbers, and medical details.');
      return;
    }

    if (id === 'reset') {
      messages.replaceChildren();
      form.hidden = true;
      showWelcome();
      return;
    }

    if (id.startsWith('topic:')) {
      const topic = byId.get(id.slice('topic:'.length));
      if (!topic) return;
      appendMessage('user', label);
      form.hidden = true;
      showTopic(topic);
    }
  }

  function closeChat() {
    panel.hidden = true;
    panel.setAttribute('aria-hidden', 'true');
    launcher.setAttribute('aria-expanded', 'false');
    launcher.focus();
  }

  function openChat() {
    panel.hidden = false;
    panel.setAttribute('aria-hidden', 'false');
    launcher.setAttribute('aria-expanded', 'true');
    if (!hasStarted) {
      hasStarted = true;
      showWelcome();
    }
    const firstAction = actions.querySelector('button');
    if (firstAction) firstAction.focus();
  }

  launcher.addEventListener('click', () => {
    if (panel.hidden) openChat();
    else closeChat();
  });

  closeButton.addEventListener('click', closeChat);

  actions.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-chat-action]');
    if (button) handleAction(button.dataset.chatAction, button.textContent);
  });

  input.addEventListener('input', () => {
    charCount.textContent = `${input.value.length} / 500`;
  });

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const question = input.value.trim();
    if (!question) return;

    appendMessage('user', question);
    input.value = '';
    charCount.textContent = '0 / 500';
    const topic = findTopic(question);
    if (topic) {
      showTopic(topic);
    } else {
      appendMessage(
        'assistant',
        'I couldn’t match that to a verified answer in my built-in guidance. Try a guided topic, or contact your insurer’s GRO for advice about your exact policy and claim.'
      );
      renderActions([
        { id: 'topic:escalation', label: 'How do I escalate?' },
        { id: 'menu', label: 'Choose a guided topic' },
        { id: 'ask', label: 'Ask another question' }
      ]);
    }
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !panel.hidden) closeChat();
  });
})();
