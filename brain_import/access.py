"""Access to the original distribution. Licensing and publication are separate."""

import hashlib
import json

# Only reviewed, publicly downloadable collections. Unknown names fail closed.
PUBLIC_RELEASES = {
    "BCICIV_1": "2008-ascii-1000Hz",
    "BCICIV_2a": "2008-gdf",
    "BCICIV_2b": "2008-gdf",
    "BCICIV_3": "2008-mat",
    "BCICIV_4": "2008-mat",
    "EEGMMI": "1.0.0",
    "CHB-MIT": "1.0.0",
    "Sleep-EDF": "1.0.0",
    "HGD": "gin-edf-snapshot",
    "OpenBMI": "100542",
}


def default_policy(dataset):
    """Default to restricted access unless the collection is known to be open."""
    return {"access_tier": "public" if dataset in PUBLIC_RELEASES else "restricted"}


def policy_fingerprint(policy):
    return hashlib.sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest()
