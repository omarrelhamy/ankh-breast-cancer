import pandas as pd
import pytest
from prepare_data import assign_splits


def fixture():
    return pd.DataFrame([
        dict(patient_id=f'P{i}', full_uid=f'I{i}', official_split='train', pathology='BENIGN')
        for i in range(8)
    ] + [dict(patient_id='P0', full_uid='other', official_split='test', pathology='MALIGNANT')])


def test_overlap_rejected_by_default():
    with pytest.raises(ValueError, match='1 patients overlap'):
        assign_splits(fixture())


def test_test_priority_global_and_repeatable():
    a, audit = assign_splits(fixture(), overlap_policy='test-priority')
    b, _ = assign_splits(fixture(), overlap_policy='test-priority')
    assert a.groupby('patient_id').split.nunique().max() == 1
    assert set(a.loc[a.patient_id.eq('P0'), 'split']) == {'test'}
    assert audit['reassigned_source_train_rows'] == 1
    pd.testing.assert_frame_equal(a, b)
    assert set(a.split) == {'train', 'val', 'test'}


def test_conflicting_image_rejected():
    df = fixture()
    df.loc[len(df)-1, 'full_uid'] = 'I0'
    with pytest.raises(ValueError, match='conflicting official splits'):
        assign_splits(df, overlap_policy='test-priority')


def test_unknown_pathology_rejected():
    df = fixture()
    df.loc[0, 'pathology'] = 'UNKNOWN'
    with pytest.raises(ValueError, match='Unexpected pathology'):
        assign_splits(df, overlap_policy='test-priority')


def test_same_image_cannot_have_two_patients_even_with_same_source_split():
    df = fixture()
    df.loc[1, 'full_uid'] = 'I0'
    with pytest.raises(ValueError, match='multiple patients'):
        assign_splits(df, overlap_policy='test-priority')
