from network import Network


def test_mesh_basic():
    net = Network(3, 4, "mesh")
    path = net.compute_path((0, 0), (2, 2))
    print("Mesh path:", path)


def test_torus_wrap():
    net = Network(4, 3, "torus")
    path1 = net.compute_path((0, 0), (0, 2))
    path2 = net.compute_path((0, 0), (2, 0))
    print("Torus path 1:", path1)
    print("Torus path 2:", path2)


def test_neighbors():
    mesh = Network(4, 3, "mesh")
    torus = Network(3, 4, "torus")

    print(mesh.describe_router((0, 0)))
    print()
    print(torus.describe_router((0, 0)))


if __name__ == "__main__":
    test_mesh_basic()
    print("=" * 50)
    test_torus_wrap()
    print("=" * 50)
    test_neighbors()
