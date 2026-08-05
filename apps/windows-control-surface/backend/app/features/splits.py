"""Train/test split strategies.

Never a naive random row split by default (CLAUDE execution rule #13) — all
strategies here keep temporally-adjacent rows for the same
participant/session together on one side of the split.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


@dataclass
class SplitResult:
    train_index: pd.Index
    test_index: pd.Index
    strategy: str
    info: dict


def group_split(df: pd.DataFrame, group_col: str, test_size: float, seed: int) -> SplitResult:
    gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    train_idx, test_idx = next(gss.split(df, groups=df[group_col]))
    return SplitResult(
        train_index=df.index[train_idx],
        test_index=df.index[test_idx],
        strategy=f"group_by_{group_col}",
        info={
            "n_train_groups": int(df.iloc[train_idx][group_col].nunique()),
            "n_test_groups": int(df.iloc[test_idx][group_col].nunique()),
        },
    )


def chronological_session_split(df: pd.DataFrame, test_size: float) -> SplitResult:
    session_start = df.groupby("session_id")["window_start"].min().sort_values()
    n_test_sessions = max(1, int(round(len(session_start) * test_size)))
    test_sessions = set(session_start.index[-n_test_sessions:])
    test_mask = df["session_id"].isin(test_sessions)
    return SplitResult(
        train_index=df.index[~test_mask],
        test_index=df.index[test_mask],
        strategy="chronological_session",
        info={"n_test_sessions": n_test_sessions, "n_train_sessions": len(session_start) - n_test_sessions},
    )


def leave_one_participant_out_splits(df: pd.DataFrame) -> Iterator[SplitResult]:
    for participant in sorted(df["participant_id"].unique()):
        test_mask = df["participant_id"] == participant
        yield SplitResult(
            train_index=df.index[~test_mask],
            test_index=df.index[test_mask],
            strategy="leave_one_participant_out",
            info={"held_out_participant": participant},
        )


def make_split(df: pd.DataFrame, strategy: str, test_size: float = 0.25, seed: int = 42) -> SplitResult:
    if strategy == "group_by_participant":
        return group_split(df, "participant_id", test_size, seed)
    if strategy == "group_by_session":
        return group_split(df, "session_id", test_size, seed)
    if strategy == "chronological_session":
        return chronological_session_split(df, test_size)
    if strategy == "leave_one_participant_out":
        raise ValueError(
            "leave_one_participant_out produces multiple splits (one per participant) — "
            "use leave_one_participant_out_splits() for LOPO evaluation, not make_split()."
        )
    raise ValueError(f"Unknown split strategy: {strategy}")


def participant_overlap(df: pd.DataFrame, split: SplitResult) -> set[str]:
    train_p = set(df.loc[split.train_index, "participant_id"])
    test_p = set(df.loc[split.test_index, "participant_id"])
    return train_p & test_p
