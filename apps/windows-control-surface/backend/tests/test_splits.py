from app.features.splits import (
    chronological_session_split,
    group_split,
    leave_one_participant_out_splits,
    participant_overlap,
)


def test_group_split_by_participant_has_no_overlap(synthetic_df):
    split = group_split(synthetic_df, "participant_id", test_size=0.3, seed=42)
    assert participant_overlap(synthetic_df, split) == set()
    assert len(split.train_index) > 0
    assert len(split.test_index) > 0


def test_chronological_session_split_keeps_sessions_intact(synthetic_df):
    split = chronological_session_split(synthetic_df, test_size=0.25)
    train_sessions = set(synthetic_df.loc[split.train_index, "session_id"])
    test_sessions = set(synthetic_df.loc[split.test_index, "session_id"])
    assert train_sessions.isdisjoint(test_sessions)


def test_leave_one_participant_out_covers_every_participant(synthetic_df):
    splits = list(leave_one_participant_out_splits(synthetic_df))
    held_out = {s.info["held_out_participant"] for s in splits}
    assert held_out == set(synthetic_df["participant_id"].unique())
    for s in splits:
        assert len(s.test_index) > 0
        assert set(synthetic_df.loc[s.test_index, "participant_id"]) == {s.info["held_out_participant"]}
