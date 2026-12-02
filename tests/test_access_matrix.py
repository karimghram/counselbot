"""The security oracle: who may see each matter document.

Lab 01, part A: fill EXPECTED by hand, from manifest.json and users_seed.json
only. Do not run code to fill it. A table that code produced cannot test that
same code.
"""

import json

import pytest

from app.access import can_see
from app.config import MANIFEST_PATH
from app.users import get_user

FALCON = "Project_Falcon_Due_Diligence_Memo.pdf"
HARBOR = "Project_Harbor_Investigation_Interim_Report.pdf"
MERIDIAN = "Meridian_Arbitration_Strategy_Memo.pdf"
NOVAGEN = "NovaGen_Patent_Dispute_Strategy_Note.pdf"

# For each user: the matter documents that the user MAY see.
# Every document that is not in the set must stay invisible.
# The comment gives the gate that blocks each missing document: "role" when the
# collection or access_roles check fails (checked first), "matter" when only the
# ethical wall blocks it.
EXPECTED: dict[str, set[str]] = {
    "gc.sharma": {FALCON, HARBOR, MERIDIAN, NOVAGEN},
    "adv.rao": {FALCON},  # HARBOR: role, MERIDIAN: role, NOVAGEN: role (access_roles)
    "adv.nair": set(),  # FALCON: matter, HARBOR: role, MERIDIAN: role, NOVAGEN: role
    "adv.khan": {MERIDIAN, NOVAGEN},  # FALCON: role, HARBOR: role
    "adv.iyer": {NOVAGEN},  # FALCON: role, HARBOR: role, MERIDIAN: matter
    "comp.deshpande": {HARBOR},  # FALCON: role, MERIDIAN: role, NOVAGEN: role
    "comp.bose": set(),  # FALCON: role, HARBOR: matter, MERIDIAN: role, NOVAGEN: role
    "para.sneha": set(),  # FALCON: role (access_roles), HARBOR: role, MERIDIAN: role, NOVAGEN: role
}

MATTER_DOCS = [FALCON, HARBOR, MERIDIAN, NOVAGEN]


def _manifest_entry(source_document: str) -> dict:
    for entry in json.loads(MANIFEST_PATH.read_text()):
        if entry["source_document"] == source_document:
            return entry
    raise KeyError(source_document)


@pytest.mark.parametrize("username", sorted(EXPECTED))
@pytest.mark.parametrize("document", MATTER_DOCS)
def test_can_see_matches_the_oracle(username: str, document: str) -> None:
    user = get_user(username)
    expected = document in EXPECTED[username]
    assert can_see(user, _manifest_entry(document)) is expected
