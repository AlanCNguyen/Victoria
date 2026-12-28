"""Run in the editor after generating hardware to prepare the playable leaves."""
import unreal as u


for name in ('ThreeB', 'PrivacyBath', 'PrivacyBedroom'):
    leaf = u.load_asset('/Game/Apartment/Hardware/SM_Apt_' + name + '_Leaf')
    if not leaf.get_editor_property('allow_cpu_access'):
        leaf.set_editor_property('allow_cpu_access', True)
    if leaf.get_num_triangles(0) > 10000 and leaf.get_num_lods() == 1:
        options = u.StaticMeshReductionOptions(reduction_settings=[
            u.StaticMeshReductionSettings(1., 1.), u.StaticMeshReductionSettings(.5, .3)])
        u.get_editor_subsystem(u.StaticMeshEditorSubsystem).set_lods(leaf, options)
        assert leaf.get_num_lods() == 2
    assert u.EditorAssetLibrary.save_loaded_asset(leaf, True)
