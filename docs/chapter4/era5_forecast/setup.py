from setuptools import find_packages, setup

setup(
    name="era5_forecast",
    packages=find_packages(exclude=["era5_forecast_tests"]),
    install_requires=[
        "dagster",
        "dagster-cloud"
    ],
    extras_require={"dev": ["dagster-webserver", "pytest"]},
)
