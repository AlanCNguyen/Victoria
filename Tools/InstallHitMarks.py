"""Create the shared bullet-mark finishes that VictoriaHitMarks loads by path. Idempotent.

Run in a commandlet: -run=pythonscript -script=<repo>/Tools/InstallHitMarks.py
"""
import unreal as u

ROOT = '/Game/Gameplay/Surfaces/Marks/M_Mark_'
lib = u.EditorAssetLibrary
for name, source in [('Hole', 'Tar'), ('Paper', 'Bone'), ('Wood', 'Oak'), ('Metal', 'Nickel'),
                     ('Glass', 'Porcelain'), ('Masonry', 'Ash')]:
    if not lib.does_asset_exist(ROOT + name):
        assert lib.duplicate_asset('/Game/Apartment/M_Apt_' + source, ROOT + name), name
    assert lib.save_asset(ROOT + name)
u.log('HIT MARK INSTALL PASS')
