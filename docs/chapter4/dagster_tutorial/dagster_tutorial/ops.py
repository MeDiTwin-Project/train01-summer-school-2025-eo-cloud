from typing import List
from dagster import op, Config, get_dagster_logger

logger = get_dagster_logger()


@op
def get_numbers():
    numbers = [1, 2, 3]
    logger.info("Numbers: %s", numbers)
    return numbers


@op
def multiply(numbers):
    results = [x * 10 for x in numbers]
    logger.info("Results: %s", results)
    return results


# class MultiplyConfig(Config):
#     factor: int


# @op
# def multiply(config: MultiplyConfig, numbers: List[int]):
#     results = [x * config.factor for x in numbers]
#     logger.info("Results: %s", results)
#     return results
