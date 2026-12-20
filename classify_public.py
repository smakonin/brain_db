"""Reclassify only the old, empty default on known public releases."""

import argparse
import os

import sqlalchemy as sa

from brain_import import schema as db
from brain_import.access import PUBLIC_RELEASES, policy_fingerprint


def classify(connection, apply=False, datasets=None):
    """Change policy links atomically without editing shared policy rows."""
    old = {"access_tier": "restricted"}
    new = {"access_tier": "public"}
    p = db.policy
    r = db.recording
    blank = sa.and_(*(p.c[key].is_(None) for key in (
        "consent_scope", "dua", "licence", "deidentification", "retention", "expires_utc"
    )))
    old_id = connection.scalar(sa.select(p.c.policy_id).where(
        p.c.fingerprint == policy_fingerprint(old), p.c.access_tier == "restricted", blank
    ))
    if old_id is None:
        return {}
    target = connection.scalar(sa.select(p.c.policy_id).where(
        p.c.fingerprint == policy_fingerprint(new), p.c.access_tier == "public", blank
    ))
    allowed = {(name, version) for name, version in PUBLIC_RELEASES.items()
               if datasets is None or name in datasets}
    candidates = connection.execute(
        sa.select(db.dataset.c.acronym, db.release.c.version, r.c.release_id,
                  sa.func.count().label("n"))
        .select_from(r.join(db.release).join(db.dataset))
        .where(r.c.policy_id == old_id)
        .group_by(db.dataset.c.acronym, db.release.c.version, r.c.release_id)
    ).all()
    changes = {}
    for dataset, version, release_id, count in candidates:
        if (dataset, version) not in allowed:
            continue
        if apply:
            if target is None:
                target = connection.execute(
                    p.insert().values(fingerprint=policy_fingerprint(new), **new)
                ).inserted_primary_key[0]
            count = connection.execute(
                r.update().where(r.c.policy_id == old_id, r.c.release_id == release_id)
                .values(policy_id=target)
            ).rowcount
        changes[dataset] = count
    return changes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true",
                        help="commit the changes after reviewing the dry run")
    parser.add_argument("--dataset", choices=sorted(PUBLIC_RELEASES), action="append",
                        help="limit the change to one collection, repeat to choose several")
    args = parser.parse_args()
    engine = sa.create_engine(os.environ["BRAIN_DATABASE_URL"], hide_parameters=True)
    with engine.begin() as connection:
        changes = classify(connection, args.apply, args.dataset)
    print("Updated" if args.apply else "Would update", sum(changes.values()), "recordings")
    for dataset, count in sorted(changes.items()):
        print(dataset, count)
