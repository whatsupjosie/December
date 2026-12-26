"""Private, inert proposals. This module has no executor, dispatch or authority adapter."""
import secrets
import sqlite3
from contextlib import closing

from .jeremy_cases import current_build
from .pubpartner_stone_text import terms

SCHEMA = """
CREATE TABLE IF NOT EXISTS blueprint_requests (
    item TEXT PRIMARY KEY REFERENCES jeremy_shelved(id)
);
CREATE TABLE IF NOT EXISTS jeremy_blueprints (
    seq INTEGER PRIMARY KEY REFERENCES curiosity_messages(seq),
    item TEXT NOT NULL, revision TEXT NOT NULL UNIQUE, build TEXT NOT NULL,
    pitch TEXT NOT NULL, plan TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending'
        CHECK(state IN ('pending','approved','declined','revoked','withdrawn'))
);
CREATE INDEX IF NOT EXISTS blueprint_item ON jeremy_blueprints(item,seq DESC);
CREATE TABLE IF NOT EXISTS blueprint_observations (
    seq INTEGER NOT NULL REFERENCES jeremy_blueprints(seq), signal TEXT NOT NULL, value TEXT NOT NULL,
    PRIMARY KEY(signal,seq)
);
CREATE TRIGGER IF NOT EXISTS blueprint_signal_change AFTER INSERT ON curiosity_signals BEGIN
    UPDATE jeremy_blueprints SET state='withdrawn'
      WHERE state IN ('pending','approved') AND seq IN
        (SELECT seq FROM blueprint_observations WHERE signal=NEW.name AND value<>NEW.value);
    DELETE FROM blueprint_observations WHERE signal=NEW.name AND value<>NEW.value;
END;
CREATE TABLE IF NOT EXISTS blueprint_decisions (
    seq INTEGER NOT NULL REFERENCES jeremy_blueprints(seq),
    decision TEXT NOT NULL, actor TEXT NOT NULL, decided REAL NOT NULL,
    PRIMARY KEY(seq,decision)
);
CREATE TRIGGER IF NOT EXISTS blueprint_fixed BEFORE UPDATE OF seq,item,revision,build,pitch,plan
ON jeremy_blueprints BEGIN SELECT RAISE(ABORT,'Blueprint revisions are immutable'); END;
CREATE TRIGGER IF NOT EXISTS blueprint_closed AFTER UPDATE OF status ON cases
WHEN NEW.status != 'open' BEGIN
    UPDATE jeremy_blueprints SET state='withdrawn' WHERE item=NEW.id AND state IN ('pending','approved');
END;
"""

# Each design uses an existing read path and an observable rejection test.
def audio_buses(words, readings):
    """Use the same routes at observation and explanation, even with no meters."""
    routes = []
    if 'dialogue' in readings or words & {'speech', 'voice', 'microphone', 'mic', 'dialogue',
                                         'dialog', 'speaking', 'speak'}:
        routes.append('dialogue')
    if 'music' in readings or 'music' in words:
        routes.append('music')
    if not routes and ('audio' in readings or words & {'audio', 'sound', 'volume'}):
        routes.append('selected')
    return routes


def _compare_controls(readings, bus):
    """Run isolated substitutions through the real gain rule on a neutral source."""
    from .program_audio import ProgramAudioState

    master = readings.get('audio', (None,))[0]
    state = readings.get(bus, (None,))[0]
    if master not in ('clear', 'zero') or state not in ('clear', 'at zero', 'muted'):
        return ''
    # Positive settings are normalized. Muted may conceal a zero volume, so
    # substitute the bus as a whole. No live state, channel identities or audio.
    model = ProgramAudioState()
    channel = 'music' if bus == 'music' else 'host'

    def passes(open_master, open_bus):
        model.master_volume = float(open_master)
        model.bus_volumes[bus] = float(open_bus)
        return model.effective_gain(channel) > 0

    a, b = master == 'clear', state == 'clear'
    if passes(a, b):
        return 'A neutral channel passes these two gates in the model. Channel mute, solo, input and playback remain unverified.'
    changes = [name for name, result in (
        ('master', passes(True, b)), (bus + ' bus', passes(a, True))) if result]
    if changes:
        return f'Only the {changes[0]} substitution alone passes a neutral channel in the model. This cannot establish audible output.'
    if passes(True, True):
        return 'Neither substitution alone passes a neutral channel. Both gates must pass in the model. Actual playback is unknown.'
    return 'The model could not isolate the interruption.'


def _thought_experiment(readings, *, storage=False, bus=None, picture=False):
    """Change one handoff on paper. The invented example never enters evidence."""
    if storage:
        change = 'Keep free space fixed and shorten the take.'
        question = 'Would the remaining bytes after the reserve cover the shorter take?'
        check = 'Compare usable bytes with measured rate times duration. If both takes fit, look beyond capacity.'
        if readings.get('disk', (None,))[0] == 'low':
            check = 'The reserve is already breached. A shorter take cannot restore it. Check the destination and available space first.'
    elif bus:
        change = f'Imagine the same {bus} settings with a known active input instead of silence.'
        question = 'Would the signal reach the program output in that same window?'
        controls = [('audio', 'master')]
        if bus != 'selected':
            controls.append((bus, bus))
        states = [(readings.get(key, (None,))[0], label) for key, label in controls]
        blocked = [f'{label} {state}' for state, label in states if state in ('muted', 'at zero', 'zero')]
        unknown = [label for state, label in states if state != 'clear']
        if blocked:
            check = 'Confirm intent first (' + ', '.join(blocked) + '). If intentional, silence alone warrants no repair.'
        elif unknown or bus == 'selected':
            missing = unknown + (['source bus'] if bus == 'selected' else [])
            check = 'Verify ' + ' and '.join(missing) + ' first. Missing controls leave the comparison unresolved.'
        else:
            check = 'The sampled controls were open. If both meters show activity, trace playback downstream. If input was silent, this comparison explains nothing.'
        comparison = _compare_controls(readings, bus)
        if comparison:
            check += ' ' + comparison
    elif picture:
        change = 'Hold the scene fixed and pair the same frame at preview and output.'
        question = 'Does the apparent difference survive alignment?'
        check = 'If it vanishes, check timing before image processing. Without a shared clock or frame identity the comparison is inconclusive.'
    else:
        change = 'Set the proposed method aside.'
        question = 'What would count as success if a different method were used?'
        check = 'Keep the goal open until the owner identifies the outcome and constraints.'
    return ' '.join(('Thought experiment only —', change, question, check))


def storage_topic(words):
    return bool(words & {'storage', 'disk'} or
                (words & {'drive', 'space'} and words & {
                    'record', 'recording', 'capacity', 'full', 'free', 'gigabyte', 'byte'}))


def _route_review(options):
    """Present the derivation and a way to disprove it, outside the evidence section."""
    paths = [' → '.join(labels) for labels, _ in options]
    labels = options[0][0]
    start, end = labels[0], labels[-1]
    comparison = 'Thought experiment only — These separate bookmarks suggest possible paths. '
    comparison += 'No route has been run or verified.\n'
    comparison += '\n'.join(f'{path} (bookmarks {", ".join(refs)})'
                             for path, (_, refs) in zip(paths, options))
    if len(options) > 1:
        shared = {s.casefold(): s for s in labels[1:-1]}
        for nodes, _ in options[1:]:
            shared = {s.casefold(): shared[s.casefold()] for s in nodes[1:-1] if s.casefold() in shared}
        comparison += ('\nAll listed paths depend on ' + ', '.join(sorted(shared.values())) +
                       '. None avoids a failure there.' if shared else
                       '\nNo intermediate label occurs on every listed path. Check for shared dependencies behind different names.')
    pairs = list(zip(labels, labels[1:]))
    checks = ' '.join(f'Can {receiver} accept and use what {sender} supplies?'
                      for sender, receiver in pairs)
    return comparison, (
        f'a handoff review of {paths[0]}', f'check whether {end} could use the output from {start}',
        'the identity, input, output, timing and permissions at every step',
        f'Confirm the intended result at {end}. Check whether a direct handoff already achieves it.',
        checks + ' Reject the path on an incompatible format, different identity or missing authority.',
        f'Identify the observable change at {end} that would prove use. Receipt alone is insufficient.',
        'Compare with the direct handoff first. Prefer fewer dependencies when they meet the same requirements.',
        'Consider a receiver that acknowledges receipt but discards its input. The plan must detect the missing outcome.',
        'A shared label can name different things. Never infer compatibility or permission from a bookmark.')


def _proposal(title, readings, topic):
    words = set(terms(topic))
    if storage_topic(words) or ('disk' in readings and readings['disk'][0] == 'low'):
        return _thought_experiment(readings, storage=True), (
            'a recording-space forecast', 'warn before a take runs out of room',
            'Doctor’s recording-drive check and the recorder’s output byte count',
            'Measure bytes per second from two consecutive samples on the same take. Reset on rotation or a smaller file.',
            'Subtract the existing 1 GB reserve from free space. Divide by the measured rate and compare with the planned duration.',
            'Show minutes left, sample time and the reserve. If the rate or duration is unknown, show free space alone.',
            'A low-space alert alone is cheaper but cannot flag a long take that will exceed the available space.',
            'Try a short take, an oversized take, a rotated file and an unreadable drive. Only the oversized take should predict a shortfall.',
            'Changing bitrates make this an estimate. Never delete files or stop a recording.')
    buses = audio_buses(words, readings)
    if buses:
        experiments = '\n'.join(_thought_experiment(readings, bus=b) for b in buses)
        label = ' and '.join(buses)
        return experiments, (
            f'a {label} signal check', 'distinguish intentional silence from an interrupted signal',
            'ProgramAudioState mixer snapshots and time-aligned input and program level readings',
            f'Pair the master gain and the mute and gain for each bus ({label}) with the same time window on both meters. Keep levels only.',
            'Classify zero gain and mute first. If input is active, controls are open and program output stays quiet for three windows, flag a possible interruption.',
            'Show the affected stage and time window privately. Missing or stale meters must produce an unknown result.',
            'A mixer-only warning costs less but cannot tell whether samples reach the program output.',
            'Replay normal speech or music, intentional mute, a missing meter and a simulated gap. Only the gap should trigger the interruption warning.',
            'Quiet passages can mislead. Never save audio, unmute a bus or change gain.')
    if 'engine' in readings or words & {'renderer','engine','frame','video','camera','lighting','animation'}:
        return _thought_experiment(readings, picture=True), (
            'a frame comparison view', 'locate where the picture first diverges',
            'E-Pete’s health report, scene revision and preview and output frame timestamps',
            'Pair preview and output by scene revision and frame number. Skip scene transitions and incomplete pairs.',
            'Compare frame age and luminance on a fixed test scene. Separate a late frame from a brightness change on a timely frame.',
            'Show the first mismatching stage and the two measurements. An engine status alone cannot certify a picture.',
            'A health badge is simpler but cannot separate a preview fault from an output fault.',
            'Replay a stable test scene, a delayed frame, a brightness shift and a camera switch. Only the injected faults should be flagged.',
            'A scene change can look like a fault. Never switch cameras, restart the renderer or store frames.')
    return _thought_experiment(readings), (
        'a side-by-side project review', 'identify the first decision needed to resume this project',
        'the project bookmark, its dated review and eligible case references',
        f'For “{title}”, capture the expected outcome and a single observable acceptance condition. Leave missing answers open.',
        'Compare the last known state with that condition. Separate verified steps, blocked steps and assumptions.',
        'Present one reversible next step with its prerequisite and a stop condition. If the goal is unclear, ask for it first.',
        'A reminder is cheaper but leaves the owner to reconstruct progress and dependencies.',
        'Try a new project, a partially finished one and a reversed success. No missing or reversed step may appear complete.',
        'Similar wording can hide different goals. Never infer completion from a matching title.')


def outline(title, readings, topic):
    return _proposal(title, readings, topic)[1]


def draft(db, seq, row, topic, readings, observations, reference, *, options=(), decision=None):
    title = row['situation']
    goal = decision['goal'] if decision else ''
    experiment, proposal = _route_review(options) if options else _proposal(goal or title, readings, topic)
    if decision and decision['comparison']:
        for pair in [decision['comparison'], *decision.get('alternatives', [])]:
            experiment += (f"\n2i WordNet comparison only — {pair['left']} and {pair['right']} share "
                       f"this sense: {pair['shared_definition']}. "
                       f"Bookmarks {', '.join(pair['sources'])}. Reject the analogy if the endpoints differ.")
    idea, benefit, inputs, first, second, third, alternative, tests, risk = proposal
    pitch = f'I propose {idea} to {benefit}. Would you like to review the blueprint?'
    evidence = ' '.join(observations) or 'No current measurement was available.'
    if reference:
        evidence += f' Case {reference[0]} overlaps on {reference[2]}. A shared cause is unverified.'
    unknowns = []
    if options:
        unknowns.append('Do these labels identify the same participants across projects?')
    elif 'signal check' in idea:
        unknowns.append('A gain setting alone cannot establish whether anyone heard sound.')
    elif 'forecast' in idea:
        unknowns.append('Actual recording rate and take duration are required before predicting remaining time.')
    elif 'frame comparison' in idea:
        unknowns.append('Verify that the two frame sources share a clock before measuring drift.')
    if not unknowns:
        unknowns.append('Which observable result would count as done for this project?')
    plan = '\n\n'.join((
        f'Original entry — {title}',
        *([f'Owner-stated outcome — {goal}'] if goal else []),
        f'Jeremy’s proposed goal (unconfirmed) — {benefit}.',
        'Evidence at review — ' + evidence,
        experiment,
        'Open question — ' + ' '.join(unknowns),
        'Scope — One isolated prototype using disposable fixtures. No production rollout or new dependencies.',
        'Inputs to verify — ' + inputs + '. Stop if the required readings cannot be obtained safely.',
        'Proposed workflow\n1. ' + first + '\n2. ' + second + '\n3. ' + third,
        'Simpler alternative — ' + alternative,
        'Risk — ' + risk,
        'Acceptance tests — ' + tests,
        'Resources — Reuse local services. Measure CPU, memory and foreground latency against the unchanged host. Reject regressions.',
        'Rollback — Discard the isolated copy and rerun the baseline checks. Retain the original project and data.',
        'Handoff — Jeremy reports findings. A specialist would need a separate assignment after your permission. No work has started.'))
    db.execute("""UPDATE jeremy_blueprints SET state='withdrawn' WHERE item=?
                  AND state IN ('pending','approved')""", (row['id'],))
    db.execute("""INSERT INTO jeremy_blueprints(seq,item,revision,build,pitch,plan)
                  VALUES(?,?,?,?,?,?)""", (seq, row['id'], secrets.token_hex(16), current_build(), pitch, plan))
    # A clear control is a premise too. All proposal origins use the same
    # withdrawal trigger on a later contradictory observation.
    db.executemany('INSERT INTO blueprint_observations VALUES(?,?,?)',
                   [(seq, key, value) for key, (value, _) in readings.items()])


def request_review(cases, item, version):
    if type(version) is not int or not 0 < version < 2**63 or not isinstance(item, str):
        return False
    with cases._db() as db:
        db.execute('BEGIN IMMEDIATE')
        if not db.execute("""SELECT 1 FROM jeremy_shelved p JOIN jeremy_followups f ON p.id=f.id
                             WHERE p.id=? AND f.version=?""", (item, version)).fetchone():
            return False
        db.execute('INSERT OR IGNORE INTO blueprint_requests VALUES(?)', (item,))
        db.execute("UPDATE jeremy_followups SET due=0,version=version+1 WHERE id=?", (item,))
        return True


def view(db, seq, valid, build):
    plan = db.execute('SELECT revision,build,pitch,plan,state FROM jeremy_blueprints WHERE seq=?', (seq,)).fetchone()
    if not plan:
        return None
    data = dict(plan)
    if not valid or data['build'] != build or data['state'] == 'withdrawn':
        return {'state': 'withdrawn'}
    data['can_approve'] = build != 'unknown' and data['state'] == 'pending'
    return data


def decide(cases, actor, payload):
    from .jeremy_investigation import visible_messages
    if set(payload) != {'id', 'revision', 'decision'}:
        raise ValueError('Use the controls on the exact blueprint.')
    seq, revision, choice = payload['id'], payload['revision'], payload['decision']
    if (type(seq) is not int or not 0 < seq < 2**63 or not isinstance(revision, str)
            or len(revision) != 32 or choice not in ('approve-prototype', 'decline', 'revoke')):
        raise ValueError('Invalid blueprint decision.')
    with closing(sqlite3.connect(cases.path, timeout=.25)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN IMMEDIATE')
        messages = visible_messages(db, cases.clock(), seq=seq)
        plan = messages[0].get('blueprint') if messages else None
        if not plan or plan.get('revision') != revision:
            return False
        if choice == 'approve-prototype':
            if not plan['can_approve']:
                return False
            state = 'approved'
        elif choice == 'decline' and plan['state'] == 'pending':
            state = 'declined'
        elif choice == 'revoke' and plan['state'] == 'approved':
            state = 'revoked'
        else:
            return False
        db.execute('INSERT INTO blueprint_decisions VALUES(?,?,?,?)', (seq, state, actor, cases.clock()))
        db.execute('UPDATE jeremy_blueprints SET state=? WHERE seq=?', (state, seq))
        return state
