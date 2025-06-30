from dagster import Definitions, load_assets_from_modules, ScheduleDefinition

from dagster_tutorial import assets  # noqa: TID252
from dagster_tutorial.jobs import process_job

all_assets = load_assets_from_modules([assets])
daily_schedule = ScheduleDefinition(job=process_job, cron_schedule="* * * * *")

defs = Definitions(
    assets=all_assets,
    jobs=[process_job],
    schedules=[daily_schedule],
)
