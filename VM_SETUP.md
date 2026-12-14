# MediTwin Summer School Virtual Machine README

## Virtual Machine Preparation

- Base Image `Rocky Linux 9.5 GPU`
- Check `Nvidia Driver`

  ```powershell
  nvidia-smi

  Mon Jun  2 22:03:08 2025
  +---------------------------------------------------------------------------------------+
  | NVIDIA-SMI 535.154.05             Driver Version: 535.154.05   CUDA Version: 12.2     |
  |-----------------------------------------+----------------------+----------------------+
  | GPU  Name                 Persistence-M | Bus-Id        Disp.A | Volatile Uncorr. ECC |
  | Fan  Temp   Perf          Pwr:Usage/Cap |         Memory-Usage | GPU-Util  Compute M. |
  |                                         |                      |               MIG M. |
  |=========================================+======================+======================|
  |   0  GRID A100D-1-10C               On  | 00000000:05:00.0 Off |                   On |
  | N/A   N/A    P0              N/A /  N/A |    769MiB / 10240MiB |     N/A      Default |
  |                                         |                      |              Enabled |
  +-----------------------------------------+----------------------+----------------------+

  +---------------------------------------------------------------------------------------+
  | MIG devices:                                                                          |
  +------------------+--------------------------------+-----------+-----------------------+
  | GPU  GI  CI  MIG |                   Memory-Usage |        Vol|      Shared           |
  |      ID  ID  Dev |                     BAR1-Usage | SM     Unc| CE ENC DEC OFA JPG    |
  |                  |                                |        ECC|                       |
  |==================+================================+===========+=======================|
  |  0    0   0   0  |             769MiB /  8811MiB  | 14      0 |  1   0    0    0    0 |
  |                  |               2MiB /  4096MiB  |           |                       |
  +------------------+--------------------------------+-----------+-----------------------+

  +---------------------------------------------------------------------------------------+
  | Processes:                                                                            |
  |  GPU   GI   CI        PID   Type   Process name                            GPU Memory |
  |        ID   ID                                                             Usage      |
  |=======================================================================================|
  |    0    0    0     241291      C   ...summer-school/myvenv/bin/python3.12      768MiB |
  +---------------------------------------------------------------------------------------+

  ```

- Install `CUDA`

  ```powershell
  # Step 1: Download CUDA 12.2 repo for RHEL 9

  sudo dnf config-manager --add-repo <https://developer.download.nvidia.com/compute/cuda/repos/rhel9/x86_64/cuda-rhel9.repo>

  # Step 2: Install CUDA toolkit

  sudo dnf clean all
  sudo dnf -y module disable nvidia-driver
  sudo dnf -y install cuda-toolkit-12-2

  # Step 3: Add to PATH

  echo 'export PATH=/usr/local/cuda-12.2/bin:$PATH' >> ~/.bashrc
  echo 'export LD_LIBRARY_PATH=/usr/local/cuda-12.2/lib64:$LD_LIBRARY_PATH' >> ~/.bashrc
  source ~/.bashrc

  nvcc --version
  ```

- Install `Docker`

  ```powershell
  sudo dnf remove docker \
                docker-client \
                docker-client-latest \
                docker-common \
                docker-latest \
                docker-latest-logrotate \
                docker-logrotate \
                docker-engine

  sudo dnf config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo

  sudo dnf install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

  sudo systemctl start docker

  sudo systemctl enable docker

  sudo docker run hello-world
  ```

- Environment installtion:
  1. Install `Python3.12`

    ```powershell
    sudo dnf install gcc make zlib-devel bzip2 bzip2-devel xz-devel   libffi-devel openssl-devel readline-devel sqlite-devel wget

    cd /usr/src

    sudo wget https://www.python.org/ftp/python/3.12.3/Python-3.12.3.tgz

    sudo tar xvf Python-3.12.3.tgz

    cd Python-3.12.3

    sudo ./configure --enable-optimizations

    sudo make -j$(nproc)

    sudo make altinstall
    ```

  2. Verify Python version

    ```powershell
    python3.12 --version
    ```

  3. Set `Python3.12` as the default version

    ```powershell
    sudo alternatives --install /usr/bin/python3 python3 /usr/local/bin/python3.12 1

    sudo alternatives --install /usr/bin/python python /usr/local/bin/python3.12 1
    ```

  4. Install `gdal`

    ```powershell
    sudo dnf config-manager --set-enabled crb

    sudo dnf clean all

    sudo dnf makecache

    sudo dnf install -y gdal gdal-devel
    ```

  5. Install `pip`

   ```powershell
   python3.12 -m ensurepip --upgrade

   python3.12 -m pip install --upgrade pip setuptools wheel
   ```

  6. Clone the repository

   ```powershell
    git clone git@gitlab.data.meditwin-project.eu:training/meditwin-summer-school.git

    cd meditwin-summer-school
   ```

  7. Create a Python vitrual environment

   ```powershell
   python3.12 -m venv myvenv

   source myvenv/bin/activate
   ```

  8. Install `GDAL`

   ```powerhsell
   export CPLUS_INCLUDE_PATH=/usr/include/gdal

   export C_INCLUDE_PATH=/usr/include/gdal

   GDAL_VERSION=$(gdal-config --version) && python3.12 -m pip install GDAL==$GDAL_VERSION
   ```

   9. Install the rest of the requirements in the `requirements.txt` file and listed below for convience

    ```
    pandas==2.2.3
    pyarrow==19.0.1
    fsspec #==2023.3.2
    fastparquet==2024.11.0
    netCDF4==1.7.2
    xarray==2025.3.1
    zarr==3.0.6
    boto3 #==1.37.33
    python-dotenv==1.1.0
    google-cloud-storage==3.1.0
    pystac==1.12.2
    rasterio==1.4.3
    pystac-client==0.8.6
    cdsapi
    matplotlib==3.10.1
    cartopy==0.24.1
    planetary-computer==1.0.0
    stackstac==0.5.1
    duckdb==1.2.2
    folium==0.19.5
    mapclassify
    geopandas==1.0.1
    dask[distributed]==2024.12.1
    dask[dataframe]
    bokeh==3.7.2
    odc-stac==0.3.11
    odc-algo==0.2.3
    torch==2.7.0
    torchaudio==2.7.0
    torchvision==0.22.0
    mlflow==2.21.3
    tqdm
    torchmetrics==1.7.1
    transformers==4.51.3
    pooch==1.8.2
    cfgrib==0.9.15.0
    ipywidgets==8.1.7
    s3fs==2025.3.2
    gcsfs==2025.3.2
    duckdb
    litserve
    python-multipart
    httpx
    lightning==2.5.1.post0
    einops~=0.7.0
    timm==1.0.15
    jsonargparse[signatures]>=4.27.7
    dagster==1.10.11
    dagster-webserver==1.10.11
    ipykernel
    python-box==7.3.2
    xgboost==3.0.1
    ```

    ```powershell
    python3.12 -m pip install -r requirements.txt
    ```

    >[!IMPORTANT] If you face a problem with the limited space disk when installing requirements, do the following:

    ```powershell
    sudo mkdir -p /mnt/storage/pip-cache

    sudo  sudo chmod -R 777 /mnt/storage/pip-cache

    export TMPDIR='/mnt/storage/pip-cache' && python3.12 -m pip install -r requirements.txt
    ```

  9. The kernel of notebooks should refer to the created `venv`. If you find problems with that, do the following (make sure the venv is activated)

  ```powershell
  /mnt/storage/myvenvs/meditwin/bin/python -m ipyker
  nel install --user --name=myenv --display-name "Python (meditwin)"
  ```
