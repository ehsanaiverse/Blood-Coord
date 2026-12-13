from datetime import date, timedelta
from types import SimpleNamespace

from app.core.database import SessionLocal
from app.models.donor import Donor
from app.services.matching import BLOOD_COMPATIBILITY, find_matching_donors
from tests.conftest import unique_phone


def make_donor(db, blood_group: str, last_donation_date=None) -> Donor:
    donor = Donor(
        name="Matching Donor",
        age=30,
        gender="female",
        blood_group=blood_group,
        phone_number=unique_phone(),
        address="Haripur",
        hashed_password="not-a-real-hash",
        last_donation_date=last_donation_date,
        available_to_donate=True,
        eligible_status=True,
        phone_verified=True,
    )
    db.add(donor)
    db.commit()
    db.refresh(donor)
    return donor


def test_blood_compatibility_table():
    assert BLOOD_COMPATIBILITY["O-"] == ["O-"]
    assert set(BLOOD_COMPATIBILITY["A+"]) == {"O-", "O+", "A-", "A+"}
    assert set(BLOOD_COMPATIBILITY["AB+"]) == {
        "O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+",
    }
    # A B+ donor cannot supply an A+ request.
    assert "B+" not in BLOOD_COMPATIBILITY["A+"]


def test_matching_respects_compatibility_and_cooldown(client):
    db = SessionLocal()
    try:
        compatible = make_donor(db, "O-", last_donation_date=None)
        cooled_down = make_donor(
            db, "A+", last_donation_date=date.today() - timedelta(days=121)
        )
        recent = make_donor(
            db, "A+", last_donation_date=date.today() - timedelta(days=30)
        )
        incompatible = make_donor(db, "B+", last_donation_date=None)

        request = SimpleNamespace(blood_type="A+", address="Haripur")
        matched_phones = {d.phone_number for d in find_matching_donors(db, request)}

        assert compatible.phone_number in matched_phones
        assert cooled_down.phone_number in matched_phones
        assert recent.phone_number not in matched_phones
        assert incompatible.phone_number not in matched_phones
    finally:
        db.close()
