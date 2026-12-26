"""Idle follow-ups. Only the schedule and last observation belong here."""
import secrets
import sqlite3
import time
from contextlib import closing

from . import jeremy_investigation as investigation, jeremy_blueprints as blueprints

ACTIVE = 5 * 60
PASSIVE = 3 * 86400

SCHEMA = investigation.SCHEMA + blueprints.SCHEMA + f"""
CREATE TABLE IF NOT EXISTS jeremy_followups (
    id TEXT PRIMARY KEY, lane TEXT NOT NULL CHECK(lane IN ('active','passive')),
    due REAL NOT NULL, checked REAL, note TEXT NOT NULL DEFAULT '',
    version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS jeremy_shelved (
    id TEXT PRIMARY KEY, title TEXT NOT NULL UNIQUE, created REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS followups_due ON jeremy_followups(lane,due,id);
CREATE INDEX IF NOT EXISTS cases_related ON cases(situation,created);
CREATE TRIGGER IF NOT EXISTS curiosity_open AFTER INSERT ON cases
WHEN NEW.source != 'library' BEGIN
    INSERT INTO jeremy_followups(id,lane,due) VALUES(NEW.id,'active',NEW.created+{ACTIVE});
END;
CREATE TRIGGER IF NOT EXISTS curiosity_change AFTER UPDATE OF status ON cases
WHEN NEW.source != 'library' AND OLD.status != NEW.status BEGIN
    UPDATE jeremy_followups SET lane='active', due=CASE WHEN NEW.status='open' THEN 0
        ELSE NEW.closed+{ACTIVE} END, version=version+1 WHERE id=NEW.id;
END;
"""


def backfill(db):
    # A reversal deserves another look even when it cannot reopen a closed case.
    db.execute("""CREATE TRIGGER IF NOT EXISTS curiosity_reversal AFTER UPDATE OF undone ON case_tries
        WHEN OLD.undone IS NULL AND NEW.undone IS NOT NULL BEGIN
            UPDATE jeremy_followups SET lane='active',due=NEW.undone,version=version+1
            WHERE id=NEW.case_id;
        END""")
    db.execute("""INSERT OR IGNORE INTO jeremy_followups(id,lane,due)
        SELECT id, CASE status WHEN 'open' THEN 'active' ELSE 'passive' END,
        CASE status WHEN 'open' THEN created+? ELSE coalesce(closed,created)+? END
        FROM cases WHERE source!='library'""", (ACTIVE, PASSIVE))


def shelve(cases, title, lane):
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 160 or lane not in ('active', 'passive'):
        raise ValueError('Choose an archive and a project name of up to 160 characters.')
    now = cases.clock()
    with cases._db() as db:
        db.execute("BEGIN IMMEDIATE")
        key = 'P-' + secrets.token_hex(12)
        added = db.execute("INSERT INTO jeremy_shelved VALUES(?,?,?) ON CONFLICT(title) DO NOTHING",
                           (key, title.strip(), now))
        if added.rowcount:
            db.execute("INSERT INTO jeremy_followups(id,lane,due) VALUES(?,?,?)",
                       (key, lane, now + (ACTIVE if lane == 'active' else PASSIVE)))


_LIST = """SELECT f.*, coalesce(c.source,'project') AS source, coalesce(c.situation,p.title) AS situation,coalesce(c.status,'shelved') AS status,
    coalesce(c.created,p.created) AS created,c.closed FROM jeremy_followups f
    LEFT JOIN cases c ON c.id=f.id LEFT JOIN jeremy_shelved p ON p.id=f.id
    WHERE (c.id IS NOT NULL OR p.id IS NOT NULL) """


def schedule(cases, key, version, lane):
    if lane not in ('active', 'passive') or type(version) is not int or not 0 < version < 2**63 or not isinstance(key, str):
        raise ValueError('Choose an archive and a current entry.')
    due = cases.clock() + (ACTIVE if lane == 'active' else PASSIVE)
    with cases._db() as db:
        return db.execute("""UPDATE jeremy_followups SET lane=?,due=?,version=version+1
            WHERE id=? AND version=?""", (lane, due, key, version)).rowcount == 1


def entries(cases, offset=0):
    with cases._db() as db:
        rows = [dict(row) for row in db.execute(_LIST + """ORDER BY lane,due,f.id LIMIT 51 OFFSET ?""", (offset,))]

    # Older archives copied advice into the static note. Only the private
    # feed revalidates a lead against its supporting attempt on each read.
    for row in rows:
        if 'A fix was recorded as working on this build.' in row['note']:
            row['note'] = row['note'].rsplit('Case ', 1)[0] + 'Check the dated finding in Host Line. Output unverified.'
    return rows


def spare(context):
    import psutil
    recording = next((s for s in context['systems'] if s['system'] == 'recording'), {})
    return (recording.get('facts', {}).get('active_session_count') == 0
            and psutil.virtual_memory().percent < 80 and psutil.cpu_percent(interval=0.15) < 65)


def messages(cases, before=None):
    with closing(sqlite3.connect(cases.path, timeout=0.1)) as db:
        db.row_factory = sqlite3.Row
        return investigation.visible_messages(db, cases.clock(), before=before)


def review(cases, context, turn, *, audio=None, pete=None, recording_dir=None, recording=None, stopping=None,
           foreground=None, owner_names=None):
    """Review a single due entry. Foreground work and lock contention leave it due."""
    def busy():
        return foreground is not None and foreground()

    if busy() or (stopping is not None and stopping.is_set()):
        return False
    if callable(context):
        context = context()
    if not spare(context):
        return False
    # Cooperative limit after load sampling. OS reads already in progress may finish later.
    deadline = time.monotonic() + 0.25

    def available():
        if time.monotonic() >= deadline or busy():
            return False
        if stopping is not None and stopping.is_set():
            return False
        if recording is not None:
            for session in recording.list_sessions():
                state = session.get('state') if isinstance(session, dict) else getattr(session, 'state', None)
                if getattr(state, 'value', state) not in ('stopped', 'archived'):
                    return False
        return True

    if not available():
        return False
    now = cases.clock()
    with closing(sqlite3.connect(cases.path, timeout=0)) as db, db:
        db.set_progress_handler(lambda: int(time.monotonic() >= deadline or
                                (stopping is not None and stopping.is_set())), 1000)
        try:
            return _review_one(db, context, turn, now, audio, pete, recording_dir, available, owner_names)
        except sqlite3.OperationalError as exc:
            code = getattr(exc, "sqlite_errorcode", 0) & 255
            if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_INTERRUPT):
                db.rollback()
                return False
            raise


def _review_one(db, context, turn, now, audio, pete, recording_dir, available, owner_names):
    db.row_factory = sqlite3.Row
    # Reserve every tenth opportunity for overdue passive work.
    lanes = ('active', 'passive') if turn % 10 else ('passive', 'active')
    for lane in lanes:
        row = db.execute(_LIST + """AND lane=? AND due<=? ORDER BY due,f.id LIMIT 1""", (lane, now)).fetchone()
        if row:
            break
    else:
        return False
    excluded = investigation.name_terms(owner_names() if owner_names else ())
    example = row['source'] == 'project' and investigation.illustrative(row['situation'])
    decision = None
    subject = row['situation']
    if example:
        # Only a requested review can escalate. A recurring idle tick stays quiet.
        subject = ''
        if db.execute("SELECT 1 FROM blueprint_requests WHERE item=?", (row['id'],)).fetchone():
            decision = investigation.review_example(row['situation'], excluded, available)
            if decision is None:
                return False
            subject = decision['goal']
    topic = investigation.without_names(subject, excluded)
    readings, observations = {}, []
    if not available():
        return False
    if subject and row['source'] in ('intake', 'project'):
        readings, observations = investigation.probe(topic, audio, pete, recording_dir)
    if not available():
        return False
    # Rank before starting a transaction. A concurrent case change invalidates the result.
    version = db.execute("PRAGMA data_version").fetchone()[0]
    choices = []
    if not example and row['source'] in ('intake', 'project') and row['status'] in ('open', 'shelved'):
        choices = investigation.leads(db, row, now, available, excluded)
        if choices is None:
            return False
    referrals = []
    options = () if example else investigation.handoff_options(
        db, row, excluded, available, referrals=referrals)
    if referrals:
        decision = referrals[0]
    if options is None or not available():
        return False
    db.execute("BEGIN")
    current = db.execute(_LIST + "AND f.id=? AND version=?", (row['id'], row['version'])).fetchone()
    if not current or version != db.execute("PRAGMA data_version").fetchone()[0]:
        return False
    attempt = db.execute("""SELECT id,result,undone FROM case_tries WHERE case_id=?
                         ORDER BY n DESC LIMIT 1""", (row['id'],)).fetchone()
    related = db.execute("""SELECT id,status FROM cases WHERE situation=? AND created>? AND created<=?
        AND source='intake' ORDER BY (status='open') DESC, created DESC, id LIMIT 1""",
        (row['situation'], row['closed'] or row['created'], now)).fetchone()
    if not investigation.topic_features(topic)[0]:
        related = None
    note = ('Project still shelved. ' if row['status'] == 'shelved' else 'Case ' + row['status'] + '. ')
    if attempt:
        note += 'Last attempt ' + ('reversed' if attempt['undone'] is not None else attempt['result']) + '. '
    if related:
        note += 'Later case with the same description: ' + related['id'] + '. '
    failed = [s['system'] for s in context['systems'] if s['reason'] == 'read_failed']
    if failed:
        note += 'Could not read ' + ', '.join(failed) + '. '
    updates = investigation.investigate(db, current, attempt, related, now, readings, choices, topic, observations, options, decision)
    if not available():
        db.rollback()
        return False
    if choices:
        note += f'Qualified comparisons at review time: {len(choices)}. '
    note += ' '.join(observations + updates + ['Output unverified.'])
    active = lane == 'active' and row['status'] == 'open'
    changed = db.execute("""UPDATE jeremy_followups SET checked=?,note=?,lane=?,due=?,version=version+1
        WHERE id=? AND version=?""", (now, note, 'active' if active else 'passive',
        now + (ACTIVE if active else PASSIVE), row['id'], row['version'])).rowcount == 1
    if not changed or not available():
        db.rollback()
        return False
    return True
