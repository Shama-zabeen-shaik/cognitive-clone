from app.models.training import load_training_config, train_one


def test_train_one_logistic_regression_produces_metrics(schema, synthetic_df):
    config = load_training_config()
    result = train_one(
        synthetic_df,
        schema,
        target_name="overload_binary",
        label_column="overload_label",
        algorithm="logistic_regression",
        split_strategy="group_by_participant",
        training_config=config,
    )
    assert result.metrics.precision is not None
    assert 0.0 <= result.metrics.recall <= 1.0
    assert result.metrics.confusion_matrix is not None
    assert len(result.feature_names) > 0
    assert "overload_label" not in result.feature_names


def test_train_one_random_forest_and_xgboost_run(schema, synthetic_df):
    config = load_training_config()
    for algo in ("random_forest", "xgboost"):
        result = train_one(
            synthetic_df,
            schema,
            target_name="fatigue_binary",
            label_column="fatigue_label",
            algorithm=algo,
            split_strategy="group_by_participant",
            training_config=config,
        )
        assert result.algorithm == algo
        assert result.metrics.confusion_matrix is not None
