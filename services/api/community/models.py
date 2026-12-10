"""Forums, and the safety tools that come before them (SPEC §3.4): rules people accept
before posting, reports, block lists, moderation and a log of every moderation action."""

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import BaseModel

# Shown before anyone posts; accepting them is recorded with the date.
FORUM_RULES = [
    "Be kind and patient. Many people here are new to family and local history.",
    "Don't post details of people who may still be living without their agreement: no "
    "names with addresses, dates of birth, health or money matters.",
    "Only share pictures and text you have the right to share, and say where they came from.",
    "Say how you know something: give the source, or say it's family memory.",
    "No adverts, spam or asking for money. Services belong in the directory.",
    "No harassment, hate or personal attacks. Disagree with the evidence, not the person.",
    "Moderators may hide posts that break these rules and pause accounts that keep doing so.",
]

DEFAULT_CATEGORIES = [
    ("brick-walls", "Brick walls", "Stuck on an ancestor? Describe what you've tried."),
    ("photo-identification", "Photo identification", "Dating and identifying old photos."),
    ("pubs-and-breweries", "Pubs and breweries", "Inns, licensees, breweries and beerhouses."),
    ("military-records", "Military records", "Service records, medals, regiments and memorials."),
    ("local-areas", "Local areas", "Streets, villages, towns and parishes."),
    ("research-methods", "Research methods", "Archives, record types and how to use them."),
]


def is_moderator(user) -> bool:
    return bool(
        user.is_authenticated
        and (user.is_staff or user.groups.filter(name=settings.MODERATOR_GROUP).exists())
    )


class Block(BaseModel):
    """`blocker` won't see `blocked`'s posts, and neither can contact the other."""

    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks_made"
    )
    blocked = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks_received"
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["blocker", "blocked"], name="unique_block")]


def blocked_either_way(a, b) -> bool:
    return Block.objects.filter(
        models.Q(blocker=a, blocked=b) | models.Q(blocker=b, blocked=a)
    ).exists()


class ForumMembership(BaseModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="forum_membership"
    )
    rules_accepted_at = models.DateTimeField(null=True, blank=True)
    suspended_until = models.DateTimeField(null=True, blank=True)
    suspension_reason = models.CharField(max_length=300, blank=True)

    @property
    def suspended(self) -> bool:
        return bool(self.suspended_until and self.suspended_until > timezone.now())


class CommunityTopic(models.TextChoices):
    PLACE = "place", "A place"
    FAMILY = "family", "A family or surname"
    PERIOD = "period", "A period of history"
    RECORDS = "records", "Records and research"
    SUBJECT = "subject", "A subject (pubs, the military, trades…)"
    OTHER = "other", "Something else"


class Category(BaseModel):
    """A community (called a category before WP15). The starting ones have no creator."""

    slug = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=300, blank=True)
    order = models.PositiveIntegerField(default=0)
    topic = models.CharField(max_length=10, choices=CommunityTopic.choices, default="other")
    about = models.TextField(blank=True, help_text="A longer welcome, shown on the side")
    community_rules = models.JSONField(default=list, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )  # fmt: skip
    # Who can post: anyone who's joined, or only its moderators (an announcements board).
    restricted = models.BooleanField(default=False)
    hidden = models.BooleanField(default=False)
    hidden_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["order", "name"]


class Role(models.TextChoices):
    MEMBER = "member", "Member"
    MODERATOR = "moderator", "Moderator"
    OWNER = "owner", "Founder"


class CommunityMember(BaseModel):
    community = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="communities"
    )
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MEMBER)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["community", "user"], name="unique_community_member")
        ]


class CommunityBan(BaseModel):
    community = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="bans")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reason = models.CharField(max_length=300)
    until = models.DateTimeField(null=True, blank=True, help_text="Empty: until lifted")
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )

    @property
    def active(self) -> bool:
        return self.until is None or self.until > timezone.now()


class Flair(BaseModel):
    """A label a community offers for its posts, e.g. "Solved" or "Photo to identify"."""

    community = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="flairs")
    name = models.CharField(max_length=40)
    colour = models.CharField(max_length=10, default="green")

    class Meta:
        ordering = ["name"]


class PostKind(models.TextChoices):
    TEXT = "text", "Text"
    LINK = "link", "Link"
    IMAGE = "image", "Picture"
    VIDEO = "video", "Video"


class Thread(BaseModel):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="threads")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    title = models.CharField(max_length=200)
    locked = models.BooleanField(default=False)
    hidden = models.BooleanField(default=False)
    hidden_reason = models.CharField(max_length=300, blank=True)
    last_post_at = models.DateTimeField(default=timezone.now)
    # WP15: a community post. Its words are its first ForumPost; the rest are comments.
    kind = models.CharField(max_length=10, choices=PostKind.choices, default=PostKind.TEXT)
    link_url = models.URLField(max_length=1000, blank=True)
    media = models.ForeignKey(
        "archive.FileAsset", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    media_rights = models.CharField(max_length=15, blank=True)
    media_credit = models.CharField(max_length=300, blank=True)
    flair = models.ForeignKey(Flair, null=True, blank=True, on_delete=models.SET_NULL)
    pinned = models.BooleanField(default=False)
    score = models.IntegerField(default=0)
    comment_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-last_post_at"]


class ForumPost(BaseModel):
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name="posts")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    body = models.TextField()
    edited_at = models.DateTimeField(null=True, blank=True)
    hidden = models.BooleanField(default=False)
    hidden_reason = models.CharField(max_length=300, blank=True)
    # A reply to another comment; empty for the post's words and top-level comments.
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE, related_name="replies"
    )
    score = models.IntegerField(default=0)

    class Meta:
        ordering = ["created_at"]


class Vote(BaseModel):
    """Up (+1) or down (-1) on a post (thread) or a comment (post)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=10)  # thread | post
    object_id = models.UUIDField()
    value = models.SmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "kind", "object_id"], name="unique_vote")
        ]


class SavedPost(BaseModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "thread"], name="unique_saved")]
        ordering = ["-created_at"]


class ReportKind(models.TextChoices):
    THREAD = "thread", "Forum thread"
    POST = "post", "Forum post"
    LISTING = "listing", "Directory listing"
    MESSAGE = "message", "Enquiry message"


class ReportReason(models.TextChoices):
    LIVING_PERSON = "living_person", "Details of someone who may be living"
    RIGHTS = "rights", "Copied without permission"
    HARASSMENT = "harassment", "Harassment, hate or a personal attack"
    SPAM = "spam", "Spam or advertising"
    MISLEADING = "misleading", "Misleading or a scam"
    OTHER = "other", "Something else"


class ReportStatus(models.TextChoices):
    OPEN = "open", "Waiting for a moderator"
    ACTIONED = "actioned", "Action taken"
    DISMISSED = "dismissed", "No action needed"


class Report(BaseModel):
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    kind = models.CharField(max_length=10, choices=ReportKind.choices)
    object_id = models.UUIDField()
    reason = models.CharField(max_length=20, choices=ReportReason.choices)
    detail = models.TextField(blank=True)
    status = models.CharField(
        max_length=10, choices=ReportStatus.choices, default=ReportStatus.OPEN
    )
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )  # fmt: skip
    handled_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["created_at"]


class ModerationAction(models.Model):
    """Append-only: who did what to which item, and why."""

    created_at = models.DateTimeField(auto_now_add=True)
    moderator = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    action = models.CharField(max_length=30)  # hide | restore | lock | unlock | suspend ...
    community = models.ForeignKey(
        Category, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    kind = models.CharField(max_length=10)
    object_id = models.CharField(max_length=64)
    reason = models.CharField(max_length=300)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.action} {self.kind}:{self.object_id}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError("Moderation records can't be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Moderation records can't be deleted.")
