from CADWiz.integrations.ai_master.native_preservation import failures, requires_e3


def model(*, geometry=('LineSegment','ArcOfCircle'), constrained=False):
    return {'features': {'Body':'PartDesign::Body','Revolve':'PartDesign::Revolution'},
            'sketches': {'Profile': {'geometry':list(geometry),'fully_constrained':constrained,'constraints':2 if constrained else 0}}}


def test_existing_unconstrained_native_model_does_not_require_new_design_e3():
    assert not requires_e3(new_design=False,baseline=model())
    assert requires_e3(new_design=True,baseline=model())
    assert requires_e3(new_design=False,baseline=model(constrained=True))
    assert requires_e3(new_design=False,baseline=model(),explicit=True)


def test_curved_profile_cannot_silently_become_a_chord():
    assert any('straight chord' in p for p in failures(model(),model(geometry=('LineSegment','LineSegment'))))


def test_requested_curve_conversion_is_scoped_to_exact_sketch_and_does_not_allow_flattening():
    before=model();after=model(geometry=('LineSegment','LineSegment'))
    assert failures(before,after,intentional_curve_changes=['Other'])
    assert failures(before,after,intentional_curve_changes=['Profile'])==[]
    after['features']['Revolve']='PartDesign::Feature'
    assert failures(before,after,intentional_curve_changes=['Profile'])


def test_native_dimensions_can_change_without_reconstructing_the_tree():
    assert failures(model(),model())==[]


def test_curve_to_curve_bore_edit_is_not_reported_as_lost_curvature():
    assert failures(model(geometry=('ArcOfCircle','LineSegment','LineSegment','LineSegment')),model(geometry=('Circle',)))==[]


def test_existing_features_and_real_constraints_cannot_be_flattened():
    before=model(constrained=True);after=model()
    assert any('constraints' in p for p in failures(before,after))
    after['features']['Revolve']='PartDesign::Feature'
    assert any('removed or replaced' in p for p in failures(before,after))


def test_an_unused_reference_sketch_does_not_erase_the_functional_e3_baseline():
    state=model(constrained=True)
    state['sketches']['Reference']={'geometry':['LineSegment'],'fully_constrained':False,'constraints':0,'functional':False}
    assert requires_e3(new_design=False,baseline=state)
