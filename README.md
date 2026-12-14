# MediTwin Summer School 2025 | Earth Observation & Cloud Computing

Course material for the MediTwin Summer School 2025, a five-day hands-on training on working
with Earth Observation (EO) and climate datasets in cloud-native environments, from data
discovery and cloud-optimized formats to AI/ML pipelines and model deployment.

- **Read the course online:** <https://training.pages.data.meditwin-project.eu/meditwin-summer-school-2025>

The material is a [Jupyter Book](https://jupyterbook.org/) (MyST Markdown + Jupyter notebooks)
in the [`docs/`](docs/) folder.

## Course contents

| Day | Subject | Main practical work |
| --- | --- | --- |
| 1 | [Introduction to EO & Cloud Computing](docs/chapter1/1_introduction_eo_cc.md) | Satellites and EO data basics, cloud computing fundamentals, and downloading data from the Copernicus Data Space Ecosystem (OData, STAC), AWS, Planetary Computer and the Climate Data Store APIs |
| 2 | [Cloud-Native EO Data](docs/chapter2/1_cloud_native_eo.md) | Cloud-optimized formats (COG, Zarr, GeoParquet), working with S3/Google Cloud Storage, building STAC catalogs, and data processing with `xarray` and `Dask` |
| 3 | [AI, ML, Docker & Kubernetes](docs/chapter3/0_introduction_day3.md) | AI/ML fundamentals, applying the `Clay` foundation model for change detection on Sentinel-1/2 imagery, and getting started with Docker and Kubernetes |
| 4 | [ML Pipelines](docs/chapter4/1_ml_pipelines.md) | Orchestrating reproducible ML pipelines with `Dagster` and tracking experiments with `MLflow`, applied to ERA5 forecasting and ESA WorldCover classification |
| 5 | [Inference & Model Deployment](docs/chapter5/0_inference_model_deployment.md) | Running inference with trained models and serving them as APIs with `LitServe` |

See the [agenda](docs/agenda.md) for the detailed daily schedule and objectives, and the
[introduction](docs/intro.md) for an overview of the training goals.

## Getting started

The course notebooks assume a Python 3.12 environment with the packages listed in
[`requirements.txt`](requirements.txt) (EO/geospatial libraries such as `xarray`, `rasterio`,
`geopandas`, `dask`, `odc-stac`, plus ML libraries such as `torch`, `transformers`, `mlflow`,
`dagster` and `litserve`).

To provision a training VM from scratch (NVIDIA driver, CUDA, Docker, Python 3.12, GDAL and the
Python environment), see [`VM_SETUP.md`](VM_SETUP.md).

## Build the book locally

Jupyter Book 2 needs Python and Node.js 18 or later.

```bash
python -m venv .venv
source .venv/bin/activate
pip install "jupyter-book>=2,<3"

cd docs
jupyter book start              # live preview while you edit
jupyter book build --html       # static site in docs/_build/html
```

For more information, see the [Jupyter Book documentation](https://jupyterbook.org/stable/).

## Acknowledgement

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/_static/EN_FundedbytheEU_RGB_NEG.png">
  <img src="docs/_static/EN_FundedbytheEU_RGB_POS.png" alt="Funded by the European Union" height="80">
</picture>

Material by Mohanad Albughdadi and Vasileios Baousis, European Centre for Medium-Range Weather
Forecasts (ECMWF), 2025.

The MeDiTwin Project has received funding from the European Union's Horizon Europe WIDERA
Coordination and Support Actions under Grant Agreement no. 101159723.

Funded by the European Union. Views and opinions expressed are however those of the author(s) only
and do not necessarily reflect those of the European Union or the European Research Executive
Agency (REA). Neither the European Union nor the granting authority can be held responsible for
them.
