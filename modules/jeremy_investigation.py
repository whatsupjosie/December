"""Bounded operational checks. No action dispatch, model, transcript or file search."""
import json
import logging
import re

from . import jeremy_blueprints as blueprints
from .case_shape import Rarity, closeness, shape_of
from .jeremy_cases import STALE_DAYS, current_build
from . import jeremy_evidence as attempt_evidence
from .pubpartner_stone_text import normalize_word, terms

log = logging.getLogger(__name__)
SCHEMA = """
CREATE TABLE IF NOT EXISTS curiosity_signals (
    name TEXT PRIMARY KEY, value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS curiosity_messages (
    seq INTEGER PRIMARY KEY, item TEXT NOT NULL, observed REAL NOT NULL,
    body TEXT NOT NULL, evidence TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS pub_manager_intent_reviews (
    seq INTEGER PRIMARY KEY REFERENCES curiosity_messages(seq),
    decision_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS curiosity_lead_sources (
    seq INTEGER PRIMARY KEY REFERENCES curiosity_messages(seq),
    attempt INTEGER NOT NULL, fallback TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS curiosity_closed ON cases(closed DESC) WHERE source='intake';
"""


_ILLUSTRATION = re.compile(
    r"\b(?:for example|for instance|as an example|as a metaphor|by analogy|"
    r"imagine|suppose|hypothetically|think of it (?:like|as)|it['’]s like|"
    r"it is like|just like|such as|metaphorically)\b|"
    r"^\s*(?:example|analogy|metaphor|illustration|hypothetical)\s*[:—-]", re.I)


def illustrative(title):
    """Explicit cues only. They cannot establish the owner's intended outcome."""
    return bool(_ILLUSTRATION.search(title))


def probe(title, audio, pete, recording_dir):
    """Read only owners relevant to this subject. Unknown never clears an alert."""
    words = set(terms(title))
    readings, notes = {}, []
    buses = blueprints.audio_buses(words, {})
    if buses:
        try:
            mix = audio.status() if audio is not None else {}
            level = mix.get('master_volume')
            if type(level) in (int, float) and 0 <= level <= 1:
                readings['audio'] = ('zero' if level == 0 else 'clear',
                    'The program master volume is zero. Was that intentional?' if level == 0 else
                    'The program master is above zero again. I haven’t verified audible output.')
                notes.append(f'Program master {level:g}.')
            for bus in ('dialogue', 'music'):
                if bus not in buses:
                    continue
                settings = mix.get('buses', {}).get(bus)
                if settings is None:
                    continue
                muted, volume = settings.get('muted'), settings.get('volume')
                if type(muted) is not bool or type(volume) not in (float, int) or not 0 <= volume <= 1:
                    notes.append(f'{bus.title()} reading unavailable.')
                    continue
                state = 'muted' if muted else 'at zero' if volume == 0 else 'clear'
                readings[bus] = (state, f'The {bus} bus is {state}. Check its mixer settings.' if state != 'clear'
                                 else f'The {bus} bus is unmuted with positive gain again. Output is still unverified.')
                notes.append(f'{bus.title()} bus {state}.')
        except Exception:
            log.exception("Curiosity could not read program volume")
    if recording_dir is not None and (blueprints.storage_topic(words) or words & {'record','recording'}):
        try:
            from .doctor import _check_disk_space
            check = _check_disk_space(recording_dir)
            if check.status not in ('pass', 'warn'):
                raise ValueError('Unrecognized disk check result')
            notes.append('Recording drive: ' + check.message + '.')
            readings['disk'] = ('low' if check.status == 'warn' else 'clear',
                f'The recording drive has {check.message}, below the 1 GB reserve. Check space before the next take.'
                if check.status == 'warn' else 'The recording drive is back above the low-space warning threshold.')
        except Exception:
            log.exception("Curiosity could not check the recording drive")
    if pete is not None and ('twin engine' in title.casefold() or 'renderer' in words):
        try:
            health = pete.get_twin_engine_status()['twin_engine_health']
            if health in ('critical','emergency','perfect','excellent','good','degraded'):
                notes.append('Twin engine: ' + health + '.')
                if health != 'degraded':
                    readings['engine'] = (health if health in ('critical','emergency') else 'clear',
                        f'E-Pete reports {health} twin engine health. I haven’t verified the rendered output.')
        except Exception:
            log.exception("Curiosity could not read E-Pete’s status")
    return readings, notes


# Single-hop vocabulary. Keep the equipment and symptom independent. "Mic"
# does not imply a speech fault, and an editor's cut need not be a dropout.
_IGNORED = frozenset('project resume issue problem system check missing failed request error jeremy cricket '
                     'pete could finish order cadet automatic security owner user dot theyre theyll theyve theyd hes shes hed '
                     'myself yourself himself herself itself themselve ourselve yourselve'.split())
_CHANNELS = {'speech': 'speech', 'voice': 'speech', 'dialogue': 'speech', 'dialog': 'speech',
             'music': 'music', 'mic': 'microphone', 'microphone': 'microphone',
             'camera': 'camera', 'cam': 'camera'}
_SYMPTOMS = {
    'dropout': r'\b(?:dropouts?|cuts? out|cutting out|intermittent silence|drops? out)\b',
    'muted': r'\bmuted?\b',
    'distortion': r'\bdistort(?:ed|ion|ing)\b',
    'delay': r'\b(?:latency|delay(?:s|ed)?|lag(?:ging)?)\b',
    'stutter': r'\b(?:stutter(?:s|ing)?|choppy|skipping)\b',
    'color': r'\b(?:colou?r|tint|hue)\b',
    'flicker': r'\bflicker(?:s|ing)?\b',
    'alignment': r'\b(?:crooked|tilted|misaligned)\b',
    'low': r'\blow\b', 'high': r'\bhigh\b',
    'frozen': r'\b(?:frozen|freez(?:es|ing))\b', 'black': r'\bblack\b',
}
_NEGATION = re.compile(r"\b(?:not|never|no|without|unmuted|resolved|fixed|repaired|restored)\b|n['’]t\b", re.I)


_NAME_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")


def name_terms(names):
    return frozenset(normalize_word(token) for name in names for token in _NAME_WORD.findall(name))


def without_names(title, excluded):
    return _NAME_WORD.sub(lambda m: ' ' if normalize_word(m[0]) in excluded else m[0], title)


def topic_features(title):
    raw = title.casefold()
    words = {word for word in terms(raw) if len(word) >= 3 and word.isalpha()} - _IGNORED
    channels = {_CHANNELS[w] for w in words if w in _CHANNELS}
    # A generic medium cannot override a more specific channel.
    if not channels and words.intersection({'audio', 'sound'}):
        channels = {'audio'}
    symptoms = {name for name, pattern in _SYMPTOMS.items() if re.search(pattern, raw)}
    # "Full" alone can describe volume, screen size or a complete recording.
    if words.intersection({'drive', 'disk', 'storage'}) and re.search(
            r'\b(?:full|exhausted|out of space|insufficient space)\b', raw):
        channels.add('storage')
        symptoms.add('capacity')
    return words, channels, symptoms


def _handoff(title, excluded):
    """Interpret only a single explicit directional relation from the owner's archive."""
    if illustrative(title) or _NEGATION.search(title) or without_names(title, excluded) != title:
        return None
    parts = re.split(r'\s*(?:->|→)\s*|\s+(?:feeds|hands off to|sends to)\s+',
                     title.strip().rstrip('.'), flags=re.I)
    if len(parts) != 2:
        return None
    labels = tuple(' '.join(p.split()) for p in parts)
    if labels[0].casefold() == labels[1].casefold():
        return None
    for label in labels:
        if not re.fullmatch(r'[\w][\w -]{0,39}', label) or not any(
                len(t) >= 3 and any(c.isalpha() for c in t) and t not in _IGNORED for t in terms(label)):
            return None
        if re.search(r'\b(?:maybe|possibly|might|could|should|would|cannot|can|if|unless|only|does|do|avoid|stop|blocked|broken|failed|fails|instead|except|and|or|but)\b', label, re.I):
            return None
    return labels


def review_example(title, excluded, available):
    """An illustrative project is a request for interpretation, never an action."""
    from .twoi_wordnet import WordLookup
    from .pub_manager_decision import PubManagerDecisionEngine

    goal = ''
    clauses = [p.strip() for p in re.split(r'[;\n]|(?<=[.!?])\s+', title) if p.strip()]
    if len(clauses) == 2:
        for i, part in enumerate(clauses):
            match = re.fullmatch(r'(?:goal|outcome)\s*:\s*(.+)', part, re.I)
            if match and illustrative(clauses[1-i]) and not illustrative(part):
                candidate = match[1].strip()
                if (topic_features(without_names(candidate, excluded))[0]
                        and not _NEGATION.search(candidate) and '?' not in candidate):
                    goal = candidate
    lexicon = WordLookup(available)
    readings = []
    for token in dict.fromkeys(_NAME_WORD.findall(without_names(title.casefold(), excluded))):
        if not available():
            return None
        if not topic_features(token)[0] or token in {'example','instance','metaphor','illustration',
                'imagine','suppose','analogy','goal','outcome','like','think','hypothetical'}:
            continue
        senses = lexicon.nouns(token)
        if senses:
            readings.append({'word': token, 'noun_senses': len(senses),
                             'sample_definitions': [meaning[:180] for meaning, _ in senses[:2]]})
        if len(readings) >= 5:
            break
    if not available():
        return None
    decision = PubManagerDecisionEngine.review_interpretation(
        original=title, question='Which part carries over to a separately stated outcome?',
        explicit_goal=goal, dictionary=tuple(readings))
    decision['lookup_incomplete'] = lexicon.incomplete
    return decision


def _lexical_bridge(target, edges, available, original):
    """Only investigate a missing middle. Never turn a lexical hint into a path."""
    from .twoi_wordnet import WordLookup
    from .pub_manager_decision import PubManagerDecisionEngine

    start, end = (label.casefold() for label in target)
    candidates = {k: v[end][1] for k, v in edges.items() if end in v and k not in (start, end)}
    if not candidates:
        return None
    lookup = WordLookup(available)
    ranked = {}
    for index, (key, (left, first)) in enumerate(edges.get(start, {}).items()):
        if index >= 20 or (index % 5 == 0 and len(ranked) >= 5) or not available():
            break
        if key in (start, end):
            continue
        senses = lookup.nouns(left)
        for meaning, alternatives in senses:
            for right in alternatives:
                if right not in candidates or not available():
                    continue
                other = lookup.nouns(right)
                if any(d == meaning and key in syn for d, syn in other):
                    ranked.setdefault((key, right), (len(senses) + len(other), left, right,
                                                       meaning, [first, candidates[right]]))
    if not ranked or not available():
        return None
    short = sorted(ranked.values())[:5]
    comparisons = [{'left': left, 'right': right, 'sources': refs,
                    'shared_definition': meaning[:200]} for _, left, right, meaning, refs in short]
    decision = PubManagerDecisionEngine.review_interpretation(
        original=original, question='Can these different labels stand for the same handoff?',
        explicit_goal='', dictionary=tuple({'word': p['left'], 'shared_definition': p['shared_definition']}
                                           for p in comparisons), comparison=comparisons[0])
    decision.update(alternatives=comparisons[1:], lookup_incomplete=lookup.incomplete)
    return decision


def handoff_options(db, row, excluded, available, *, referrals=None):
    """Join owner bookmarks by exact endpoints. A path is a question, never a green case."""
    if row['source'] != 'project' or not db.execute(
            'SELECT 1 FROM blueprint_requests WHERE item=?', (row['id'],)).fetchone():
        return ()
    target = _handoff(row['situation'], excluded)
    if not target:
        return ()
    start, end = (label.casefold() for label in target)
    edges = {}
    for n, item in enumerate(db.execute(
            'SELECT id,title FROM jeremy_shelved WHERE id<>? ORDER BY rowid DESC LIMIT 64',
            (row['id'],))):
        if n % 8 == 0 and not available():
            return None
        pair = _handoff(item['title'], excluded)
        if pair:
            a, b = pair
            edges.setdefault(a.casefold(), {}).setdefault(b.casefold(), (b, item['id']))
    # Enumerate simple paths by length. Never use the goal itself as a premise.
    options = []
    for length in (2, 3):
        for middle, (label, ref) in edges.get(start, {}).items():
            if not available():
                return None
            if middle == end:
                continue
            onward = edges.get(middle, {})
            if length == 2:
                if end in onward:
                    options.append(((target[0], label, target[1]), (ref, onward[end][1])))
            else:
                for last, (name, next_ref) in onward.items():
                    if last in (start, middle, end) or end not in edges.get(last, {}):
                        continue
                    options.append(((target[0], label, name, target[1]),
                                    (ref, next_ref, edges[last][end][1])))
                    if len(options) == 5:
                        break
            if len(options) == 5:
                return tuple(options)
    if not options and referrals is not None:
        comparison = _lexical_bridge(target, edges, available, row['situation'])
        if comparison:
            referrals.append(comparison)
    return tuple(options)


def leads(db, row, now, available, excluded=frozenset()):
    """Retrieve cheaply, compare five at a time and retain at most five qualified options."""
    title = without_names(row['situation'], excluded)
    if _NEGATION.search(title):
        return []
    words, channels, symptoms = topic_features(title)
    if not words or (len(words) < 2 and not (channels and symptoms)):
        return []
    since = max(row['created'], now - STALE_DAYS*86400)
    candidates = db.execute("""SELECT c.id,t.id AS attempt,t.at,t.build,t.course_key,e.*
        FROM (SELECT id,situation,closing_try,intake_sync_at,closed,status FROM cases
              WHERE source='intake' AND closed>? AND closed<=? ORDER BY closed DESC LIMIT 64) c
        JOIN case_tries t ON t.id=c.closing_try AND t.case_id=c.id
        JOIN jeremy_attempt_evidence e ON e.attempt=t.id
        WHERE c.status='closed' AND c.intake_sync_at IS NULL AND t.intake_revision IS NOT NULL
        AND c.id<>? AND t.result='green' AND t.undone IS NULL AND t.at>? AND t.at<=?
        AND t.[by] NOT LIKE 'library:%' AND t.action<>'protocol'
        AND e.evidence_context<>'' AND e.incident_source<>'' AND e.incident_ref<>''
        ORDER BY c.closed DESC,t.id DESC""", (since, now, row['id'], since, now)).fetchall()
    if not candidates:
        return []
    build = current_build()
    if build == 'unknown':
        return []
    pool = []
    seen = set()
    for index, other in enumerate(candidates):
        if index % 8 == 0 and not available():
            return None
        other = dict(other)
        other['situation'] = attempt_evidence.read_context(other['evidence_context'])['situation']
        if (other['build'] != build or illustrative(other['situation'])
                or not attempt_evidence.incident_qualifies(db, other, now)):
            continue
        clean = without_names(other['situation'], excluded)
        other_words, equipment, signs = topic_features(clean)
        shared = words & other_words
        association = (channels & equipment) and (symptoms & signs)
        if not association and (len(shared) < 2 or len(shared)*2 < len(words)):
            continue
        # Repetitions cannot consume the initial five or the twenty-case budget.
        key = (frozenset(other_words), frozenset(signs), bool(_NEGATION.search(clean)))
        if key in seen:
            continue
        seen.add(key)
        overlap = len(shared) / max(1, len(words | other_words))
        pool.append((overlap + bool(association), other, shared, equipment, signs, clean, other_words))
    pool.sort(key=lambda candidate: candidate[0], reverse=True)
    if not pool:
        return []
    subject = shape_of(' '.join(sorted(words)))
    ranked = []
    for start in range(0, min(len(pool), 20), 5):
        if not available():
            return None
        for score, other, shared, equipment, signs, clean, other_words in pool[start:start+5]:
            if (_NEGATION.search(clean) or symptoms != signs
                    or (channels and equipment and channels != equipment)):
                continue
            shape = shape_of(' '.join(sorted(other_words)))
            if channels & equipment and symptoms:
                common = ', '.join(sorted(channels & equipment) + sorted(symptoms))
            else:
                common = ', '.join(sorted(shared)[:4])
            ranked.append((score, other, common, shape))
        if len(ranked) >= 5:
            break
    rarity = Rarity([subject] + [entry[3] for entry in ranked])
    ranked.sort(key=lambda entry: (entry[0] + closeness(subject, entry[3], rarity).score,
                                    entry[1]['at'], entry[1]['attempt']), reverse=True)
    return [(case['id'], case['attempt'], reason) for _, case, reason, _ in ranked[:5]]


def investigate(db, row, attempt, related, now, readings, choices, topic, observations, options=(), decision=None):
    item = row['id']
    title = row['situation']
    updates = []
    warning = False
    for name, (value, message) in readings.items():
        previous = db.execute("SELECT value FROM curiosity_signals WHERE name=?", (name,)).fetchone()
        if previous and previous[0] == value:
            continue
        db.execute("INSERT OR REPLACE INTO curiosity_signals VALUES(?,?)", (name, value))
        if previous or value != 'clear':
            updates.append(message)
            warning |= value != 'clear'

    def new(key, text):
        if not db.execute("SELECT 1 FROM curiosity_messages WHERE evidence=?", (key,)).fetchone():
            updates.append(text)
            return key

    evidence = None
    if attempt and attempt['undone'] is not None and attempt['result'] == 'green':
        evidence = new(f"undo:{attempt['id']}", "The last reported success was reversed. I wouldn’t rely on it.")
    if not evidence and row['source'] == 'intake' and row['status'] == 'closed' and related and related['status'] == 'open':
        evidence = new('recurrence:' + related['id'],
            f"I found a later open case with the same description ({related['id']}). It may be a recurrence.")
    prefix = f'I checked “{title}” ({item}). '
    source = None
    if not evidence and row['source'] in ('intake', 'project') and row['status'] in ('open', 'shelved'):
        if choices:
            other, attempt_id, common = choices[0]
            receipt = db.execute("SELECT * FROM jeremy_attempt_evidence WHERE attempt=?", (attempt_id,)).fetchone()
            revision = attempt_evidence.fingerprint(receipt)
            fallback = prefix + ' '.join(updates + [f'Lead withdrawn. Case {other} no longer qualifies.'])
            evidence = new(f'lead:{item}:{other}:{attempt_id}:{revision}',
                f'Hypothesis: compare case {other}. Overlap: {common}. A fix was recorded as working on this build. '
                'Check whether the same conditions were present. The cause is unverified.')
            if evidence:
                source = (attempt_id, fallback, revision)
    requested = db.execute("DELETE FROM blueprint_requests WHERE item=?", (item,)).rowcount
    if requested and decision:
        updates.append('Pub Manager review — ' + decision['reason'])
        if decision['disposition'] == 'hold':
            requested = False
        if decision['comparison']:
            pair = decision['comparison']
            updates.append(f"2i WordNet links “{pair['left']}” and “{pair['right']}” in one noun sense. "
                           "Check the actual endpoints before relying on that connection.")
    if requested and not updates:
        updates.append('I drafted the requested project blueprint.')
    if updates:
        body = prefix + ' '.join(updates)
        saved = db.execute("INSERT INTO curiosity_messages(item,observed,body,evidence) VALUES(?,?,?,?)",
                           (item, now, body, evidence))
        if decision:
            db.execute("INSERT INTO pub_manager_intent_reviews VALUES(?,?)",
                       (saved.lastrowid, json.dumps(decision, ensure_ascii=False)))
        if source:
            db.execute("INSERT INTO curiosity_lead_sources(seq,attempt,fallback,evidence_revision) VALUES(?,?,?,?)",
                       (saved.lastrowid, *source))
            # Keep actionable advice out of static archive notes.
            updates[-1] = 'Check the dated finding in Host Line.'
        if requested or source or (warning and row['status'] in ('open', 'shelved')):
            blueprints.draft(db, saved.lastrowid, row, topic, readings, observations,
                             choices[0] if source else None, options=options if requested else (), decision=decision)
            updates.append('Blueprint in private Host Line.')
    return updates


def visible_messages(db, now, *, seq=None, before=None):
    # Project the historical record against the exact attempt. A newer success
    # on the same case cannot revive a withdrawn suggestion. Legacy messages
    # without a bound attempt are kept on disk but never promoted as current.
    build = current_build()
    condition, params = "", ()
    if seq is not None:
        condition, params = "WHERE m.seq=?", (seq,)
    elif before is not None:
        condition, params = "WHERE m.seq<? AND m.seq IN (SELECT seq FROM jeremy_blueprints UNION ALL SELECT seq FROM pub_manager_intent_reviews)", (before,)
    rows = db.execute("""SELECT m.seq,m.observed,m.body,m.evidence,m.item,s.fallback,s.evidence_revision,
            t.id AS attempt,t.build,t.at,t.undone,t.result,t.intake_revision,
            c.status,c.closing_try,c.intake_sync_at,t.course_key,e.evidence_context,e.incident_source,
            e.incident_ref,e.procedure_revision,e.correction
        FROM curiosity_messages m
        LEFT JOIN curiosity_lead_sources s ON s.seq=m.seq
        LEFT JOIN case_tries t ON t.id=s.attempt
        LEFT JOIN jeremy_attempt_evidence e ON e.attempt=t.id
        LEFT JOIN cases c ON c.id=t.case_id
        """ + condition + " ORDER BY m.seq DESC LIMIT 20", params)
    result = []
    for message in rows:
        text = message['body']
        valid = True
        if (message['evidence'] or '').startswith('lead:'):
            if not (build != 'unknown' and message['build'] == build and message['attempt'] is not None
                    and message['closing_try'] == message['attempt'] and message['status'] == 'closed'
                    and message['intake_sync_at'] is None and message['intake_revision'] is not None
                    and message['result'] == 'green' and message['undone'] is None
                    and message['evidence_context'] and message['incident_source'] and message['incident_ref']
                    and message['evidence_revision'] == attempt_evidence.fingerprint(message)
                    and attempt_evidence.incident_qualifies(db, message, now)
                    and 0 <= now - message['at'] <= STALE_DAYS * 86400):
                valid = False
                text = message['fallback'] or f"Lead withdrawn for {message['item']}. Original attempt unverified."
        entry = {'id': message['seq'], 't': message['observed'], 'text': text}
        blueprint = blueprints.view(db, message['seq'], valid, build)
        if blueprint:
            entry['blueprint'] = blueprint
        ruling = db.execute("SELECT decision_json FROM pub_manager_intent_reviews WHERE seq=?",
                            (message['seq'],)).fetchone()
        if ruling:
            entry['interpretation'] = json.loads(ruling[0])
        result.append(entry)
    return result[::-1]
