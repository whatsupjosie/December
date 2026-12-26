"""Read 2i's packaged WordNet 3.1 noun senses. No JS evaluation or user files.

The format and license live beside 2i/2i-assets/language.js. Budget applies
to a single idle review, even when several labels share an initial.
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / '2i' / '2i-assets' / 'language'


class WordLookup:
    def __init__(self, available):
        self.available = available
        self.remaining = 6 * 1024 * 1024
        self.shards = {}
        self.incomplete = False

    def nouns(self, word):
        return tuple((meaning, synonyms) for pos, meaning, synonyms in self.senses(word) if pos == 'n')

    def senses(self, word):
        key = word.casefold()
        if not re.fullmatch('[a-z][a-z -]{1,39}', key) or not self.available():
            return ()
        initial = key[0]
        if initial not in self.shards:
            path = ROOT / ('dict-' + initial + '.js')
            self.shards[initial] = b''
            try:
                size = path.stat().st_size
                if path.is_symlink() or size > self.remaining or size > 3 * 1024 * 1024:
                    self.incomplete = True
                    return ()
                self.remaining -= size
                with path.open('rb') as stream:
                    raw = stream.read(size)
                prefix = ('window.TwoiLanguageShard("' + initial + '", `').encode()
                _, found, data = raw.partition(prefix)
                if not found or not data.rstrip().endswith(b'`);'):
                    self.incomplete = True
                    return ()
                self.shards[initial] = b'\n' + data.rstrip()[:-3]
            except OSError:
                self.incomplete = True
                return ()
        data = self.shards[initial]
        needle = b'\n' + key.encode() + b'\t'
        pos = data.find(needle)
        if pos < 0:
            return ()
        start = pos + len(needle)
        stop = data.find(b'\n', start)
        body = data[start:stop if stop >= 0 else None].split(b'\t', 1)[0]
        senses = []
        for part in body.decode('utf-8', errors='replace').split('|'):
            fields = part.split('^')
            if len(fields) == 3 and fields[0] in ('n', 'a', 's', 'v', 'r') and fields[1]:
                senses.append((fields[0], fields[1], tuple(w.casefold() for w in fields[2].split(',') if w)))
        return tuple(senses)


def conversation_reference(message):
    """Optional senses for the current utterance only. No history, network or model calls."""
    if not isinstance(message, str) or len(message) > 4000:
        return ''
    hints = re.findall(
        r'''(?:\b(?:define|look up|definition of|meaning of|synonyms? for|what does)\s+["“']?([a-zA-Z-]{3,36})\b|["“]([a-zA-Z-]{3,36})["”])''',
        message, re.I)
    if not hints:
        return ''
    import json
    from .pubpartner_stone_text import terms
    data = WordLookup(lambda: True)
    notes = {}
    for pair in hints[:4]:
        key = (pair[0] or pair[1]).lower()
        if not terms(key) or key in notes:
            continue
        senses = data.senses(key)
        if senses:
            notes[key] = [{'pos': pos, 'meaning': meaning[:112], 'alternatives': synonyms[:3]}
                          for pos, meaning, synonyms in senses[:3]]
        if len(notes) == 2:
            break
    if not notes:
        return ''
    return ('Optional offline 2i dictionary and thesaurus (WordNet 3.1). Sample senses only. '
            'Use context and current corrections. Never replace original wording or infer intent from a match. '
            + json.dumps(notes, ensure_ascii=False))


async def speaking_context(system, message):
    import asyncio
    reference = await asyncio.to_thread(conversation_reference, message)
    return system + ('\n\n' + reference if reference else '')


OFFER = ('Offline 2i dictionary and thesaurus available. Only if meaning is unclear, '
         'reply solely [[2i:word]] for one English word in this message. '
         'A personal use, a name and an ordinary meaning can coexist. Respect current context.')
_TOKEN = re.compile(r'\[\[2i:([a-zA-Z-]{3,36})\]\]', re.I)


async def consult(message, send, text):
    """One bounded lookup per speaking attempt. No second call for ordinary replies.

    Only a single complete request for a word in this turn is eligible. Never
    pass an arbitrary model-generated string into the system role.
    """
    if not isinstance(message, str) or not message.strip() or len(message) > 4000:
        return await send('')
    first = await send(OFFER)
    marker = _TOKEN.fullmatch((text(first) or '').strip())
    if not marker or marker[0].casefold() in message.casefold():
        return first
    key = marker[1]
    import asyncio
    if not re.search(r'(?<!\w)' + re.escape(key) + r'(?!\w)', message, re.I):
        raise ValueError('The requested word is outside the current message.')
    reference = await asyncio.to_thread(conversation_reference, 'Define ' + key)
    extra = reference or 'No usable entry was found. Leave uncertainty open.'
    final = await send(extra + ' Reply to the original message now. No more lookups.')
    if _TOKEN.fullmatch((text(final) or '').strip()):
        raise ValueError('The speaker repeated the dictionary request without giving an answer.')
    if hasattr(final, 'usage') and isinstance(final.usage, dict):
        final.usage['dictionary_first_pass'] = dict(getattr(first, 'usage', {}) or {})
    return final
