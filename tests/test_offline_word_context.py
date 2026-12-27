import pytest
from modules.pubpartner_core import PubPartnerSpine
from modules.pubpartner_provider import _starter_prompt
from modules.smollm_prompt import render_chat
from modules.twoi_wordnet import conversation_reference, WordLookup


def test_words_are_optional_data():
    assert not conversation_reference('Just carry on.')
    assert not conversation_reference('Define the')
    assert 'upholstered' in conversation_reference('What does sofa mean?')
    assert 'couch' in conversation_reference('Synonyms for sofa')
    assert not WordLookup(lambda: True).senses('../../foo')


@pytest.mark.asyncio
async def test_private_conditional_interpretation(tmp_path):
    def reopen():
        return PubPartnerSpine(tmp_path, scoped_memory=True)

    def save(lines):
        reopen().add_guidance(user_id='reader', kind='personal_meaning', text=lines)

    async def ask(text, user='reader', room='phone', mode='auto', kind='message'):
        return await reopen().build_turn_packet(user_id=user, friend={'friend_id':'alex'}, session_id='private',
            project_id='one', room_id=room, message=text, provider={'provider':'mock'}, prompt_mode=mode,
            content_kind=kind)

    save('Momo is an example of play speech\nLady Momo can mean a singer\nbeep beep beep means a pause')
    for name, wanted, absent in [('Momo', 'play speech', 'a singer'),
            ('Play LADY Momo tonight', 'a singer', 'play speech'),
            ('beep beep beep', 'a pause', 'play speech')]:
        turn = await ask(name)
        assert turn['fcp1']['msg']['text'] == name
        for prompt in (turn['llm_prompt_json'], render_chat(turn)[1], _starter_prompt(turn, '')):
            assert wanted in prompt and absent not in prompt and 'Possible usage only' in prompt
    both = (await ask("Lady Momo and Momo again, Momo"))["llm_prompt_json"]
    assert both.count("play speech") == both.count("a singer") == 1
    for turn in [await ask('Momo','other'), await ask('Momo',room='lobby'),
                 await ask('Momo',mode='ref_only'), await ask('Momoland'),
                 await ask('Momo',kind='lyrics'), await ask('just talking')]:
        assert 'play speech' not in turn['llm_prompt_json']
        assert not any(ref.startswith('personal_meaning:') for ref in turn['meaning_state']['evidence_refs'])
    save('Momo can mean a dumpling')
    assert 'a dumpling' in (await ask('Momo'))['llm_prompt_json']
    save('forget Momo')
    assert 'dumpling' not in (await ask('Momo'))['llm_prompt_json']
    assert 'a singer' in (await ask('Lady Momo'))['llm_prompt_json']
    assert 'upholstered' in (await ask('Define sofa'))['llm_prompt_json']


@pytest.mark.asyncio
async def test_provider_can_request_one_lookup(tmp_path, monkeypatch):
    from unittest.mock import AsyncMock
    from modules import ollama_provider
    from modules.pubpartner_provider import PubPartnerProviderDispatcher
    captured = AsyncMock(side_effect=['[[2i:sofa]]', 'Which room?'])
    monkeypatch.setattr(ollama_provider, "call_ollama", captured)
    dispatcher = PubPartnerProviderDispatcher()
    monkeypatch.setattr(dispatcher, "status", AsyncMock(return_value={"alive": True}))
    turn = await PubPartnerSpine(tmp_path, scoped_memory=True).build_turn_packet(
        user_id='reader', friend={'friend_id':'alex'}, session_id='private', project_id='one',
        room_id='phone', message='Move the sofa.', provider={'provider':'ollama'})
    result = await dispatcher.dispatch(turn, {"provider":"ollama", "model":"qwen"})
    assert result.ok and result.raw_response == 'Which room?'
    first, second = (call.args[0] for call in captured.call_args_list)
    assert '[[2i:word]]' in first and 'upholstered' not in first
    assert 'upholstered' in second and 'couch' in second
    assert all('Move the sofa.' in p for p in [first,second])
    assert '_word_reference' not in turn


@pytest.mark.asyncio
@pytest.mark.parametrize("word, limit", [('sofa', 2), ('couch', 1)])
async def test_no_infinite_or_unrelated_requests(word, limit):
    from unittest.mock import AsyncMock
    from modules.twoi_wordnet import consult
    send = AsyncMock(return_value='[[2i:' + word + ']]')
    with pytest.raises(ValueError):
        await consult('Move the sofa.', send, str)
    assert send.await_count == limit
