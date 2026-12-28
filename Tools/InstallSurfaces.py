"""Create shared surface defaults and migrate reviewed Apartment assets. UE Python, outside PIE."""
import unreal as u


ROOT = '/Game/Gameplay/Surfaces'
PM = ROOT + '/PhysicalMaterials'
APT = '/Game/Apartment/'
ASSETS = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
KINDS = ('Drywall', 'Plaster', 'WoodSoft', 'WoodHard', 'Glass', 'MetalThin', 'Steel',
         'Concrete', 'Brick', 'Ceramic', 'Plastic', 'Fabric', 'Flesh', 'Solid')


def save(asset):
    if not ASSETS.save_loaded_asset(asset, False):
        raise RuntimeError('Could not save ' + asset.get_path_name())


def create(folder, name, cls, factory):
    path = folder + '/' + name
    if ASSETS.does_asset_exist(path):
        obj = u.load_asset(path)
        if not isinstance(obj, cls):
            raise RuntimeError('Unexpected asset at ' + path)
        return obj, False
    obj = TOOLS.create_asset(name, folder, cls, factory)
    if not obj:
        raise RuntimeError('Could not create ' + path)
    return obj, True


def install_defaults():
    materials = {}
    for slot, kind in enumerate(KINDS, 10):
        factory = u.PhysicalMaterialFactoryNew()
        factory.set_editor_property('physical_material_class', u.PhysicalMaterial)
        obj, new = create(PM, 'PM_' + kind, u.PhysicalMaterial, factory)
        surface = type(obj.get_editor_property('surface_type'))
        value = surface.cast(slot)
        if new:
            obj.set_editor_property('surface_type', value)
            save(obj)
        if obj.get_editor_property('surface_type') != value:
            raise RuntimeError('Unexpected surface type on ' + obj.get_path_name())
        materials[kind] = obj
    for name, cls in [('DA_SurfaceProperties', u.VictoriaSurfaceProperties),
                      ('DA_Ballistics', u.VictoriaBallisticSettings)]:
        factory = u.DataAssetFactory()
        factory.set_editor_property('data_asset_class', cls)
        obj, new = create(ROOT, name, cls, factory)
        if name == 'DA_Ballistics' and not obj.get_editor_property('surfaces'):
            obj.set_editor_property('surfaces', u.load_asset(ROOT + '/DA_SurfaceProperties'))
            new = True
        if new:
            save(obj)
    return materials


def assign(path, physical):
    asset = u.load_asset(path)
    if not asset:
        raise RuntimeError('Missing reviewed asset ' + path)
    target = asset.get_editor_property('body_setup') if isinstance(asset, u.StaticMesh) else asset
    current = target.get_editor_property('phys_material')
    if current == physical:
        return 0
    if current:
        u.log_warning('SURFACES kept existing override on ' + path)
        return 0
    asset.modify()
    target.set_editor_property('phys_material', physical)
    if isinstance(asset, u.MaterialInstanceConstant):
        target.set_editor_property('override_phys_material', True)
    save(asset)
    return 1


def migrate(materials):
    # Appearance is shared across different constructions. Give collision bodies
    # a core material where the finish alone would produce the wrong result.
    bodies = {
        'Drywall': 'FlatBath FlatBedroom FlatDivider FlatWetWall FlatStorage FlatStoreSide FlatUtility '
                   'FlatWD FlatLinen FlatCloset KitchenPartition BathEast BathWest LaundryFront LaundrySide',
        'Concrete': 'FlatEast FlatNorth FlatSouth FlatWest East North South West Subfloor Ceiling ThirdFloorLanding',
        'WoodHard': 'ThreeB PrivacyBath PrivacyBedroom ConnectingDoor Bedside WritingDesk EntryCasing KitchenChair',
        'Steel': 'Radiator Range RefrigeratorHardware Pendants FlatLights',
        'MetalThin': 'PoppedMint PoppedPeel PoppedScarlet PoppedInk',
        'Fabric': 'HandTowel BathTowel Aubusson Settee',
        'Ceramic': 'Stoneware TeaCup WC OpenWC',
        'Plastic': 'Conditioner BodyWash Shampoo InputDevices RaisedLid SolarPrincess SignalPilot '
                   'FoxCourier CometVinyl CometMidnight CometWhite SwivelChair',
        'Solid': 'BuiltIns ModernGalley Galley Laundry WasherDryer Icebox SoakingTub Vanity Washstand '
                 'DoubleBed Foldaway CollectorCabinet Media DesktopPC Transom OrbitMonitor',
    }
    finishes = {
        'WoodHard': 'Oak Walnut Entry Millwork Ash',
        'Plaster': 'Chalk Lime Wainscot',
        'Steel': 'Nickel Steel Rust',
        'Ceramic': 'Porcelain WCPorcelain Glaze Bone WCBone',
        'Solid': 'Marble Slate Tread Silvering',
        'Glass': 'Glass Bulb',
        'Fabric': 'Velour Bedding Linen',
    }
    count = 0
    for kind, names in bodies.items():
        for name in names.split():
            count += assign(APT + 'SM_Apt_' + name, materials[kind])
    for name in ('ThreeB', 'PrivacyBath', 'PrivacyBedroom'):
        count += assign(APT + 'Hardware/SM_Apt_' + name + '_Leaf', materials['WoodHard'])
        count += assign(APT + 'Hardware/SM_Apt_' + name + '_Lever', materials['Steel'])
    for kind, names in finishes.items():
        for name in names.split():
            count += assign(APT + 'M_Apt_' + name, materials[kind])
    for kind, names in {
        'WoodHard': 'wooden_table_02 CoffeeTable_01 painted_wooden_chair_01',
        'Steel': 'electric_stove industrial_wall_lamp pot_enamel_01 vintage_electric_kettle',
        'Fabric': 'sofa_02 throw_pillows_01',
        'Plastic': 'alarm_clock_01 wall_clock trashbag',
    }.items():
        for name in names.split():
            count += assign(APT + 'Salvage/M_' + name, materials[kind])
    u.log('SURFACES migrated ' + str(count) + ' assets')


if __name__ == '__main__':
    migrate(install_defaults())
