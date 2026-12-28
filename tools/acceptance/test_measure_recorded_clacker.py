from tools.acceptance import measure_recorded_clacker as clacker


def test_unmatched_and_duplicate_decoded_marks_are_reported(monkeypatch):
    session = {
        'media': {'id': 'program', 'syncReferenceId': 'clock', 'offsetMs': 0},
        'sourceTracks': [{'kind': 'sync-reference', 'parentTakeId': 'program',
                          'syncReferenceId': 'clock', 'offsetMs': 0}],
        'syncReferences': [{'id': 'clock', 'intervalUs': 15_000_000,
                            'audioMarks': [{'sequence': n} for n in (1, 2, 3)],
                            'videoMarks': [{'sequence': n} for n in (1, 2, 3)]}],
    }
    monkeypatch.setattr(clacker, 'decoded_marks',
                        lambda *_: ([15.012, 15.125, 35, 45.025, 60], [15, 30, 45]))
    result = clacker.measure(None, None, session, 30)
    assert result['duplicates'] == [1]
    assert result['missing_video'] == [2]
    assert result['unattributed_seconds']['video'] == [35]
    assert result['unexpected'] == [4]
    assert result['matched'] == result['within_one_frame'] == 1


def test_window_excludes_other_takes_and_detects_jointly_missing_marks(monkeypatch):
    session = {
        'media': {'id': 'take', 'syncReferenceId': 'clock', 'offsetMs': 22_000,
                  'syncWindow': {'startFrame': 22 * 48000, 'stopFrame': 60 * 48000}},
        'sourceTracks': [{'kind': 'sync-reference', 'parentTakeId': 'take',
                          'syncReferenceId': 'clock', 'offsetMs': 22_000}],
        'syncReferences': [{'id': 'clock', 'intervalUs': 15_000_000, 'originFrame': 0,
                            'sampleRate': 48000,
                            'audioMarks': [{'sequence': n} for n in (1, 2, 4)],
                            'videoMarks': [{'sequence': n} for n in (1, 2, 4)]}],
    }
    monkeypatch.setattr(clacker, 'decoded_marks', lambda *_: ([8.012], [8]))
    result = clacker.measure(None, None, session, 30)
    assert result['outside_take'] == [1, 4]
    assert result['matched'] == 1
    assert result['missing_audio'] == result['missing_video'] == [3]
