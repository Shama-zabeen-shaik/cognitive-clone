def test_schema_loads_expected_roles(schema):
    assert schema.version == "1.0.0"
    assert len(schema.identifiers()) == 4
    assert len(schema.labels()) == 3
    assert {"overload_label", "fatigue_label", "focus_decline_label"} == {f.name for f in schema.labels()}


def test_labels_never_in_default_training_inputs(schema):
    input_names = {f.name for f in schema.default_training_inputs()}
    label_names = {f.name for f in schema.labels()}
    assert input_names.isdisjoint(label_names)
    identifier_names = {f.name for f in schema.identifiers()}
    assert input_names.isdisjoint(identifier_names)


def test_intervention_feedback_excluded_from_default_training(schema):
    default_input_names = {f.name for f in schema.default_training_inputs()}
    feedback_fields = {f.name for f in schema.fields_for_group("intervention_feedback")}
    assert feedback_fields, "expected at least one intervention_feedback field in schema"
    assert default_input_names.isdisjoint(feedback_fields)
    # but they ARE still selectable when explicitly requested
    explicit = {f.name for f in schema.inputs(exclude_groups=[])}
    assert feedback_fields <= explicit
