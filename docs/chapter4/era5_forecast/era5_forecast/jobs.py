from dagster import job
from .ops import generate_training_data, load_and_preprocess_data, train_model


@job
def training_pipeline():
    daily = load_and_preprocess_data()
    X, y = generate_training_data(daily)
    train_model(X, y)  # pylint:disable=E1120
