from dagster import ConfigurableResource
from dask.distributed import Client, LocalCluster


class DaskResource(ConfigurableResource):
    n_workers: int

    def make_dask_cluster(self) -> Client:
        client = Client(LocalCluster(n_workers=self.n_workers))
        return client
