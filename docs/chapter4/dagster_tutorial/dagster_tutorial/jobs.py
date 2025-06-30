from dagster import job
from .ops import get_numbers, multiply


@job
def process_job():
    multiply(get_numbers())
