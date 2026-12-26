/* PubPartner calibration workspace. One shared API for standalone and embedded hosts.
   No invented EQ verdicts. Questions are based on user reports or selected evidence. */
(() => {
  const $ = id => document.getElementById(id);
  const gate = $('calibrationGate');
  if (!gate) return;
  const emptyState = () => ({
    doc: null, asked: 0, moment: null, moments: [], linkedMoments: [], currentId: null,
    followup: false, saved: false, audioRef: '', recorder: null, stream: null,
    recognition: null, recordingTimer: null, audioUrl: null, audioUploading: false, discardRecording: false
  });
  let state = emptyState();
  let credentialRequests = new AbortController();
  const defaultPartners = [...$('calibrationPartner').options].map(option => option.cloneNode(true));
  // Ask for the person's own account before revealing or testing an EQ hypothesis.
  const userQuestions = [
    "Can you explain what you were feeling at this time, and what made you feel that way?",
    "Is there anything else about what happened that would help me understand?",
    "Did I understand you correctly, or is there something I missed?",
    "Was there something else going on that matters to this experience?",
    "Is there anything you'd like me to remember about that moment?"
  ];
  const systemQuestions = [
    "How did I come across in this moment? Did I sound like myself?",
    "Was my response helpful, or did I miss what you needed?",
    "Did my personality or tone feel off here?",
    "Did I handle your correction well?",
    "What should I do differently next time?"
  ];
  const errText = e => typeof e === 'string' ? e : (e.message || String(e));
  function say(message) { $('calibrationMessage').textContent = message; }
  function user() {
    const auth = window.ReachAuth?.getUser?.() || {};
    return auth.username || auth.user_id || $('userId')?.value || 'anon';
  }
  function token() { return window.ReachAuth?.getToken?.() || ''; }
  async function fetchCalibration(path, read, init = {}) {
    const requests = credentialRequests;
    const bearer = token();
    const caller = user();
    const headers = new Headers(init.headers);
    if (bearer) headers.set('Authorization', 'Bearer ' + bearer);
    headers.set('X-Client-Id', caller);
    const fetcher = window.ReachAuth?.nativeFetch || window.fetch;
    try {
      const res = await fetcher('/api/pubpartner/' + path.replace(/^\/+/, ''),
        {...init, headers, signal: requests.signal});
      const body = await res[read]();
      if (requests.signal.aborted || bearer !== token() || caller !== user())
        throw new DOMException('Credentials changed', 'AbortError');
      return {res, body};
    } catch (e) {
      if (requests.signal.aborted || bearer !== token() || caller !== user())
        throw new DOMException('Credentials changed', 'AbortError');
      throw e;
    }
  }
  async function call(path, method='GET', payload) {
    const headers = {};
    if (payload !== undefined) headers['Content-Type'] = 'application/json';
    const {res, body: raw} = await fetchCalibration(path, 'text', {
      method, headers, body: payload === undefined ? undefined : JSON.stringify(payload)
    });
    let data;
    try { data = JSON.parse(raw); } catch { data = { detail: raw }; }
    if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data));
    return data;
  }
  function show(id, visible) { $(id).hidden = !visible; }
  function selectedEvidence() {
    return { ...(state.moment ? { session_id: state.moment.session_id, turn_id: state.moment.turn_id || '', source_id: state.moment.source_id || '' } : {}), ...(state.audioRef ? { audio_ref: state.audioRef } : {}) };
  }
  async function loadMoments() {
    state.moments = [];
    const selector = $('calibrationMoment');
    selector.replaceChildren(new Option('No archived moment selected', ''));
    const sessionId = $('sessionId')?.value || 'pubpartner_live';
    try {
      const result = await call('/calibration/moments?session_id=' + encodeURIComponent(sessionId) + '&friend_id=' + encodeURIComponent(state.doc?.partner_id || $('calibrationPartner').value));
      state.moments = result.moments || [];
      state.moments.forEach((moment, index) => {
        selector.add(new Option('Moment ' + (index+1) + ' · ' + (moment.session_id || '') + ': ' + (moment.user_excerpt || '').slice(0,60), String(index)));
      });
    } catch (e) {
      if (e.name === 'AbortError') throw e;
      say('Archive review unavailable: ' + errText(e) + '. You can still calibrate from your own account.');
    }
    selectMoment();
  }
  async function loadLinkedMoments() {
    state.linkedMoments = [];
    renderRetrospective();
    if (state.doc.mode !== 'user') return;
    try {
      const result = await call('/calibration/moments?interview_id=' + encodeURIComponent(state.doc.id));
      state.linkedMoments = result.moments || [];
    } catch (e) {
      if (e.name === 'AbortError') throw e;
      return 'The saved archived exchange could not be loaded. Reopen the interview to retry.';
    }
  }
  function selectMoment() {
    const v = $('calibrationMoment').value;
    state.moment = v === '' ? null : state.moments[Number(v)] || null;
    if (state.doc?.state === 'formal' && !state.currentId) $('calibrationQuestion').textContent = questionText();
    $('calibrationExcerpt').textContent = state.moment
      ? 'You: ' + (state.moment.user_excerpt || '') + '\nPartner: ' + (state.moment.partner_excerpt || '')
      : 'Select an archived moment if you want to discuss a specific exchange.';
  }
  function nextMove(doc) {
    const latest = doc.questions?.at(-1);
    const answer = (latest?.follow_up_answer || latest?.answer)?.text?.trim();
    if (!answer) return null;
    if (/^(?:please )?(?:stop|finish|that's all|that’s all|i'm done|i’m done)[.! ]*$/i.test(answer))
      return {finish: true};
    if (doc.questions.length >= 5) return {finish: true};
    const phrase = answer.length > 140 ? answer.slice(0, 137) + '…' : answer;
    const prior = new Set(doc.questions.flatMap(q => [q.text, q.follow_up?.text]));
    const choices = [];
    if (answer.startsWith('[Voice response recorded;'))
      choices.push('Is there a part of your voice response you would like to put into words?');
    else if (/\b(?:actually|misunderstood|assumed|wrong|instead)\b/i.test(answer))
      choices.push('What could I have noticed in that moment that would have helped me understand you?');
    else if (/\b(?:because|since|when you)\b/i.test(answer))
      choices.push('Given what you just explained, how would you have liked me to respond at that point?');
    else if (/\b(?:please|next time|i want you|i need you)\b/i.test(answer))
      choices.push('What would doing that well look like in the moment?');
    else if (answer.length < 36)
      choices.push('When you say “' + phrase + '”, what was happening for you then?');
    else
      choices.push('You said “' + phrase + '”. Which part matters most for me to understand?');
    const question = choices.find(q => !prior.has(q));
    if (doc.questions.length >= 3 && !latest.follow_up && !/\b(?:actually|misunderstood|wrong)\b/i.test(answer))
      return {finish: true};
    return {clarify: !latest.follow_up && answer.length < 36, question: question || 'What else about that moment should I take into account?'};
  }
  function questionText() {
    const move = nextMove(state.doc);
    if (move?.question) return move.question;
    const n = Math.min(state.asked, 4);
    if (state.doc.mode === 'user') {
      if (!state.moment && n === 0) return "How are you feeling today? Tell me what's been happening.";
      if (!state.moment && n === 1) return "Is there a particular experience you'd like to talk about?";
      return userQuestions[n];
    }
    if (!state.moment && n === 0)
      return "How have I been coming across lately? Is there a particular moment you want me to look at?";
    return systemQuestions[n];
  }
  function renderQuestion() {
    $('calibrationProgress').textContent = 'Main question ' + (state.asked + 1) + ' of up to 5 (aiming for 3)';
    $('calibrationQuestion').textContent = questionText();
    $('calibrationAnswer').value = '';
    $('calibrationFollowup').value = '';
    state.currentId = null; state.followup = false; state.saved = false;
    state.audioRef = ''; clearAudioPreview();
    show('calibrationFollowupBlock', false);
    show('calibrationOfferFollowup', false);
    show('calibrationNext', false);
    $('calibrationSubmit').disabled = false;
    $('calibrationSubmit').textContent = 'Save answer';
    $('calibrationAskFollowup').disabled = false;
    $('calibrationFollowupQuestion').textContent = '';
    $('calibrationNext').textContent = state.asked >= 2 ? 'Another question (optional)' : 'Next question';
  }
  async function playExistingAudio(audioRef) {
    if (!audioRef || !state.doc) return;
    const {res, body: blob} = await fetchCalibration('/calibration/interviews/' + state.doc.id +
      '/audio/' + encodeURIComponent(audioRef), 'blob');
    if (!res.ok) throw new Error('Could not load saved voice sample');
    clearAudioPreview();
    state.audioUrl = URL.createObjectURL(blob);
    const player = $('calibrationAudioPreview');
    player.src = state.audioUrl;
    player.hidden = false;
    state.audioRef = audioRef;
  }
  async function listPrevious() {
    const data = await call('/calibration/interviews');
    const list = $('calibrationResumeList');
    list.replaceChildren(new Option('Choose previous session', ''));
    (data.interviews || []).filter(d => d.state !== 'closed').forEach(d => {
      list.add(new Option(d.partner_id + ' · ' + d.mode + ' · ' + d.state + ' · ' + new Date(d.created_at * 1000).toLocaleDateString(), d.id));
    });
  }
  async function resume() {
    const id = $('calibrationResumeList').value;
    if (!id) { say('Select an interview to resume.'); return; }
    state.doc = await call('/calibration/interviews/' + id);
    state.asked = state.doc.main_questions_asked || 0;
    $('calibrationPartner').value = state.doc.partner_id;
    $('calibrationMode').value = state.doc.mode;
    show('calibrationSetup', false);
    let message = 'Calibration resumed from saved interview.';
    if (state.doc.state === 'formal') {
      await loadMoments();
      show('calibrationInterview', true);
      show('calibrationContinuation', false);
      const previous = state.doc.questions?.[state.doc.questions.length - 1];
      if (previous && previous.answer === null) {
        renderQuestion();
        $('calibrationProgress').textContent = 'Main question ' + state.asked + ' of up to 5 (resumed)';
        state.currentId = previous.id;
        $('calibrationQuestion').textContent = previous.text;
      } else if (previous && previous.follow_up && previous.follow_up_answer === null) {
        renderQuestion();
        state.currentId = previous.id;
        state.saved = true;
        state.followup = true;
        $('calibrationQuestion').textContent = previous.text;
        $('calibrationAnswer').value = previous.answer?.text || '';
        $('calibrationSubmit').disabled = true;
        $('calibrationFollowupQuestion').textContent = previous.follow_up.text;
        show('calibrationFollowupBlock', true);
        show('calibrationNext', state.asked < 5);
        if (previous.answer?.evidence?.audio_ref) await playExistingAudio(previous.answer.evidence.audio_ref);
      } else if (state.asked >= 5) {
        await finish();
      } else renderQuestion();
    } else {
      show('calibrationInterview', false);
      show('calibrationContinuation', true);
      message = (await loadLinkedMoments()) || message;
      renderEvidence();
    }
    say(message);
  }
  async function start() {
    const mode = $('calibrationMode').value;
    const partner_id = $('calibrationPartner').value;
    state.doc = await call('/calibration/interviews', 'POST', { mode, partner_id });
    state.asked = 0; state.currentId = null; state.moment = null;
    show('calibrationSetup', false);
    show('calibrationInterview', true);
    show('calibrationContinuation', false);
    $('calibrationStatus').textContent = mode === 'user'
      ? 'Helping your partner understand you better.'
      : 'Refining your partner’s behavior and presentation.';
    // Draw the first question before the archived moments load, not after: renderQuestion() clears the answer
    // box, so drawing it after the request wiped anything typed while it was in flight. Loading the moments only
    // updates the question's wording (selectMoment), and a failure message from it is no longer overwritten.
    renderQuestion();
    say('You can type or dictate. The microphone is optional.');
    await loadMoments();
  }
  async function event(action, text, question_id) {
    return call('/calibration/interviews/' + state.doc.id + '/events', 'POST', {
      action, text, question_id: question_id || '', evidence: selectedEvidence(),
      modality: state.audioRef && (action === 'answer' || action === 'follow_up_answer') ? 'voice' : 'text'
    });
  }
  async function saveAnswer() {
    if (state.recorder || state.audioUploading) { say('Stop the recording and let it finish saving first.'); return; }
    const answer = $('calibrationAnswer').value.trim() || (state.audioRef ? '[Voice response recorded; no transcript provided]' : '');
    if (!answer) { say('Type, dictate, or record a response, or finish the interview.'); return; }
    if (!state.currentId) {
      const first = await event('main_question', questionText());
      state.currentId = first.questions[first.questions.length - 1].id;
      state.asked = first.main_questions_asked;
    }
    state.doc = await event('answer', answer, state.currentId);
    state.saved = true;
    const move = nextMove(state.doc);
    if (move?.finish) { await finish(); return; }
    if (move?.clarify) {
      $('calibrationSubmit').disabled = true;
      await followup();
      return;
    }
    renderQuestion();
    say('Answer saved.');

  }
  function suggestedFollowup() {
    return state.doc.mode === 'system'
      ? 'Was it something I said, or how I said it?'
      : 'Is there anything else you want to tell me about what was happening?';
  }
  async function followup() {
    if (!state.saved || !state.currentId) { say('Save the main answer first.'); return; }
    if (state.followup) { say('One follow-up per main question.'); return; }
    const follow = nextMove(state.doc)?.question || suggestedFollowup();
    state.doc = await event('follow_up', follow, state.currentId);
    state.followup = true;
    $('calibrationFollowupQuestion').textContent = follow;
    $('calibrationFollowup').value = '';
    show('calibrationFollowupBlock', true);
    show('calibrationOfferFollowup', false);
    say('Optional follow-up. You may answer, move on, or finish.');
  }
  async function followupAnswer() {
    const text = $('calibrationFollowup').value.trim();
    if (!text) { say('Enter your answer, or skip it.'); return; }
    state.doc = await event('follow_up_answer', text, state.currentId);
    $('calibrationAskFollowup').disabled = true;
    if (nextMove(state.doc)?.finish) { await finish(); return; }
    renderQuestion();
    say('Follow-up answer saved.');
  }
  async function finish() {
    if (!state.doc) return;
    if (state.recorder || state.audioUploading) { say('Stop and save the voice sample before finishing.'); return; }
    state.doc = await call('/calibration/interviews/' + state.doc.id + '/finish', 'POST', {});
    show('calibrationInterview', false);
    show('calibrationContinuation', true);
    const archiveError = await loadLinkedMoments();
    renderEvidence();
    $('calibrationStatus').textContent = 'The formal interview is complete. You can keep talking.';
    say(archiveError || 'Anything else you want your partner to understand can still be saved.');
  }
  async function saveExtra() {
    const text = $('calibrationExtra').value.trim();
    if (!text) { say('There is no additional feedback to save.'); return; }
    state.doc = await event('continuation', text);
    renderEvidence();
    $('calibrationExtra').value = '';
    say('Additional feedback saved with your interview.');
  }
  function renderEvidence() {
    resetSystemFeedback();
    const selector = $('calibrationEvidence');
    const prior = selector.selectedOptions[0];
    selector.replaceChildren();
    for (const question of state.doc.questions || []) {
      if (!question.answer) continue;
      const option = new Option(question.answer.text.slice(0, 100));
      option.dataset.question = question.id;
      selector.add(option);
    }
    (state.doc.continuation || []).forEach((row, index) => {
      if (row.kind === 'continuation') selector.add(new Option(row.text.slice(0, 100), String(index)));
    });
    if (prior) {
      const previousChoice = [...selector.options].find(option => prior.dataset.question
        ? prior.dataset.question === option.dataset.question
        : !option.dataset.question && prior.value === option.value);
      if (previousChoice) previousChoice.selected = true;
    }
    renderRetrospective();
  }
  function retrospective() {
    if (state.doc?.mode !== 'user') return null;
    const questionId = $('calibrationEvidence').selectedOptions[0]?.dataset.question;
    const question = state.doc.questions.find(row => row.id === questionId);
    const evidence = question?.answer?.evidence;
    const moment = evidence && state.linkedMoments.find(row => row.turn_id === evidence.turn_id
      && row.session_id === evidence.session_id && row.source_id === evidence.source_id);
    return moment ? { question, moment } : null;
  }
  function renderRetrospective() {
    const review = retrospective();
    show('calibrationRetrospective', Boolean(review));
    $('calibrationRetrospectiveSummary').value = '';
    $('calibrationApproveRetrospective').disabled = true;
    if (!review) return;
    $('calibrationRetrospectiveExchange').textContent =
      'You: ' + review.moment.user_excerpt + '\nPartner: ' + review.moment.partner_excerpt;
    show('calibrationRetrospectiveTruncated', review.moment.truncated);
    $('calibrationRetrospectiveAnswer').textContent = review.question.answer.text;
    const scoreable = Boolean(review.moment.observation);
    const approved = review.moment.observation?.answered;
    $('calibrationRetrospectiveStatus').textContent = approved
      ? 'An approved summary is already recorded for this moment.'
      : scoreable ? 'Your approved summary helps score the private observation of this exchange.'
        : 'There is no retained observation available to score for this exchange.';
    show('calibrationRetrospectiveReview', scoreable && !approved);
  }
  async function approveRetrospective() {
    const review = retrospective();
    const summary = $('calibrationRetrospectiveSummary').value;
    if (!review?.moment.observation || review.moment.observation.answered || !summary) return;
    await call('/eq-observation/verdicts', 'POST', {
      turn_id: review.moment.turn_id, interview_id: state.doc.id, question_id: review.question.id,
      answer: summary, approved: true
    });
    review.moment.observation.answered = true;
    renderRetrospective();
    say('Your approved summary was recorded for this moment.');
  }
  let systemFeedbackReview = null;
  let systemFeedbackGeneration = 0;
  function selectedSystemQuestion() {
    return state.doc?.mode === 'system' ? $('calibrationEvidence').selectedOptions[0]?.dataset.question : null;
  }
  function resetSystemFeedback() {
    systemFeedbackGeneration++;
    systemFeedbackReview = null;
    show('calibrationSystemFeedback', state.doc?.mode === 'system');
    show('calibrationSystemFeedbackReview', false);
    $('calibrationSystemFeedbackReply').textContent = '';
    $('calibrationSystemFeedbackAnswer').textContent = '';
    $('calibrationSystemFeedbackChoices').replaceChildren();
    $('calibrationSystemFeedbackConfirmed').checked = false;
    $('calibrationApproveSystemFeedback').disabled = true;
  }
  async function loadSystemFeedback() {
    resetSystemFeedback();
    const generation = systemFeedbackGeneration;
    const question = selectedSystemQuestion(), interview = state.doc?.id;
    const caller = user(), bearer = token();
    if (!question) { say('Select an answered System Calibration question linked to a saved reply.'); return; }
    const path = '/calibration/interviews/' + encodeURIComponent(interview) + '/perception-feedback';
    const result = await call(path + '?question_id=' + encodeURIComponent(question));
    if (generation !== systemFeedbackGeneration || state.doc?.id !== interview || selectedSystemQuestion() !== question || user() !== caller || token() !== bearer) return;
    if (result.already_recorded) { say('This reply already has approved perception feedback.'); return; }
    $('calibrationSystemFeedbackReply').textContent = result.reply;
    $('calibrationSystemFeedbackAnswer').textContent = result.answer;
    for (const [value, name] of Object.entries(result.choices)) {
      const label = document.createElement('label');
      label.style.cssText = 'display:flex;align-items:center;gap:.65rem;min-height:44px';
      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox'; checkbox.value = value;
      label.append(checkbox, document.createTextNode(name));
      $('calibrationSystemFeedbackChoices').append(label);
    }
    systemFeedbackReview = { interview, question, path, generation, caller, bearer };
    show('calibrationSystemFeedbackReview', true);
    say('Review the reply and confirm the descriptions that match your own experience.');
  }
  async function approveSystemFeedback() {
    const review = systemFeedbackReview;
    if (!review || review.generation !== systemFeedbackGeneration || state.doc?.id !== review.interview || selectedSystemQuestion() !== review.question || user() !== review.caller || token() !== review.bearer || !$('calibrationSystemFeedbackConfirmed').checked) return;
    const reads = [...$('calibrationSystemFeedbackChoices').querySelectorAll('input:checked')].map(input => input.value);
    $('calibrationApproveSystemFeedback').disabled = true;
    try {
      await call(review.path, 'POST', {question_id:review.question, approved:true, observed_reads:reads});
      if (systemFeedbackGeneration === review.generation && user() === review.caller && token() === review.bearer) {
        resetSystemFeedback();
        say('Your approved observations were recorded for this reply.');
      }
    } catch (error) {
      if (systemFeedbackGeneration === review.generation) $('calibrationApproveSystemFeedback').disabled = !$('calibrationSystemFeedbackConfirmed').checked;
      throw error;
    }
  }
  async function approveLesson() {
    const text = $('calibrationLesson').value.trim();
    if (!text) { say('Write the specific correction you want your partner to retain.'); return; }
    const selected = $('calibrationEvidence').selectedOptions[0];
    if (!selected) { say('Save an answer before approving a correction.'); return; }
    const anchor = selected.dataset.question
      ? {question_id: selected.dataset.question}
      : {continuation_index: Number(selected.value)};
    await call('/calibration/interviews/' + state.doc.id + '/approve', 'POST', {
      ...anchor, approve: true, text
    });
    $('calibrationLesson').value = '';
    say('Approved correction saved in the existing Relationship Engine. It can inform future turns.');
  }
  async function closeSession() {
    abortRecording();
    if (state.doc) await call('/calibration/interviews/' + state.doc.id + '/close', 'POST', {});
    state.doc = null;
    resetSystemFeedback();
    gate.hidden = true;
    show('calibrationSetup', true);
    show('calibrationInterview', false);
    show('calibrationContinuation', false);
  }
  function clearAudioPreview() {
    if (state.audioUrl) URL.revokeObjectURL(state.audioUrl);
    state.audioUrl = null;
    const player = $('calibrationAudioPreview');
    player.hidden = true;
    player.removeAttribute('src');
    player.load();
  }
  function resetCredentials() {
    credentialRequests.abort();
    credentialRequests = new AbortController();
    clearTimeout(state.recordingTimer);
    state.recognition?.abort();
    state.stream?.getTracks().forEach(track => track.stop());
    abortRecording();
    clearAudioPreview();
    state = emptyState();
    resetSystemFeedback();
    gate.hidden = true;
    show('calibrationSetup', true);
    for (const id of ['calibrationInterview', 'calibrationContinuation', 'calibrationRetrospective',
      'calibrationRetrospectiveTruncated', 'calibrationFollowupBlock', 'calibrationStopAudio']) show(id, false);
    for (const id of ['calibrationProgress', 'calibrationExcerpt', 'calibrationQuestion', 'calibrationFollowupQuestion',
      'calibrationClarificationText', 'calibrationMessage', 'calibrationRetrospectiveExchange',
      'calibrationRetrospectiveAnswer', 'calibrationRetrospectiveStatus']) $(id).textContent = '';
    $('calibrationStatus').textContent = 'Help your partner understand you, or refine how they present themselves.';
    for (const id of ['calibrationAnswer', 'calibrationFollowup', 'calibrationExtra', 'calibrationLesson',
      'calibrationRetrospectiveSummary']) $(id).value = '';
    $('calibrationApproveRetrospective').disabled = true;
    $('calibrationMoment').replaceChildren(new Option('No archived moment selected', ''));
    $('calibrationResumeList').replaceChildren(new Option('Choose previous session', ''));
    $('calibrationEvidence').replaceChildren();
    $('calibrationPartner').replaceChildren(...defaultPartners.map(option => option.cloneNode(true)));
    $('calibrationMode').value = 'user';
  }
  async function recordAudio() {
    if (!state.doc || state.doc.state !== 'formal') { say('Start an interview first.'); return; }
    if (state.recorder) { say('A recording is already in progress.'); return; }
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      say('Voice recording is unavailable in this browser. You can type instead.');
      return;
    }
    const requests = credentialRequests;
    const stream = await navigator.mediaDevices.getUserMedia({audio: true});
    if (requests.signal.aborted) {
      stream.getTracks().forEach(t => t.stop());
      return;
    }
    try {
      const candidates = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'];
      const mime = candidates.find(m => MediaRecorder.isTypeSupported(m));
      if (!mime) throw new Error('No compatible audio recording format');
      const recorder = new MediaRecorder(stream, {mimeType: mime, audioBitsPerSecond: 24000});
      const chunks = [];
      recorder.ondataavailable = e => { if (e.data?.size) chunks.push(e.data); };
      recorder.onerror = e => {
        if (!requests.signal.aborted) say('Recording failed: ' + (e.error?.message || 'unknown error'));
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach(t => t.stop());
        if (requests.signal.aborted) return;
        clearTimeout(state.recordingTimer);
        state.recordingTimer = null;
        state.recorder = null;
        state.stream = null;
        show('calibrationStopAudio', false);
        if (state.discardRecording) { state.discardRecording = false; say('Recording discarded.'); return; }
        const blob = new Blob(chunks, {type:mime});
        if (!blob.size) { say('No audio was captured.'); return; }
        if (blob.size > 4 * 1024 * 1024) { say('Recording exceeds the 4 MB storage limit.'); return; }
        state.audioUploading = true;
        try {
          const {res, body} = await fetchCalibration('/calibration/interviews/' + state.doc.id + '/audio', 'text', {
            method:'POST', headers: {'Content-Type': mime}, body:blob
          });
          if (!res.ok) throw new Error('Audio upload failed: ' + res.status);
          const stored = JSON.parse(body);
          state.audioRef = stored.audio_ref;
          clearAudioPreview();
          state.audioUrl = URL.createObjectURL(blob);
          const player = $('calibrationAudioPreview');
          player.src = state.audioUrl;
          player.hidden = false;
          say('Voice sample saved. You can play it back, add text, and save your answer.');
        } catch(e) {
          if (!requests.signal.aborted && e.name !== 'AbortError') say('Audio was not saved: ' + errText(e));
        } finally { if (!requests.signal.aborted) state.audioUploading = false; }
      };
      state.recorder = recorder;
      state.stream = stream;
      state.discardRecording = false;
      state.audioRef = '';
      clearAudioPreview();
      recorder.start(250);
      show('calibrationStopAudio', true);
      state.recordingTimer = setTimeout(() => recorder.state === 'recording' && recorder.stop(), 60000);
      say('Recording your voice. It will stop automatically at 60 seconds.');
    } catch(e) {
      stream.getTracks().forEach(t => t.stop());
      say('Microphone error: ' + errText(e));
    }
  }
  function stopAudio() {
    if (state.recorder?.state === 'recording') state.recorder.stop();
  }
  function abortRecording() {
    if (state.recorder?.state === 'recording') {
      state.discardRecording = true;
      state.recorder.stop();
    }
  }
  function dictate() {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) {
      say('Speech dictation is not available in this browser. Type your response or use Record voice sample.');
      return;
    }
    const recognition = new Recognition();
    const requests = credentialRequests;
    state.recognition = recognition;
    recognition.lang = navigator.language || 'en-US';
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.onresult = e => {
      if (requests.signal.aborted) return;
      const words = Array.from(e.results).map(r => r[0]?.transcript || '').join(' ');
      $('calibrationAnswer').value += ($('calibrationAnswer').value ? ' ' : '') + words;
      say('Dictation inserted. Please review the transcription before saving.');
    };
    recognition.onerror = e => {
      if (!requests.signal.aborted) say('Microphone dictation: ' + e.error + '. You can type instead.');
    };
    recognition.onend = () => {
      if (state.recognition === recognition) state.recognition = null;
    };
    recognition.start();
  }
  function wrap(fn) {
    let pending;
    return async () => {
      const requests = credentialRequests;
      if (pending === requests) return;
      pending = requests;
      try { await fn(); }
      catch (e) {
        if (!requests.signal.aborted && e.name !== 'AbortError') say('Calibration error: ' + errText(e));
      } finally { if (pending === requests) pending = null; }
    };
  }
  window.addEventListener('pubpartner-credentials-changed', resetCredentials);
  $('openCalibrationMenu')?.addEventListener('click', wrap(async () => {
    gate.hidden = false;
    const requests = credentialRequests;
    const current = $('friendId')?.value;
    const partnerSelector = $('calibrationPartner');
    try {
      const {cartridges} = await call('/cartridges');
      for (const friend of cartridges || []) {
        if (![...partnerSelector.options].some(option => option.value === friend.id)) {
          partnerSelector.add(new Option(friend.name || friend.id, friend.id));
        }
      }
    } catch (e) {
      if (e.name === 'AbortError' || requests.signal.aborted) return;
      say('Cartridge list unavailable: ' + errText(e));
    }
    if (current && [...$('calibrationPartner').options].some(o=>o.value===current)) $('calibrationPartner').value = current;
    await listPrevious();
  }));
  $('calibrationDismiss').addEventListener('click', () => { abortRecording(); resetSystemFeedback(); gate.hidden = true; });
  $('calibrationStart').addEventListener('click', wrap(start));
  $('calibrationResume').addEventListener('click', wrap(resume));
  $('calibrationMoment').addEventListener('change', selectMoment);
  $('calibrationSubmit').addEventListener('click', wrap(saveAnswer));
  $('calibrationOfferFollowup').addEventListener('click', wrap(followup));
  $('calibrationAskFollowup').addEventListener('click', wrap(followupAnswer));
  $('calibrationNext').addEventListener('click', wrap(() => {
    if (!state.saved) { say('Save the answer before moving on.'); return; }
    if (state.asked >= 5) return finish();
    renderQuestion();
  }));
  $('calibrationFinish').addEventListener('click', wrap(finish));
  $('calibrationSaveExtra').addEventListener('click', wrap(saveExtra));
  $('calibrationClarify').addEventListener('click', wrap(async () => {
    const question = 'Is there something important I still haven’t understood about that?';
    await event('clarification', question);
    $('calibrationClarificationText').textContent = question;
    say('You can answer in additional feedback, or simply continue talking.');
  }));
  $('calibrationEvidence').addEventListener('change', resetSystemFeedback);
  $('calibrationLoadSystemFeedback').addEventListener('click', wrap(loadSystemFeedback));
  $('calibrationSystemFeedbackConfirmed').addEventListener('change', () => {
    $('calibrationApproveSystemFeedback').disabled = !systemFeedbackReview || !$('calibrationSystemFeedbackConfirmed').checked;
  });
  $('calibrationApproveSystemFeedback').addEventListener('click', wrap(approveSystemFeedback));
  $('calibrationApplyLesson').addEventListener('click', wrap(approveLesson));
  $('calibrationEvidence').addEventListener('change', renderRetrospective);
  $('calibrationRetrospectiveSummary').addEventListener('change', event => {
    $('calibrationApproveRetrospective').disabled = !event.target.value;
  });
  $('calibrationApproveRetrospective').addEventListener('click', wrap(approveRetrospective));
  $('calibrationCloseSession').addEventListener('click', wrap(closeSession));
  $('calibrationDictate').addEventListener('click', dictate);
  $('calibrationRecordAudio').addEventListener('click', wrap(recordAudio));
  $('calibrationStopAudio').addEventListener('click', stopAudio);
})();
