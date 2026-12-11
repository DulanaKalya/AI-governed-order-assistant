
from spiffe import WorkloadApiClient


def get_workload_identity() -> str:

    with WorkloadApiClient() as client:
        svid = client.fetch_x509_svid()

        return str(svid.spiffe_id)
