from dagster import asset


@asset
def raw_data():
    return [1, 2, 3, 4]


@asset
def squared_data(raw_data):
    return [x**2 for x in raw_data]
