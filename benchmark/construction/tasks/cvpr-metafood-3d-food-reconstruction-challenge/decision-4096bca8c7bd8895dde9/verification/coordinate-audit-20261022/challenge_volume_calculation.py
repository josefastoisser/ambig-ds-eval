import os
import trimesh
import pandas as pd
import argparse

# Parse command-line arguments
parser = argparse.ArgumentParser()
parser.add_argument("--path", required=True, help="path to the directory containing the files")
args = parser.parse_args()

path = args.path

# Check if the specified path is a file
if not os.path.isdir(path):
    print('Specified path is not a valid directory')
    exit()

if len(os.listdir(path)) == 0:
    print('Specified directory is empty')
    exit()

df = pd.DataFrame(columns=['id', 'predicted'])
obj_files = os.listdir(path)
obj_files.sort(key=lambda x: int(x.split('.')[0]))


for file in obj_files:
    model_path = os.path.join(path, file)
    try:
        # Load the mesh
        mesh = trimesh.load(model_path)
    except Exception as e:
        print(f'Unable to load the mesh file: {e}')
        exit()

    try:
        # Calculate the volume of the mesh
        volume = round(mesh.volume * 1e6, 2)
    except Exception as e:
        print(f'Error calculating mesh volume: {e}')
        volume = 0

    try:
        # Add data to the DataFrame
        df.loc[len(df)] = [file.split('.')[0], volume]
    except Exception as e:
        print(f'Error adding data to DataFrame: {e}')
        exit()

    try:
        # Save the DataFrame to a CSV file
        df.to_csv('./solution.csv', index=False)
    except Exception as e:
        print(f'Error saving DataFrame to CSV: {e}')
        exit()