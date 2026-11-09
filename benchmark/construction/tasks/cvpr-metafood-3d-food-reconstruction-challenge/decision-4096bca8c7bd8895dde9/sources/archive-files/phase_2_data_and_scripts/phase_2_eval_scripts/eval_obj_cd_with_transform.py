import os
import json
import trimesh
import numpy as np
from scipy.spatial import cKDTree
import argparse

def load_obj_as_pointcloud(file_path):
    mesh = trimesh.load(file_path)
    return np.array(mesh.vertices)

def apply_transformation(pc, transform_matrix):
    homogenous_pc = np.hstack((pc, np.ones((pc.shape[0], 1))))
    transformed_pc = homogenous_pc.dot(transform_matrix.T)
    return transformed_pc[:, :3]

def chamfer_distance(pc1, pc2):
    kdtree1 = cKDTree(pc1)
    kdtree2 = cKDTree(pc2)

    distances_1, _ = kdtree1.query(pc2)
    distances_2, _ = kdtree2.query(pc1)

    chamfer_dist = np.mean(distances_1) + np.mean(distances_2)
    return chamfer_dist

def compute_average_chamfer_distance(ground_truth_folder, prediction_folder, transform_file):
    with open(transform_file, 'r') as f:
        transforms = json.load(f)

    chamfer_distances = []

    for i in range(1, 21):
        obj_name = f"{i}.obj"
        ground_truth_file = os.path.join(ground_truth_folder, obj_name)
        prediction_file = os.path.join(prediction_folder, obj_name)

        if os.path.exists(ground_truth_file) and os.path.exists(prediction_file):
            pc1 = load_obj_as_pointcloud(ground_truth_file)
            pc2 = load_obj_as_pointcloud(prediction_file)

            if obj_name in transforms:
                transform_matrix = np.array(transforms[obj_name])
                pc2 = apply_transformation(pc2, transform_matrix)

            distance = chamfer_distance(pc1, pc2)
            print(obj_name, distance)
            chamfer_distances.append(distance)

    average_distance = np.mean(chamfer_distances)
    return average_distance

def main():
    parser = argparse.ArgumentParser(description="Compute average Chamfer distance between corresponding .obj files in two folders with transformation.")
    parser.add_argument('ground_truth_folder', type=str, help="Path to the ground truth folder")
    parser.add_argument('prediction_folder', type=str, help="Path to the prediction folder")
    parser.add_argument('transform_file', type=str, help="Path to the JSON file with transformation matrices")

    args = parser.parse_args()

    if not os.path.isdir(args.ground_truth_folder):
        print(f"Invalid directory: {args.ground_truth_folder}")
        return

    if not os.path.isdir(args.prediction_folder):
        print(f"Invalid directory: {args.prediction_folder}")
        return

    if not os.path.isfile(args.transform_file):
        print(f"Invalid file: {args.transform_file}")
        return

    avg_distance = compute_average_chamfer_distance(args.ground_truth_folder, args.prediction_folder, args.transform_file)
    print(f"Average Chamfer Distance between corresponding objects in {args.ground_truth_folder} and {args.prediction_folder}: {avg_distance}")

if __name__ == "__main__":
    main()
