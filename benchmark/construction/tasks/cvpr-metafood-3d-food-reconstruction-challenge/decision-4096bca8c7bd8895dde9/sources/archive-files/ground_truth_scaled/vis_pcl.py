import trimesh
import numpy as np
import matplotlib.pyplot as plt
import argparse

def load_and_transform_obj(file_path, target_vertices=1000):
    # Load the mesh
    mesh = trimesh.load(file_path)
    # Downsample the mesh if it has more vertices than the target
    if len(mesh.vertices) > target_vertices:
        mesh = mesh.simplify_quadratic_decimation(target_vertices)
    return mesh

def mesh_to_point_cloud(mesh, num_points=1000):
    # Sample points from the surface of the mesh
    points, _ = trimesh.sample.sample_surface(mesh, num_points)
    return points

def apply_transform(points, transform_matrix):
    # Add a column of ones to the points to apply the affine transformation
    ones = np.ones((points.shape[0], 1))
    points_homogeneous = np.hstack([points, ones])
    transformed_points = points_homogeneous.dot(transform_matrix.T)[:, :3]
    return transformed_points

def visualize_point_clouds(point_clouds, colors, ax, title):
    for points, color in zip(point_clouds, colors):
        ax.scatter(points[:, 0], points[:, 1], points[:, 2], c=color, s=1)
    ax.set_title(title)
    ax.set_xlabel('X')
    ax.set_ylabel('Y')
    ax.set_zlabel('Z')

def parse_transform_matrix(matrix_str):
    matrix_list = matrix_str.split(';')
    matrix = np.array([list(map(float, row.split(','))) for row in matrix_list])
    return matrix

# Argument parser setup
parser = argparse.ArgumentParser(description="Visualize and transform 3D meshes.")
parser.add_argument('obj_file_1', type=str, help="Path to the first .obj file")
parser.add_argument('obj_file_2', type=str, help="Path to the second .obj file")

args = parser.parse_args()

obj_file_1 = args.obj_file_1
obj_file_2 = args.obj_file_2

 # Replace with your actual matrix
transform_matrix_1 = np.array([[1,0,0,0], [0,1,0,0], [0,0,1,0], [0,0,0,1]])
transform_matrix_2 = np.array([[0.416756, 0.899985, 0.127831, 0.0119502], [-0.00297928, 0.141977, -0.989865, -0.0341514], [-0.909013, 0.412152, 0.0618511, -0.0636148], [0, 0, 0, 1 ]])

# Load the meshes with downsampling
target_vertices = 1000  # Adjust this number based on the desired level of detail
num_points = 1000       # Number of points to sample from each mesh
mesh_1 = load_and_transform_obj(obj_file_1, target_vertices=target_vertices)
mesh_2 = load_and_transform_obj(obj_file_2, target_vertices=target_vertices)

# Convert meshes to point clouds
point_cloud_1 = mesh_to_point_cloud(mesh_1, num_points)
point_cloud_2 = mesh_to_point_cloud(mesh_2, num_points)

# Apply transformations to point clouds
transformed_point_cloud_1 = apply_transform(point_cloud_1, transform_matrix_1)
transformed_point_cloud_2 = apply_transform(point_cloud_2, transform_matrix_2)

# Visualization
fig = plt.figure(figsize=(12, 6))

ax1 = fig.add_subplot(121, projection='3d')
visualize_point_clouds([point_cloud_1, point_cloud_2], ['blue', 'red'], ax1, 'Original Point Clouds')

ax2 = fig.add_subplot(122, projection='3d')
visualize_point_clouds([transformed_point_cloud_1, transformed_point_cloud_2], ['blue', 'red'], ax2, 'Transformed Point Clouds')

plt.tight_layout()
plt.show()

