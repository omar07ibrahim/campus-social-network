"""Load fictional demonstration data into a fresh database.

Run from backend/:  python -m scripts.seed          (refuses if data exists)
                    python -m scripts.seed --reset  (deletes the database first)

Every account's password is ``campus123``. All people, groups and posts are fictional.
"""

import argparse
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app import db
from app.models import Comment, Draft, Group, GroupMembership, Post, User
from app.security import hash_password
from app.settings import get_settings

PASSWORD = "campus123"

USERS = [
    # (display name, email local part, role)
    ("Salama", "salama", "student"),
    ("Aro", "aro", "student"),
    ("Omar", "omar", "student"),
    ("Makar", "makar", "moderator"),
    ("Layla", "layla", "moderator"),
    ("Hessa", "hessa", "student_affairs"),
    ("Noor", "noor", "student"),
]

GROUPS = [
    # (name, description, verified, officers, members)
    ("Robotics Club", "Build nights every Thursday.", True, ["Salama", "Aro"], ["Omar"]),
    ("Chess Society", "Casual and rated games.", False, ["Omar"], ["Noor"]),
]

THREAD_COMMENTS = [
    "Thursday works best for me, labs finish at 5.",
    "Thursday please, Wednesday clashes with the ML seminar.",
    "Can we do 6pm instead of 5pm? I have a class until 5:30.",
    "6pm Thursday is fine for me.",
    "Is the venue still the robotics lab in building 1B?",
    "Yes, 1B lab, the big room on the ground floor.",
    "Will there be food? Last time pizza ran out fast.",
    "I can order pizza if someone shares the cost.",
    "Happy to split the pizza cost.",
    "Do we need to bring our own laptops?",
    "Bring laptops, the lab PCs are being reimaged.",
    "What are we building this time?",
    "Line-following robot kits arrived last week.",
    "Great, I'd like to work on the motor controller.",
    "I can help newcomers with the Arduino setup.",
    "Can first-year students join or is it members only?",
    "Everyone is welcome, membership not required for build night.",
    "Thursday 6pm in 1B then?",
    "+1 for Thursday 6pm.",
    "Confirmed: Thursday 6pm, 1B lab, bring laptops.",
    "I'll bring an extension cord, there are never enough sockets.",
    "Could someone record the intro talk for those who arrive late?",
    "I'll record it on my phone and share it in the group.",
    "See you all Thursday!",
]


def seed() -> None:
    """Insert users, groups, posts, a long discussion thread and a shared draft."""
    with db.session_scope() as s:
        if s.scalar(select(func.count(User.id))):
            sys.exit("Database already has data. Use --reset to start from scratch.")
        pw = hash_password(PASSWORD)  # hashed once: bcrypt is deliberately slow
        users = {}
        for name, local, role in USERS:
            user = User(
                email=f"{local}@mbzuai.ac.ae", display_name=name, password_hash=pw, role=role
            )
            s.add(user)
            users[name] = user
        s.flush()

        groups = {}
        for name, desc, verified, officers, members in GROUPS:
            group = Group(
                name=name, description=desc, verified=verified, created_by=users[officers[0]].id
            )
            s.add(group)
            s.flush()
            for o in officers:
                s.add(GroupMembership(user_id=users[o].id, group_id=group.id, role="officer"))
            for m in members:
                s.add(GroupMembership(user_id=users[m].id, group_id=group.id, role="member"))
            groups[name] = group

        start = datetime.now(UTC) - timedelta(days=2)
        meetup = Post(
            author_id=users["Salama"].id,
            content_html=(
                "<h2>Robotics build night</h2><p>Which evening suits everyone? "
                "Reply below - <strong>we decide by Friday</strong>.</p>"
            ),
            created_at=start,
        )
        s.add(meetup)
        s.add_all(
            [
                Post(
                    author_id=users["Omar"].id,
                    content_html=(
                        "<p>Lost a <em>black water bottle</em> near the library. "
                        'Details on the <a href="https://example.org/lost">'
                        "lost &amp; found page</a>.</p>"
                    ),
                    created_at=start + timedelta(hours=5),
                ),
                Post(
                    author_id=users["Aro"].id,
                    visibility="group",
                    group_id=groups["Robotics Club"].id,
                    content_html=(
                        "<p><strong>Officers only planning:</strong></p>"
                        "<ul><li>Order motor kits</li><li>Book room 1B</li></ul>"
                    ),
                    created_at=start + timedelta(hours=8),
                ),
                Post(
                    author_id=users["Noor"].id,
                    visibility="group",
                    group_id=groups["Chess Society"].id,
                    content_html="<p>Blitz tournament next Monday, sign up in the comments.</p>",
                    created_at=start + timedelta(hours=10),
                ),
            ]
        )
        s.flush()
        commenters = ["Aro", "Omar", "Noor", "Salama", "Makar", "Layla"]
        for i, text in enumerate(THREAD_COMMENTS):
            s.add(
                Comment(
                    post_id=meetup.id,
                    author_id=users[commenters[i % len(commenters)]].id,
                    content=text,
                    created_at=start + timedelta(minutes=20 * (i + 1)),
                )
            )
        s.add(
            Draft(
                group_id=groups["Robotics Club"].id,
                title="Build night announcement",
                content_html="<h2>Build night</h2><p>Thursday 6pm, lab 1B.</p>",
                last_edited_by=users["Salama"].id,
            )
        )
        s.commit()
    print(
        f"Seeded {len(USERS)} users (password: {PASSWORD}), "
        f"{len(GROUPS)} groups, posts and a draft."
    )


def main() -> None:
    """Parse ``--reset``, prepare the database and seed it."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reset", action="store_true", help="drop all tables first")
    args = parser.parse_args()
    db.configure(get_settings().database_url)
    if args.reset:
        from app import models  # noqa: F401

        db.Base.metadata.drop_all(db.engine)
    db.init_db()
    seed()


if __name__ == "__main__":
    main()
