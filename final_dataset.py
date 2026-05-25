import geopandas as gpd
import rasterio
from rasterstats import zonal_stats
import pandas as pd
import fiona, types

# temporary fix
if not hasattr(fiona, "path"):
    fiona.path = types.SimpleNamespace()
    fiona.path.ParsedPath = type("ParsedPath", (), {"from_uri": staticmethod(lambda x: x)})

# Path to shapefile with known ages
shapefile_path = r"C:\Users\Edify\Desktop\tree_estimation\Falcata_StandAge.shp"
stack_path = r"C:\Users\Edify\Desktop\tree_estimation\LC08_L2SP_004066_20240117_20240124_02_T2\tree_age_stack.tif"

# Load polygons
gdf = gpd.read_file(shapefile_path)

# Extract mean values for each feature band in each polygon
stats = zonal_stats(gdf, stack_path, stats=["mean"], geojson_out=True)

# Convert to DataFrame
df = pd.DataFrame([s["properties"] for s in stats])
df["Tree_Age"] = gdf["Age"]  # your shapefile should have a column like "Age"

df.to_csv("tree_age_training_dataset.csv", index=False)
print("✅ Training dataset created with Tree_Age column.")
