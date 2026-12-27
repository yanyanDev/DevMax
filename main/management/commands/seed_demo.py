"""Fill the demo database with made-up users and posts. Runs in demo mode only."""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from main.models import Comment, Notification, Post, Subthread, SubthreadMembership, UserPreference, Vote
from main.views import _assign_post_tags, _ensure_welcome_post, _sync_vote_totals

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "devmax-demo"

BIOS = {
    "demo": "Here to look around DevMax.",
    "mika_codes": "Backend tinkerer. Django most days.",
    "juno_dev": "Frontend, animations and far too many browser tabs.",
    "kai_builds": "Learning Flutter one widget at a time.",
    "tess_sql": "I read query plans for fun.",
}

SUBTHREADS = [
    ("django", "Questions, tips and projects for the Django framework.", "mika_codes"),
    ("frontend", "HTML, CSS, JavaScript and everything users see.", "juno_dev"),
    ("flutter", "Building mobile apps with Flutter and Dart.", "kai_builds"),
    ("databases", "SQL, indexes, schemas and slow queries.", "tess_sql"),
]

# key, subthread, author, hours ago, is question, tags, title, content, upvoters
POSTS = [
    ("nplus1", "django", "juno_dev", 5, True, "django, orm",
     "Why does my post list run hundreds of queries?",
     "Every post on my feed also loads its author, and the page gets slower with each new post.\n\n"
     "```\nposts = Post.objects.all()\nfor post in posts:\n    print(post.author.username)\n```\n\n"
     "How do I load everything at once?",
     ["demo", "mika_codes", "tess_sql", "kai_builds"]),
    ("darkmode", "frontend", "juno_dev", 9, False, "css, dark-mode",
     "A dark mode checklist I wish I had earlier",
     "1. Check contrast on muted text.\n2. Set color-scheme so form controls match.\n"
     "3. Save the choice, so the page doesn't flash on reload.\n\nWhat would you add?",
     ["demo", "mika_codes", "kai_builds"]),
    ("state", "flutter", "kai_builds", 14, True, "flutter, state",
     "When should I move from setState to Cubit?",
     "My screen has a timer, a score and an undo button, and setState is getting messy. "
     "Is that the point where you switch?",
     ["demo", "juno_dev"]),
    ("index", "databases", "tess_sql", 20, False, "sql, indexes",
     "The index that made our feed query fast",
     "We filtered by user and sorted by date, so one index on both columns did the job.\n\n"
     "```\nCREATE INDEX items_user_created_idx\nON items (user_id, created_at DESC);\n```",
     ["mika_codes", "juno_dev", "kai_builds"]),
    ("center", "frontend", "kai_builds", 28, True, "css, layout",
     "What's the simplest way to center a card on the page?",
     "I keep mixing up the flex and grid versions. Which one do you reach for?",
     ["juno_dev"]),
]

# key, post key, author, parent key, content, upvoters
COMMENTS = [
    ("c1", "nplus1", "mika_codes", None,
     "That's the N+1 problem. Use `select_related`, so the author comes back in the same query:\n\n"
     "```\nposts = Post.objects.select_related(\"author\")\n```",
     ["demo", "juno_dev", "tess_sql"]),
    ("c2", "nplus1", "juno_dev", "c1", "That fixed it. The page is quick again, thank you!", ["mika_codes"]),
    ("c3", "nplus1", "tess_sql", "c1", "For many-to-many fields like tags, use `prefetch_related` instead.", ["demo"]),
    ("c4", "darkmode", "demo", None, "I'd add: test images and logos on a dark background too.", ["juno_dev"]),
    ("c5", "darkmode", "juno_dev", "c4", "Good one. Black logos vanish completely.", []),
    ("c6", "state", "juno_dev", None, "Yes. Once undo is involved, keeping the state outside the widget helps a lot.", ["kai_builds"]),
    ("c7", "index", "mika_codes", None, "Column order matters here. Nice example.", ["tess_sql"]),
    ("c8", "center", "juno_dev", None, "`display: grid; place-items: center;` on the parent.", ["kai_builds", "demo"]),
]

ACCEPTED = {"nplus1": "c1", "center": "c8"}


class Command(BaseCommand):
    help = "Reset the demo database to its sample content (demo mode only)."

    def handle(self, *args, **options):
        # Checked before any database connection is opened.
        if not settings.DEMO_MODE:
            raise CommandError("seed_demo only runs with DEVMAX_DEMO=1, so it can't touch the real database.")
        with transaction.atomic():
            self._seed()
        self.stdout.write(f"Demo data ready. Log in as {DEMO_USERNAME} / {DEMO_PASSWORD}")

    def _seed(self):
        User.objects.all().delete()
        now = timezone.now()

        users = {}
        for username, bio in BIOS.items():
            user = User(username=username, email=f"{username}@example.com")
            if username == DEMO_USERNAME:
                user.set_password(DEMO_PASSWORD)
            else:
                user.set_unusable_password()
            user.save()
            UserPreference.objects.create(user=user, bio=bio)
            users[username] = user

        subthreads = {}
        for name, description, creator in SUBTHREADS:
            subthreads[name] = Subthread.objects.create(
                name=name, description=description, created_by=users[creator]
            )
            for user in users.values():
                if user.username == DEMO_USERNAME and name == "databases":
                    continue  # leaves one community for the demo user to join
                SubthreadMembership.objects.get_or_create(user=user, subthread=subthreads[name])
            # Visiting a community creates this post, so add it now with an older date.
            welcome = _ensure_welcome_post(subthreads[name])
            Post.objects.filter(pk=welcome.pk).update(created_at=now - timedelta(days=30))

        posts, comments = {}, {}
        for key, sub, author, hours, is_question, tags, title, content, upvoters in POSTS:
            post = Post.objects.create(
                title=title, content=content, subthread=subthreads[sub],
                author=users[author], is_question=is_question,
            )
            Post.objects.filter(pk=post.pk).update(created_at=now - timedelta(hours=hours))
            _assign_post_tags(post, tags)
            for name in upvoters:
                Vote.objects.create(user=users[name], post=post, vote_type="up")
            _sync_vote_totals(post)
            posts[key] = post

        hours_by_post = {row[0]: row[3] for row in POSTS}
        for position, (key, post_key, author, parent, content, upvoters) in enumerate(COMMENTS, start=1):
            comment = Comment.objects.create(
                post=posts[post_key], author=users[author], content=content,
                parent=comments.get(parent),
            )
            written = now - timedelta(hours=hours_by_post[post_key]) + timedelta(minutes=12 * position)
            Comment.objects.filter(pk=comment.pk).update(created_at=written)
            for name in upvoters:
                Vote.objects.create(user=users[name], comment=comment, vote_type="up")
            _sync_vote_totals(comment)
            comments[key] = comment

        for post_key, comment_key in ACCEPTED.items():
            Post.objects.filter(pk=posts[post_key].pk).update(accepted_comment=comments[comment_key])

        # Notifications take the time of the post or comment they are about.
        for note in Notification.objects.select_related("post", "comment"):
            source = note.comment or note.post
            if source:
                source.refresh_from_db(fields=["created_at"])
                Notification.objects.filter(pk=note.pk).update(created_at=source.created_at)
