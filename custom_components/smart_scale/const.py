"""Names shared by every scale.

Storage keys keep their original file names, so an MS3001 archive left in
.storage after a reinstall is picked up again.
"""
DOMAIN = "smart_scale"
# Fired when a weighing is given to a household member (new, filled in from the cloud, or reassigned).
EVENT_WEIGHING = "smart_scale_weighing"
MS3001_DEVICE = "ms3001"  # device identifier of the MS3001 entry

MODEL_FG2508WB = "FG2508WB"
# One entry per brand; its scales are devices directly under it.
MODEL_AFU = "afu"
MODEL_XIAOMI = "xiaomi"
# Not a scale: the entry whose devices are the household members.
MODEL_HOUSEHOLD = "household"
HOUSEHOLD_UNIQUE_ID = "household"


# Xiaomi MS3001, unchanged file names under .storage/
STORE_SESSION = "ms3001_reconcile.session"
STORE_RESULTS = "ms3001_reconcile.results"
STORE_CLAIMS = "ms3001_reconcile.claims"
STORE_MEMBER_CREATIONS = "ms3001_reconcile.member_creations"
STORE_ARCHIVE = "ms3001_history.archive"

# Shared by all scales
STORE_MEASUREMENTS = "smart_scale.measurements"
STORE_MEMBERS = "smart_scale.members"


def model(entry) -> str:
    return entry.data.get("model", MODEL_XIAOMI)
