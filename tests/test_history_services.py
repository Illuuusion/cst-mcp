from cst_mcp.geometry import CSTGeometryService
from cst_mcp.history import CSTHistoryService
from cst_mcp.ports import CSTPortService


class FakeComponent:
    def __init__(self):
        self.names = set()

    def DoesExist(self, name):
        return name in self.names


class FakeModel3D:
    def __init__(self):
        self.calls = []
        self.Component = FakeComponent()

    def add_to_history(self, title, code):
        self.calls.append((title, code))
        if title.startswith('Create component:'):
            self.Component.names.add(title.split(':', 1)[1].strip())


def services():
    model = FakeModel3D()
    history = CSTHistoryService(model)
    return model, CSTGeometryService(model, history), CSTPortService(model, history)


def test_parameterized_brick_is_written_to_history():
    model, geometry, _ = services()
    solid = geometry.create_brick(
        name='substrate', component='model', material='Rogers RO4003C (lossy)',
        x_min='-board_w/2', x_max='board_w/2',
        y_min='-board_l/2', y_max='board_l/2', z_min='0', z_max='h',
    )
    assert solid.full_name == 'model:substrate'
    assert len(model.calls) == 2
    title, code = model.calls[-1]
    assert title == 'Create brick: model:substrate'
    assert '.Xrange "-board_w/2", "board_w/2"' in code
    assert '.Zrange "0", "h"' in code
    assert '.Create' in code


def test_cylinder_matches_cst_history_shape():
    model, geometry, _ = services()
    geometry.create_cylinder(
        name='Via1', component='component1', material='Copper (annealed)',
        outer_radius='D_via/2', inner_radius='0', axis='z',
        axis_min='-h', axis_max='0', center_1='-(2*W + S23 + S12)',
        center_2='-L_res1/2 + 0.3', segments=0,
    )
    code = model.calls[-1][1]
    assert 'With Cylinder' in code
    assert '.OuterRadius "D_via/2"' in code
    assert '.Axis "z"' in code
    assert '.Zrange "-h", "0"' in code
    assert '.Segments "0"' in code


def test_boolean_and_transform_history_commands():
    model, geometry, _ = services()
    geometry.boolean('subtract', 'component1:box', 'component1:hole')
    assert model.calls[-1][1] == 'Solid.Subtract "component1:box", "component1:hole"'
    geometry.translate('component1:box', 'dx', '0', '0', copy=True, repetitions=3)
    code = model.calls[-1][1]
    assert '.Vector "dx", "0", "0"' in code
    assert '.MultipleObjects "True"' in code
    assert '.Repetitions "3"' in code


def test_waveguide_and_discrete_ports_generate_history():
    model, _, ports = services()
    ports.create_waveguide_port(
        port_number=1, orientation='xmin', coordinate_mode='Free',
        x_min='-26.15', x_max='-26.15', y_min='-w', y_max='w',
        z_min='-3*h', z_max='3*h',
    )
    code = model.calls[-1][1]
    assert '.PortNumber "1"' in code
    assert '.Coordinates "Free"' in code
    assert '.Orientation "xmin"' in code
    ports.create_discrete_port(
        port_number=2,
        p1_x='x', p1_y='y', p1_z='0',
        p2_x='x', p2_y='y', p2_z='-h', impedance='50',
    )
    code = model.calls[-1][1]
    assert 'With DiscretePort' in code
    assert '.SetP1 "True", "x", "y", "0"' in code
    assert '.SetP2 "True", "x", "y", "-h"' in code
